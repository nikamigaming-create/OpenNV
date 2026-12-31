"""Add optional CPU timing spans to the pinned x86 DXVK build. No Gamebryo logic here."""
from pathlib import Path
import re


# Time the device lock only on the contested path. Fence, allocation and image scopes
# can nest in upload scopes. Never add them up as if they were independent samples.
SCOPES = (
    ('d3d9/d3d9_device.cpp', 'D3D9DeviceEx',
     'CreateTexture CreateCubeTexture CreateVolumeTexture CreateVertexBuffer CreateIndexBuffer '
     'UpdateSurface UpdateTexture LockImage UnlockImage LockBuffer UnlockBuffer UpdateTextureFromBuffer '
     'ThrottleAllocation WaitForResource SynchronizeCsThread ExecuteFlush CreateShaderModule UnmapTextures'),
    ('d3d9/d3d9_swapchain.cpp', 'D3D9SwapChainEx', 'Present SyncFrameLatency'),
    ('dxvk/dxvk_memory.cpp', 'DxvkMemoryAllocator',
     'allocateMemory allocateDeviceMemory freeDeviceMemory createBufferResource createImageResource'),
    ('dxvk/dxvk_device.cpp', 'DxvkDevice', 'waitForSubmission waitForResource waitForFence waitForIdle'),
    ('dxvk/dxvk_queue.cpp', 'DxvkSubmissionQueue', 'submit'),
    ('dxvk/dxvk_cs.cpp', 'DxvkCsThread', 'synchronize'),
    ('util/sync/sync_scoped.cpp', 'ScopedDeviceLock', 'lockContested'),
    ('util/util_unmap.cpp', 'MemoryFilePool', 'alloc free map unmap addChunk freeChunk'),
)

DETAIL = {
    'Present': '0, true',
    'CreateTexture': 'uint64_t(Width) * Height',
    'CreateVertexBuffer': 'Length',
    'CreateIndexBuffer': 'Length',
    'allocateMemory': 'requirements.size',
    'allocateDeviceMemory': 'size',
}


def instrumentation():
    yield 'src/opennv_flight_trace.hpp', (Path(__file__).resolve().parents[1] / 'game-wire/flight_trace.hpp').read_text()


def sample_memory():
    # Public DXVK counters for the x86 texture backing store, independent
    # of the process VA snapshot and the machine-wide GPU counter.
    return """
    if (flight_trace::timeline()) {
      static thread_local uint32_t sampling = 0;
      if (!(sampling++ & 15u)) {
        const auto stats = m_parent->GetAllocator()->getStats();
        flight_trace::Span backing("TextureAllocated", stats.memoryAllocated, true);
        flight_trace::Span used("TextureUsed", stats.memoryUsed, true);
        flight_trace::Span mapped("TextureMapped", stats.memoryMapped, true);
        flight_trace::Span views("TextureViews", m_parent->GetAllocator()->viewBytes(), true);
      }
    }"""


def add_spans(relative, source):
    for path, cls, methods in SCOPES:
        if relative != 'src/' + path:
            continue
        head = '#define OPENNV_FLAT_DXVK\n#include "' + '../' * path.count('/') + 'opennv_flight_trace.hpp"\n'
        for method in methods.split():
            pattern = rf'(?m)^  [\w:<>* &]+ {cls}::{method}\([^;{{}}]*?\)\s*(?:const\s+)?\{{'
            extra = ', ' + DETAIL[method] if method in DETAIL else ''
            body = f'\n    flight_trace::Span openNvSpan("{method}"{extra});'
            if method == 'Present':
                body += sample_memory()
            source, n = re.subn(pattern, lambda match: match[0] + body, source)
            if n != 1:
                raise ValueError(f'Expected one {cls}::{method} in {relative}, found {n}')
        return head + source
    return source
