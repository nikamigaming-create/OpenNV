"""Opt-in ray queries. Keep this experimental build separate from the regular renderer."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent / 'rays'
EXTRA = ('src/dxvk/dxvk_cmdlist.h', 'src/dxvk/dxvk_fence.h', 'src/dxvk/dxvk_fence.cpp')
SHADERS = (('mesh.comp', 'Mesh'), ('occlusion.comp', 'Query'),
           ('compose.vert', 'Triangle'), ('compose.frag', 'Compose'),
           ('shadow.comp', 'Shadow'), ('bounce.comp', 'Bounce'),
           ('haze.comp', 'Haze'), ('spots.comp', 'Spots'), ('settle.comp', 'Settle'), ('dust.comp', 'Motes'), ('dust.vert', 'Speck'), ('dust.frag', 'Dust'), ('strips.comp', 'Strips'), ('skin.comp', 'Skin'),
           ('corner.comp', 'Corner'), ('shade.frag', 'Shade'), ('steady.frag', 'Steady'), ('crisp.frag', 'Crisp'))


def headers():
    glslang = shutil.which('glslang') or shutil.which('glslangValidator')
    if not glslang:
        raise FileNotFoundError('glslang')
    with tempfile.TemporaryDirectory() as scratch:
        output = {}
        for file, name in SHADERS:
            dest = 'opennv_' + name.lower() + '_spv.hpp'
            target = Path(scratch) / dest
            subprocess.run([glslang, '--target-env', 'vulkan1.2', '-V', '--vn', 'openNv' + name,
                            file, '-o', target], cwd=HERE, check=True)
            output['src/d3d9/' + dest] = target.read_text(encoding='utf-8')
    for file in ('scene.hpp', 'gpu.hpp', 'steady.hpp', 'request.hpp', 'exchange.hpp', 'mirror.hpp', 'game.hpp'):
        output['src/d3d9/opennv_' + file] = (HERE / file).read_text(encoding='utf-8')
    return output


def patch(output, replace):
    def change(name, key, value):
        output['src/' + name] = replace(output['src/' + name], key, value)

    def before(name, key, value):
        change(name, key, value + '\n' + key)

    device = 'd3d9/d3d9_device.cpp'
    # This timeline belongs to two Vulkan queues. No KMT wrapper consumes
    # the first NT handle before the child can import its duplicate.
    before('dxvk/dxvk_fence.h', '    uint64_t        initialValue;', '    bool openNvPeer = false;')
    # Use the exporting semaphore itself. No second import or KMT handle.
    fence = 'dxvk/dxvk_fence.h'
    (field, member), = re.findall(r'(?m)^([ \t]*VkSemaphore[ \t]+(m_\w+)[ \t]*(?:=[^;\n]+)?;)',
                                 output['src/' + fence])
    before(fence, field, f'''  public:
    VkSemaphore openNvTimeline() const {{ return {member}; }}
  private:''')
    change('dxvk/dxvk_fence.cpp',
           'if (m_info.sharedType != VK_EXTERNAL_SEMAPHORE_HANDLE_TYPE_FLAG_BITS_MAX_ENUM)\n      initKmtHandles();',
           'if (m_info.sharedType != VK_EXTERNAL_SEMAPHORE_HANDLE_TYPE_FLAG_BITS_MAX_ENUM\n'
           '     && !m_info.openNvPeer)\n      initKmtHandles();')
    before('dxvk/dxvk_cmdlist.h', '    void invalidateDescriptorHeapBinding() {', '''
    VkCommandBuffer openNvGraphicsCommands() {
      m_cmd.execCommands = true;
      return getCmdBuffer(DxvkCmdBuffer::ExecBuffer);
    }

    // The worker normally signals above this value. After worker exit
    // the watchdog can signal exactly this value with the draws disabled.
    void openNvWait(Rc<DxvkFence> peer, uint64_t value) {
      m_waitSemaphores.emplace_back(std::move(peer), value);
    }
''')
    before('d3d9/d3d9_device.h', 'namespace dxvk {',
           '#include <memory>\nnamespace dxvk::flat_light { struct Controller; }\n')
    before('d3d9/d3d9_device.h', '    MemoryFilePool                  m_memoryAllocator;',
           '    std::shared_ptr<flat_light::Controller> m_openNvLight;')
    before(device, 'namespace dxvk {', '#include "opennv_scene.hpp"\n')
    before(device, '    // This option might lead to long-running submissions', '''
    if (pParent->GetInstance()->config().getOption<bool>("d3d9.openNvRayQueries",false))
      m_openNvLight = std::make_shared<flat_light::Controller>(pParent->GetInstance()->config());
''')
    before(device, '    // Head 0 presents last since it paces the whole adapter group.', '''
    if (m_openNvLight) {
      m_openNvLight->missing();
      m_openNvLight->shaded = false;
      m_openNvLight->draws = 0;
      m_openNvLight->world = nullptr;
      m_openNvLight->most = m_openNvLight->widest = m_openNvLight->votes = 0;
      m_dirty.set(D3D9DeviceDirtyFlag::ViewportScissor);
    }
''')
    before(device, '    // Need to update texture masks', '''
    // Shadow maps can be wider than the picture, but only the world is drawn in HDR.
    if (m_openNvLight && m_state.renderTargets[0] != nullptr
        && m_state.renderTargets[0]->GetCommonTexture()->Desc()->Format == D3D9Format::A16B16G16R16F
        && m_state.renderStates[D3DRS_ZENABLE] && m_state.renderStates[D3DRS_ZWRITEENABLE])
      m_openNvLight->drew(m_state.renderTargets[0].ptr(),m_state.renderTargets[0]->GetCommonTexture()->Desc()->Width,
                          m_state.vsConsts->fConsts[14].data);
''')
    before(device, '    if (m_state.depthStencil == ds)', '''
    if (m_openNvLight && m_state.depthStencil != ds) m_openNvLight->draws = 0;''')
    before(device, '    if (unlikely(RenderTargetIndex >= caps::MaxSimultaneousRenderTargets))\n'
           '      return D3DERR_INVALIDCALL;\n\n    D3D9Surface* rt = static_cast<D3D9Surface*>(pRenderTarget);', '''
    if (m_openNvLight && !RenderTargetIndex && m_state.renderTargets[0].ptr() != pRenderTarget) {
      m_openNvLight->draws = 0;
      m_dirty.set(D3D9DeviceDirtyFlag::ViewportScissor);
    }''')
    # Eight pictures together hold more than one can, so they may be drawn from finer ones.
    change(device, '        lodBias += m_d3d9Options.samplerLodBias;',
           '        lodBias += m_d3d9Options.samplerLodBias + (m_openNvLight ? m_openNvLight->finer() : 0.f);')
    # Every picture of the world is drawn a fraction of a pixel aside, for steady.frag.
    before(device, '    // Scissor rectangles. Vulkan does not provide an easy way', '''
    if (m_openNvLight) {
      const auto aside = m_openNvLight->nudge(m_state.renderTargets[0].ptr());
      state.viewport.x += aside.x;
      state.viewport.y += aside.y;
    }
''')
    before(device, '    // Here, Count of 0 will denote whether or not to care about user rects.', '''
    // Gamebryo ends the HDR world pass with a depth-only clear before
    // rendering first-person geometry. HUD and menu draws come later.
    // Before that it may leave this target for a copy or for glow, when
    // water or something shimmering is in view, so the target is remembered.
    if (m_openNvLight && (Flags & D3DCLEAR_ZBUFFER)) {
      m_openNvLight->cleared(Count,Flags,Z,m_state.renderTargets[0].ptr(),extent.width);
      m_openNvLight->draws = 0;
      if (!m_openNvLight->shaded && !Count && !offset.x && !offset.y &&
          Flags == D3DCLEAR_ZBUFFER && Z == 1.0f &&
          m_state.renderTargets[0] != nullptr && m_openNvLight->world == m_state.renderTargets[0].ptr() && m_state.depthStencil != nullptr) {
        auto rt = m_state.renderTargets[0].ptr();
        auto desc = rt->GetCommonTexture()->Desc();
        if (desc->Format == D3D9Format::A16B16G16R16F && desc->Width == extent.width
            && desc->Height == extent.height && !desc->IsBackBuffer) {
          auto target = rt->GetRenderTargetView(false);
          auto depth = m_state.depthStencil->GetCommonTexture()->GetImage();
          if (target != nullptr && depth != nullptr) {
            m_openNvLight->shaded = true;
            m_dirty.set(D3D9DeviceDirtyFlag::ViewportScissor);
            const auto kind = m_openNvLight->choose();
            auto world = m_openNvLight->look(m_state.vertexBuffers[0].vertexBuffer.ptr(),m_state.indices.ptr(),
                                             &m_state.textures[0],16);
            EmitCs([light=m_openNvLight, device=m_dxvkDevice, target, depth, kind, world, fog=m_openNvLight->votes ? m_openNvLight->fog : flat_light::Fog{}] (DxvkContext* ctx) {
              light->run(ctx,device,target,depth,kind,world,fog);
            });
          }
        }
      }
    }
''')
    output.update(headers())
