"""Keep the second copy of every model in a file, as pictures already are, instead of in the game's 4 GB.

A managed buffer has one copy for the graphics card and one for the game to lock. The second is only touched while
the game holds the lock and while it is uploaded, so only then is it mapped. All other buffers stay as they are.
"""
from texture_pool import edit

FILES = ('src/d3d9/d3d9_common_buffer.h', 'src/d3d9/d3d9_common_buffer.cpp', 'src/d3d9/d3d9_initializer.cpp')


def header(text):
    text = edit(text, '#include "../dxvk/dxvk_cs.h"\n', '#include "../dxvk/dxvk_cs.h"\n#include "../util/util_unmap.h"\n')
    text = edit(text, '    void PreLoad();\n', '''    void PreLoad();

    // A buffer that the game locks all the time keeps its view.
    static constexpr uint32_t OpenNvBusy = 16;

    bool OpenNvInFile() const { return bool(m_openNvFile); }
    uint8_t* OpenNvMap() {
      return static_cast<uint8_t*>(OpenNvInFile() ? m_openNvFile.map() : m_allocation->mapPtr());
    }
    void OpenNvLocked() { m_openNvLocks += OpenNvInFile() && m_openNvLocks < OpenNvBusy; }
    void OpenNvRelease() {
      if (OpenNvInFile() && !m_lockCount && m_openNvLocks < OpenNvBusy)
        m_openNvFile.unmap();
    }
    // The graphics card writes into this copy only after ProcessVertices. Then it must be an ordinary one.
    bool OpenNvLeaveFile();
''')
    return edit(text, '    Rc<DxvkResourceAllocation>  m_allocation;\n',
                '    Rc<DxvkResourceAllocation>  m_allocation;\n\n'
                '    MemoryFileRegion            m_openNvFile;\n'
                '    uint32_t                    m_openNvLocks = 0;\n')


def source(text):
    text = edit(text, '''    if (m_mapMode == D3D9_COMMON_BUFFER_MAP_MODE_BUFFER)
      m_stagingBuffer = CreateStagingBuffer();
''', '''    if (auto* files = m_parent->OpenNvBufferFiles(); files && m_desc.Pool == D3DPOOL_MANAGED)
      m_openNvFile = MemoryFileRegion(*files, m_desc.Size);
    if (m_mapMode == D3D9_COMMON_BUFFER_MAP_MODE_BUFFER && !OpenNvInFile())
      m_stagingBuffer = CreateStagingBuffer();
''')
    text = edit(text, '    m_allocation = GetMapBuffer()->storage();',
                '    if (!OpenNvInFile())\n      m_allocation = GetMapBuffer()->storage();')
    text = edit(text, '      info.access |= VK_ACCESS_TRANSFER_WRITE_BIT;\n', '''      info.access |= VK_ACCESS_TRANSFER_WRITE_BIT;

      // The traced light reads a model from here when it has no other copy on the card.
      if (m_desc.Pool == D3DPOOL_MANAGED) {
        info.usage  |= VK_BUFFER_USAGE_TRANSFER_SRC_BIT;
        info.access |= VK_ACCESS_TRANSFER_READ_BIT;
      }
''')
    return edit(text, '  void D3D9CommonBuffer::PreLoad() {', '''  bool D3D9CommonBuffer::OpenNvLeaveFile() {
    if (!OpenNvInFile())
      return true;
    const auto* old = OpenNvMap();
    if (!old || m_lockCount)
      return false;
    m_stagingBuffer = CreateStagingBuffer();
    m_allocation = m_stagingBuffer->storage();
    std::memcpy(m_allocation->mapPtr(), old, m_desc.Size);
    m_openNvFile = MemoryFileRegion();
    return true;
  }


  void D3D9CommonBuffer::PreLoad() {''')


def initializer(text):
    return edit(text, '    if (pBuffer->GetMapMode() == D3D9_COMMON_BUFFER_MAP_MODE_BUFFER)\n', '''    if (pBuffer->OpenNvInFile()) {
      auto* data = pBuffer->OpenNvMap();
      if (!data)
        throw DxvkError("D3D9: InitBuffer: map failed");
      std::memset(data, 0, pBuffer->Desc()->Size);
      pBuffer->OpenNvRelease();
    } else if (pBuffer->GetMapMode() == D3D9_COMMON_BUFFER_MAP_MODE_BUFFER)
''')


def device_header(text):
    text = edit(text, '    MemoryFilePool* GetAllocator() {', '''    MemoryFilePool* OpenNvBufferFiles() {
      return m_d3d9Options.openNvBufferFiles && !CanOnlySWVP() ? &m_openNvBufferFiles : nullptr;
    }

    // Under the device lock. Makes room among the pictures once if the address space has no gap.
    uint8_t* OpenNvMapBuffer(D3D9CommonBuffer* buffer) {
      auto* data = buffer->OpenNvMap();
      if (!data) {
        UnmapTextures(true);
        data = buffer->OpenNvMap();
      }
      return data;
    }

    MemoryFilePool* GetAllocator() {''')
    return edit(text, '    MemoryFilePool                  m_memoryAllocator;',
                '    MemoryFilePool                  m_memoryAllocator;\n'
                '    MemoryFilePool                  m_openNvBufferFiles { true };')


def device(text):
    text = edit(text, '      data = reinterpret_cast<uint8_t*>(pResource->GetMappedSlice()->mapPtr());',
                '      data = OpenNvMapBuffer(pResource);\n      if (!data)\n        return E_OUTOFMEMORY;')
    text = edit(text, '    pResource->IncrementLockCount();\n\n    // We just mapped a buffer',
                '    pResource->IncrementLockCount();\n    pResource->OpenNvLocked();\n\n    // We just mapped a buffer')
    text = edit(text, '    auto srcSlice = pResource->GetMappedSlice();\n\n    D3D9Range& range',
                '    auto* source = OpenNvMapBuffer(pResource);\n    if (!source)\n      return E_OUTOFMEMORY;\n\n    D3D9Range& range')
    text = edit(text, '    void* srcData = reinterpret_cast<uint8_t*>(srcSlice->mapPtr()) + range.min;',
                '    void* srcData = source + range.min;')
    text = edit(text, '    memcpy(slice.mapPtr, srcData, range.max - range.min);\n\n    EmitCs([\n      cDstSlice  = dstBuffer,',
                '    memcpy(slice.mapPtr, srcData, range.max - range.min);\n    pResource->OpenNvRelease();\n\n'
                '    EmitCs([\n      cDstSlice  = dstBuffer,')
    text = edit(text, '    // Nothing else to do for directly mapped buffers. Those were already written.',
                '    pResource->OpenNvRelease();\n\n    // Nothing else to do for directly mapped buffers. Those were already written.')
    return edit(text, '    if (dst->GetMapMode() == D3D9_COMMON_BUFFER_MAP_MODE_BUFFER) {\n      EmitCs([',
                '    if (!dst->OpenNvLeaveFile())\n      return E_OUTOFMEMORY;\n'
                '    if (dst->GetMapMode() == D3D9_COMMON_BUFFER_MAP_MODE_BUFFER) {\n      EmitCs([')
