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
      if (m_openNvLight->missing()) m_textureSlotTracking.samplerStateDirty = ~0u;
      m_openNvLight->shaded = false;
      m_openNvLight->draws = 0;
      m_openNvLight->leave();
      m_openNvLight->most = m_openNvLight->widest = m_openNvLight->votes = 0;
      m_dirty.set(D3D9DeviceDirtyFlag::ViewportScissor);
    }
''')
    before(device, '    // Need to update texture masks', '''
    if (m_openNvLight && m_openNvLight->telling() && m_openNvLight->world && m_state.renderTargets[0].ptr() != m_openNvLight->world)
      for (uint32_t i=0; i<4; ++i)
        if (auto* read = GetCommonTexture(m_state.textures[i]); read && read == m_openNvLight->worldTexture)
          m_openNvLight->tell("reads world at ",i,";");
    // Without hands, in third person, a talk or a chair, no clear comes. Then the
    // world is finished when its picture is made smaller for the glow, or shown.
    if (m_openNvLight && !m_openNvLight->shaded && m_openNvLight->world && m_state.renderTargets[0] != nullptr
        && m_state.renderTargets[0].ptr() != m_openNvLight->world) {
      const auto into = m_state.renderTargets[0]->GetCommonTexture()->Desc();
      if (into->Width < m_openNvLight->widest || into->Format != D3D9Format::A16B16G16R16F)
        for (uint32_t i=0; i<4; ++i)
          if (auto* read = GetCommonTexture(m_state.textures[i]); read && read == m_openNvLight->worldTexture) {
            openNvLightWorld();
            break;
          }
    }
    // Shadow maps can be wider than the picture, but only the world is drawn in HDR.
    if (m_openNvLight && m_state.renderTargets[0] != nullptr
        && m_state.renderTargets[0]->GetCommonTexture()->Desc()->Format == D3D9Format::A16B16G16R16F
        && m_state.renderStates[D3DRS_ZENABLE] && m_state.renderStates[D3DRS_ZWRITEENABLE])
      if (m_openNvLight->drew(m_state.renderTargets[0].ptr(),m_state.renderTargets[0]->GetCommonTexture()->Desc()->Width,
                              m_state.vsConsts->fConsts[14].data)) {
        m_openNvLight->worldTexture = m_state.renderTargets[0]->GetCommonTexture();
        m_openNvLight->worldView = m_state.renderTargets[0]->GetRenderTargetView(false);
        m_openNvLight->worldDepth = m_state.depthStencil != nullptr ? m_state.depthStencil->GetCommonTexture()->GetImage() : nullptr;
      }
''')
    before(device, '    if (m_state.depthStencil == ds)', '''
    if (m_openNvLight && m_state.depthStencil != ds) m_openNvLight->draws = 0;''')
    before(device, '    if (unlikely(RenderTargetIndex >= caps::MaxSimultaneousRenderTargets))\n'
           '      return D3DERR_INVALIDCALL;\n\n    D3D9Surface* rt = static_cast<D3D9Surface*>(pRenderTarget);', '''
    if (m_openNvLight && !RenderTargetIndex && m_state.renderTargets[0].ptr() != pRenderTarget) {
      if (m_openNvLight->telling() && pRenderTarget) {
        const auto next = static_cast<D3D9Surface*>(pRenderTarget)->GetCommonTexture()->Desc();
        m_openNvLight->tell(m_openNvLight->draws," drawn; to#",flat_light::Controller::name(pRenderTarget),"/",next->Width,"x",next->Height,"f",uint32_t(next->Format));
      }
      m_openNvLight->draws = 0;
      m_dirty.set(D3D9DeviceDirtyFlag::ViewportScissor);
    }''')
    before(device, '    D3D9Surface* dst = static_cast<D3D9Surface*>(pDestSurface);\n    D3D9Surface* src = static_cast<D3D9Surface*>(pSourceSurface);\n\n    if (unlikely(src == nullptr || dst == nullptr))\n      return D3DERR_INVALIDCALL;\n\n    D3D9CommonTexture* dstTextureInfo', '''
    if (m_openNvLight) m_openNvLight->tell("copy#",flat_light::Controller::name(pSourceSurface),">#",flat_light::Controller::name(pDestSurface),";");''')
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
    // With hands or a weapon in view Gamebryo ends the HDR world pass with
    // a depth-only clear before it draws them. HUD and menus come later.
    // Before that it may leave this target for a copy or for glow, when
    // water or something shimmering is in view, so the target is remembered.
    if (m_openNvLight && (Flags & D3DCLEAR_ZBUFFER)) {
      m_openNvLight->cleared(Count,Flags,Z,m_state.renderTargets[0].ptr(),extent.width);
      m_openNvLight->draws = 0;
      if (!Count && !offset.x && !offset.y && Flags == D3DCLEAR_ZBUFFER && Z == 1.0f
          && m_state.renderTargets[0] != nullptr && m_openNvLight->world == m_state.renderTargets[0].ptr()
          && m_openNvLight->worldView != nullptr && m_openNvLight->worldView->image()->info().extent.width == extent.width
          && m_openNvLight->worldView->image()->info().extent.height == extent.height)
        openNvLightWorld();
    }
''')
    before('d3d9/d3d9_device.h', '    MemoryFilePool                  m_memoryAllocator;', '    void openNvLightWorld();')
    before(device, '  HRESULT STDMETHODCALLTYPE D3D9DeviceEx::SetRenderTargetInternal(', '''
  // Once in a picture, over the finished world and under everything that comes later.
  void D3D9DeviceEx::openNvLightWorld() {
    if (m_openNvLight->shaded || m_openNvLight->worldView == nullptr || m_openNvLight->worldDepth == nullptr) return;
    m_openNvLight->shaded = true;
    m_dirty.set(D3D9DeviceDirtyFlag::ViewportScissor);
    const auto kind = m_openNvLight->choose();
    auto world = m_openNvLight->look(m_state.vertexBuffers[0].vertexBuffer.ptr(),m_state.indices.ptr(),
                                     &m_state.textures[0],16);
    EmitCs([light=m_openNvLight, device=m_dxvkDevice, target=m_openNvLight->worldView, depth=m_openNvLight->worldDepth, kind, world,
            fog=m_openNvLight->votes ? m_openNvLight->fog : flat_light::Fog{}] (DxvkContext* ctx) {
      light->run(ctx,device,target,depth,kind,world,fog);
    });
  }
''')
    output.update(headers())
