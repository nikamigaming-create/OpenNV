"""Rebuild the OpenNV flat D3D9 layer from a pinned public DXVK checkout on Windows."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess

import buffer_files
import dxvk_spans
import OpenNVGraphics as graphics
import texture_pool

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TAG = 'v3.2.1'
REVISION = '83247ae03db742faee609d31619a86dcdbfe0a3e'
UPSTREAM = 'https://github.com/doitsujin/dxvk.git'
MODULES = ('include/spirv', 'include/vulkan', 'subprojects/libdisplay-info', 'subprojects/dxbc-spirv')
OPTIONS = ('--buildtype=release', '--wrap-mode=nodownload', '-Denable_d3d9=true', '-Denable_d3d8=false',
           '-Denable_dxgi=false', '-Denable_d3d10=false', '-Denable_d3d11=false')


def git(path, *args):
    return subprocess.check_output(['git', '-C', path, *args], encoding='utf-8')


def check_source(src):
    if not (src / '.git').is_dir() or git(src, 'rev-parse', 'HEAD').strip() != REVISION:
        raise ValueError(f'Expected DXVK {TAG} at {src}')
    for module in (*MODULES, 'subprojects/dxbc-spirv/submodules/spirv_headers'):
        parent, relative = (src / MODULES[-1], 'submodules/spirv_headers') if module.endswith('spirv_headers') else (src, module)
        if git(src / module, 'rev-parse', 'HEAD').strip() != git(parent, 'rev-parse', 'HEAD:' + relative).strip():
            raise ValueError(f'Missing or mismatched submodule {module}')
        if git(src / module, 'status', '--porcelain', '--untracked-files=normal').strip():
            raise ValueError(f'Local edits in submodule {module}')


def replace_once(text, before, after):
    if text.count(before) != 1:
        raise ValueError(f'Unexpected DXVK source near {before!r}')
    return text.replace(before, after)


def overlay_swapchain(text):
    # Complete the normal submit, buffer rotation and dirty flags under
    # the original device guard. The next Present still honors the prior
    # limit, even if two callers enter on different threads.
    text = replace_once(text, '    m_parent->SetMostRecentlyUsedSwapchain(this);',
                        '    m_openNvPending.synchronize();\n    m_parent->SetMostRecentlyUsedSwapchain(this);')
    text = replace_once(text, '    SyncFrameLatency();',
                        '    if (!m_parent->GetOptions()->openNvWaitOutsideLock)\n      SyncFrameLatency();')
    text = replace_once(text, '      PresentImage(presentInterval);\n      return D3D_OK;',
                        '      PresentImage(presentInterval);\n'
                        '      if (!options->openNvWaitOutsideLock) return D3D_OK;')
    end = '      return D3DERR_DEVICEREMOVED;\n#endif\n    }\n  }'
    text = replace_once(text, end, end.removesuffix('  }') + '''
    // Retain the exact fence and target across a window change or reset.
    // Do not touch the device, window or swap chain after releasing the guard.
    sync::SyncPoint point(m_wctx->frameLatencySignal, m_wctx->frameId - GetActualFrameLatency());
    m_openNvPending = point;
    lock = D3D9DeviceLock{};
    flight_trace::Span latency("SyncFrameLatency");
    point.synchronize();
    return D3D_OK;
  }''')
    return text


def overlay(name, text):
    if name == 'src/util/config/config.cpp':
        # Keep the upstream New Vegas defaults when a portable install or the
        # private game slot is named something other than "Fallout New Vegas".
        pattern = r'\\FalloutNV(Launcher)?\.exe$'
        text = replace_once(text, r'\\Fallout( -)? New Vegas.*\\(FalloutNV)?(Launcher)?\.exe$', pattern)
        start = '    { R"(' + pattern + ')", {{'
        # The flat terrain clock does not rescale Havok. Keep ordinary play
        # capped on profiles without a high-frame-rate physics fix. A user's
        # explicit DXVK settings take precedence over application defaults.
        return replace_once(text, start, start + '\n      { "d3d9.openNvTexturePacking",         "True" },'
                                                 '\n      { "d3d9.openNvBufferFiles",            "True" },'
                                                 '\n      { "d3d9.maxFrameRate",                   "60" },')
    if name == 'src/d3d9/d3d9_options.h':
        return replace_once(text, '    bool extraFrontbuffer;',
                            '    bool extraFrontbuffer;\n    bool openNvWaitOutsideLock;\n    bool openNvTexturePacking;\n    bool openNvBufferFiles;')
    if name == 'src/d3d9/d3d9_options.cpp':
        return replace_once(text, '    this->extraFrontbuffer',
                            '    this->openNvTexturePacking = config.getOption<bool>("d3d9.openNvTexturePacking", false);\n'
                            '    this->openNvBufferFiles = config.getOption<bool>("d3d9.openNvBufferFiles", false);\n'
                            '    this->openNvWaitOutsideLock = config.getOption<bool>("d3d9.openNvWaitOutsideLock", false);\n'
                            '    this->extraFrontbuffer')
    if name == 'src/util/util_unmap.h':
        return texture_pool.header(text)
    if name == 'src/util/util_unmap.cpp':
        text = texture_pool.allocator(text)
    if name == 'src/d3d9/d3d9_device.h':
        text = replace_once(text, '    void UnmapTextures();', '    void UnmapTextures(bool emergency = false);')
        return buffer_files.device_header(text)
    if name == 'src/d3d9/d3d9_device.cpp':
        # Shader storage keeps the upstream behavior.
        text = buffer_files.device(texture_pool.device(text))
    if name == 'src/d3d9/d3d9_common_buffer.h':
        return buffer_files.header(text)
    if name == 'src/d3d9/d3d9_common_buffer.cpp':
        text = buffer_files.source(text)
    if name == 'src/d3d9/d3d9_initializer.cpp':
        text = buffer_files.initializer(text)
    if name == 'src/d3d9/d3d9_swapchain.h':
        return replace_once(text, '    uint32_t                  m_frameLatencyCap',
                            '    sync::SyncPoint           m_openNvPending;\n'
                            '    uint32_t                  m_frameLatencyCap')
    if name == 'src/d3d9/d3d9_swapchain.cpp':
        text = overlay_swapchain(text)
    if name == 'version.h.in':
        return replace_once(text, '"@VCS_TAG@"', '"@VCS_TAG@ OpenNV flat"')
    if name == 'src/d3d9/version.rc':
        return replace_once(text, '"Direct3D 9 Runtime"', '"OpenNV flat (modified DXVK 3.2.1)"')
    return dxvk_spans.add_spans(name, text)


def fingerprint(text):
    return sha256(text.encode('utf-8')).hexdigest()


def prepare(src, rays=False):
    # The only writable source is this dedicated clone. Re-read the pinned originals,
    # never stack patches, and stop if any generated file has since been edited by hand.
    manifest = src.parent / 'overlay.json'
    previous = json.loads(manifest.read_text()) if manifest.exists() else {}
    files = ['src/' + path for path, _, _ in dxvk_spans.SCOPES]
    files += ['version.h.in', 'src/d3d9/version.rc', 'src/util/config/config.cpp',
              'src/d3d9/d3d9_options.h', 'src/d3d9/d3d9_options.cpp', 'src/d3d9/d3d9_swapchain.h',
              'src/util/util_unmap.h', 'src/d3d9/d3d9_device.h']
    files += [name for name in buffer_files.FILES if name not in files]
    if rays:
        import lighting
        files.extend(lighting.EXTRA)
    originals = {f: git(src, 'show', REVISION + ':' + f) for f in files}
    output = {f: overlay(f, value) for f, value in originals.items()}
    if rays:
        lighting.patch(output, replace_once)
    output.update(dxvk_spans.instrumentation())
    output['src/opennv_texture_chunks.hpp'] = (HERE / 'texture_chunks.hpp').read_text(encoding='utf-8')
    changes = set(git(src, 'diff', '--name-only', 'HEAD').splitlines())
    changes.update(git(src, 'ls-files', '--others', '--exclude-standard').splitlines())
    unexpected = changes - output.keys() - {'subprojects/.wraplock'}
    if unexpected or git(src, 'diff', '--cached', '--name-only').strip():
        raise ValueError(f'Unexpected changes in DXVK clone {src}: {sorted(unexpected)}')
    writes = {}
    for name, text in output.items():
        path = src / name
        if path.resolve() != path:
            raise ValueError(f'Redirected output {path}')
        current = path.read_text(encoding='utf-8') if path.exists() else None
        if current == text:
            continue
        if current is not None and current != originals.get(name) and fingerprint(current) != previous.get(name):
            raise ValueError(f'Preserving local changes in {path}')
        writes[path] = text
    for path, text in writes.items():
        path.write_text(text, encoding='utf-8')
    manifest.write_text(json.dumps({name: fingerprint(t) for name, t in output.items()}, indent=2))


def verify(dll):
    image = dll.read_bytes()
    if len(image) < 64 or image[:2] != b'MZ':
        raise ValueError('Not a DLL')
    pe, = struct.unpack_from('<I', image, 60)
    if pe + 26 > len(image) or image[pe:pe + 6] != b'PE\0\0L\x01':
        raise ValueError('Expected x86')
    flags, kind = struct.unpack_from('<HH', image, pe + 22)
    if not flags & 0x2000 or kind != 0x10b:
        raise ValueError('Expected PE32 DLL')
    exports = subprocess.check_output(['dumpbin', '/nologo', '/exports', dll], errors='replace', text=True)
    for symbol in ('Direct3DCreate9', 'Direct3DCreate9Ex', 'D3DPERF_SetOptions',
                   'D3DPERF_GetStatus', 'D3DPERF_BeginEvent', 'D3DPERF_EndEvent'):
        if not any(symbol in line.split() for line in exports.splitlines()):
            raise ValueError(f'Missing export {symbol}')
    return sha256(image).hexdigest()


def bundle(out):
    """Produce a portable mod and a matching MO2 helper inside the build slot only."""
    mod = out / 'mods/OpenNV Smooth Land'
    code = mod / graphics.LAND
    dxvk = mod / graphics.FLAT
    code.parent.mkdir(parents=True, exist_ok=True)
    dxvk.parent.mkdir(parents=True, exist_ok=True)
    (out / 'plugins').mkdir(exist_ok=True)
    source = HERE.parent / 'smooth-land/mod' / graphics.LAND
    shutil.copyfile(source, code)
    shutil.copyfile(source.with_suffix('.ini'), code.with_suffix('.ini'))
    shutil.copyfile(HERE / 'OpenNVGraphics.py', out / 'plugins/OpenNVGraphics.py')
    for license_file in out.glob('*-LICENSE.txt'):
        shutil.copyfile(license_file, dxvk.parent / license_file.name)
    staged = dxvk.with_suffix('.new')
    shutil.copyfile(out / 'd3d9.dll', staged)
    staged.replace(dxvk)
    pair = {graphics.FLAT: graphics.digest(dxvk), graphics.LAND: graphics.digest(code)}
    dxvk.with_name('build.json').write_text(json.dumps(pair, indent=2), encoding='utf-8')
    if graphics.package(lambda p: mod / p if (mod / p).is_file() else None) != (dxvk, False):
        raise ValueError('Inconsistent flat package')
    print('Shared Smooth Land SHA256', pair[graphics.LAND])


def check_pool(src, obj):
    # Exercise the linked x86 allocator and file views before publishing
    # the DLL. The first region, fragmented reuse and final release matter
    # even when a real graphics device is unavailable on the build host.
    test = obj / 'test_texture_pool.exe'
    includes = [src / name for name in ('src', 'include', 'include/vulkan/include', 'include/spirv/include')]
    subprocess.run(['cl', '/nologo', '/EHsc', '/std:c++17', '/O2', '/MT', '/DNOMINMAX',
                    '/D_WIN32_WINNT=0xa00', '/DDXVK_WSI_WIN32', *(f'/I{path}' for path in includes),
                    HERE / 'test_texture_pool.cpp', f'/Fo{test.with_suffix(".obj")}', f'/Fe{test}', '/link',
                    obj / 'src/dxvk/libdxvk.a.p/dxvk_allocator.cpp.obj', obj / 'src/util/libutil.a',
                    'user32.lib', 'shell32.lib', 'advapi32.lib'], check=True)
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(('FC_', 'OPENNV_'))}
    subprocess.run([test], env=env, check=True, timeout=30)


def check_world(src, obj):
    # The reader of the game's scene on a small scene of our own making.
    test = obj / 'test_world.exe'
    includes = [src / 'include/vulkan/include', src / 'src/d3d9']
    subprocess.run(['cl', '/nologo', '/EHsc', '/std:c++17', '/O2', '/MT', '/W4', '/WX', '/wd4191', '/wd4100', *(f'/I{path}' for path in includes),
                    HERE / 'test_world.cpp', f'/Fo{test.with_suffix(".obj")}', f'/Fe{test}'], check=True)
    subprocess.run([test], check=True, timeout=30)


def check_delivery(obj):
    # Who wakes the game when the light's helper dies or hangs, and that a late picture or strip never reads past its end.
    test = obj / 'test_ray_delivery.exe'
    subprocess.run(['cl', '/nologo', '/EHsc', '/std:c++17', '/O2', '/MT', '/W4', '/WX',
                    HERE / 'test_ray_delivery.cpp', f'/Fo{test.with_suffix(".obj")}', f'/Fe{test}'], check=True)
    subprocess.run([test], check=True, timeout=30)


def build(work, jobs, rays=False):
    if os.environ.get('VSCMD_ARG_TGT_ARCH') != 'x86':
        raise ValueError('Use build.cmd with the x86 Visual C++ tools')
    for binary in ('git', 'cl', 'dumpbin', 'meson', 'ninja'):
        if not shutil.which(binary):
            raise FileNotFoundError(binary)
    if not (shutil.which('glslang') or shutil.which('glslangValidator')):
        raise FileNotFoundError('glslang')
    work.mkdir(parents=True, exist_ok=True)
    src, obj = work / 'source', work / 'build'
    if not src.exists():
        subprocess.run(['git', 'clone', '--branch', TAG, '--depth', '1', '--recurse-submodules',
                        '--shallow-submodules', '--jobs', '4', UPSTREAM, src], check=True)
    check_source(src)
    prepare(src, rays)
    command = ['meson', 'setup']
    if (obj / 'build.ninja').exists():
        command.append('--reconfigure')
    subprocess.run([*command, obj, src, *OPTIONS], check=True)
    subprocess.run(['ninja', '-C', obj, '-j', str(jobs), 'src/d3d9/d3d9.dll'], check=True)
    binary = obj / 'src/d3d9/d3d9.dll'
    digest = verify(binary)
    check_pool(src, obj)
    if rays:
        check_world(src, obj)
        check_delivery(obj)
    out = work / 'current'
    out.mkdir(exist_ok=True)
    if rays:
        subprocess.run([HERE / 'rays/build.cmd', work], check=True)
        helper = obj / 'OpenNVRay.exe'
        staged = out / 'OpenNVRay.new'
        shutil.copyfile(helper, staged)
        staged.replace(out / 'OpenNVRay.exe')
    notices = {'DXVK': 'LICENSE', 'dxbc-spirv': 'subprojects/dxbc-spirv/LICENSE',
               'libdisplay-info': 'subprojects/libdisplay-info/LICENSE',
               'SPIRV': 'include/spirv/LICENSE',
               'dxbc-SPIRV': 'subprojects/dxbc-spirv/submodules/spirv_headers/LICENSE',
               'Vulkan': 'include/vulkan/LICENSE.md'}
    for path in (src / 'include/vulkan/LICENSES').glob('*.txt'):
        notices['Vulkan-' + path.stem] = path.relative_to(src)
    for name, notice in notices.items():
        shutil.copyfile(src / notice, out / (name + '-LICENSE.txt'))
    staged = out / 'd3d9.new'
    shutil.copyfile(binary, staged)
    staged.replace(out / 'd3d9.dll')
    bundle(out)
    if rays:
        folder = (out / 'mods/OpenNV Smooth Land' / graphics.FLAT).parent
        shutil.copyfile(out / 'OpenNVRay.exe', folder / 'OpenNVRay.exe')
        for root in (folder, out):
            receipt = {key: graphics.digest(root / key) for key in graphics.RAY_FILES}
            (root / 'ray.json').write_text(json.dumps(receipt, indent=2), encoding='utf-8')
            graphics.lighting_files(root)
    print(f'OpenNV flat x86 built from DXVK {REVISION}\n{out / "d3d9.dll"}\nSHA256 {digest}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, default=ROOT / 'local/dxvk')
    parser.add_argument('--jobs', type=int, default=8)
    parser.add_argument('--rays', action='store_true', help='build the opt-in ray query prototype in a separate lighting directory')
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error('Use a positive build job count')
    work = args.work.resolve()
    build(work / 'lighting' if args.rays else work, args.jobs, args.rays)
