"""Adapt the private x86 managed-texture allocator. Keep DXVK's page lists and file lifetime."""


def edit(source, original, replacement, count=1):
    if source.count(original) != count:
        raise ValueError(f'Unexpected DXVK allocator near {original!r}')
    return source.replace(original, replacement)


def header(text):
    # The first valid allocation has index zero. EnsureBufferExists checks
    # this operator before copying a region to a D3D9 texture buffer.
    text = edit(text, 'return m_allocation > 0;;', 'return m_allocation >= 0;')
    return edit(text, '    MemoryFilePool();', '''    explicit MemoryFilePool(bool pack = false);

    uint32_t viewBytes() const {
      return m_openNvViews.load(std::memory_order_relaxed);
    }

    uint64_t texturePressure() const {
      auto bytes = m_memoryMapped.load(std::memory_order_relaxed);
      return m_packTextures ? std::max<uint64_t>(bytes, viewBytes()) : bytes;
    }

  private:
    const bool m_packTextures;
    // Only map and unmap write, under the existing pool mutex. Telemetry
    // and the eviction loop can sample without taking another lock.
    std::atomic<uint32_t> m_openNvViews = { 0u };
  public:''')


def allocator(text):
    text = '#include "../opennv_texture_chunks.hpp"\n' + edit(
        text, 'MemoryFilePool::MemoryFilePool()\n  : m_poolAllocator(m_pageAllocator) {',
        '''MemoryFilePool::MemoryFilePool(bool pack)
  : m_packTextures(pack && MemoryFile().granularity() == opennv::mapping),
    m_poolAllocator(m_pageAllocator) {
    static_assert(DxvkPageAllocator::PageSize == opennv::mapping);
    static_assert(DxvkPageAllocator::MaxChunkSize == opennv::units(opennv::budget, true));
    static_assert(DefaultChunkSize == opennv::budget);
    static_assert(sizeof(size_t) == 4);''')
    # Preserve allocation indices, byte sizes and chunk indices. Scale only
    # the inputs to this pool's existing allocators, including the free path.
    text = edit(text, '    if (size <= DxvkPageAllocator::MaxChunkSize) {',
                '''    const auto units = opennv::units(size, m_packTextures);
    if (units <= DxvkPageAllocator::MaxChunkSize) {''')
    text = edit(text, '(size <= DxvkPoolAllocator::MaxSize', '(units <= DxvkPoolAllocator::MaxSize', 2)
    text = edit(text, 'm_poolAllocator.alloc(size)', 'm_poolAllocator.alloc(units)', 2)
    text = edit(text, 'm_pageAllocator.alloc(size, 1u)', 'm_pageAllocator.alloc(units, 1u)', 2)
    text = edit(text, '    if (allocInfo.size <= DxvkPageAllocator::MaxChunkSize) {',
                '''    const auto units = opennv::units(allocInfo.size, m_packTextures);
    if (units <= DxvkPageAllocator::MaxChunkSize) {''')
    text = edit(text, '(allocInfo.size <= DxvkPoolAllocator::MaxSize', '(units <= DxvkPoolAllocator::MaxSize')
    text = edit(text, '.free(allocInfo.address, allocInfo.size)', '.free(allocInfo.address, units)', 2)
    text = edit(text, '    while (chunkSize < minSize)\n      chunkSize <<= 1u;',
                '''    if (m_packTextures) {
      chunkSize = opennv::textureChunk(minSize);
      if (!chunkSize) throw DxvkError("Invalid texture mapping size");
    } else {
      while (chunkSize < minSize)
        chunkSize <<= 1u;
    }''')
    text = edit(text, 'm_pageAllocator.addChunk(chunkSize)',
                'm_pageAllocator.addChunk(opennv::units(chunkSize, m_packTextures))')

    # Windows maps from a multiple of its allocation granularity. Several
    # textures may use one view, or separately map overlapping pages. Each
    # region owns its bytes and holds its mapping while locked.
    text = edit(text, '''        auto chunkOffset = allocInfo.address & DxvkPageAllocator::ChunkAddressMask;

        auto pageSize = chunk.file.granularity();
        auto pageOffset = (chunkOffset % pageSize);

        auto pageLo = (chunkOffset / pageSize);
        auto pageHi = (chunkOffset + allocInfo.size - 1u) / pageSize;''',
                '''        auto chunkOffset = opennv::offset(uint32_t(allocInfo.address & DxvkPageAllocator::ChunkAddressMask),
                                            m_packTextures);
        const auto pageSize = chunk.file.granularity();
        const auto [pageLo, pageHi, pageOffset] = opennv::view(chunkOffset, allocInfo.size, pageSize);''', 2)
    text = edit(text, '      m_memoryMapped += allocInfo.size;', '      size_t extent = 0;')
    text = edit(text, '        allocInfo.mapPtr = allocInfo.file.map(0u, allocInfo.size);',
                '        extent = allocInfo.size;\n        allocInfo.mapPtr = allocInfo.file.map(0u, extent);')
    text = edit(text, '''          if (!(page.mapCount++))
            page.mapPtr = chunk.file.map(chunkOffset - pageOffset, pageSize);

          allocInfo.mapPtr = reinterpret_cast<char*>(page.mapPtr) + pageOffset;''',
                '''          if (!page.mapCount) {
            extent = pageSize;
            page.mapPtr = chunk.file.map(chunkOffset - pageOffset, extent);
          }
          if (page.mapPtr) {
            ++page.mapCount;
            allocInfo.mapPtr = static_cast<char*>(page.mapPtr) + pageOffset;
          }''')
    text = edit(text, '''          auto mapPtr = chunk.file.map(pageLo * pageSize, (pageHi - pageLo + 1u) * pageSize);
          allocInfo.mapPtr = reinterpret_cast<char*>(mapPtr) + pageOffset;''',
                '''          extent = (pageHi - pageLo + 1u) * pageSize;
          if (auto ptr = chunk.file.map(pageLo * pageSize, extent))
            allocInfo.mapPtr = static_cast<char*>(ptr) + pageOffset;''')
    text = edit(text, '    }\n\n    return allocInfo.mapPtr;', '''      if (!allocInfo.mapPtr) {
        --allocInfo.mapCount;
        return nullptr;
      }
      m_memoryMapped += allocInfo.size;
      m_openNvViews.store(viewBytes() + extent, std::memory_order_relaxed);
    }

    return allocInfo.mapPtr;''')
    text = edit(text, '      m_memoryMapped -= allocInfo.size;',
                '      size_t extent = 0;\n      m_memoryMapped -= allocInfo.size;')
    text = edit(text, '        allocInfo.file.unmap(allocInfo.mapPtr);',
                '        extent = allocInfo.size;\n        allocInfo.file.unmap(allocInfo.mapPtr);')
    text = edit(text, '            chunk.file.unmap(page.mapPtr);',
                '            extent = pageSize;\n            chunk.file.unmap(page.mapPtr);')
    text = edit(text, '          chunk.file.unmap(basePtr);',
                '          extent = (pageHi - pageLo + 1u) * pageSize;\n          chunk.file.unmap(basePtr);')
    return edit(text, '      allocInfo.mapPtr = nullptr;',
                '      m_openNvViews.store(viewBytes() - extent, std::memory_order_relaxed);\n'
                '      allocInfo.mapPtr = nullptr;')


def device(text):
    text = edit(text, '    , m_memoryAllocator    ( )',
                '    , m_memoryAllocator    ( m_d3d9Options.openNvTexturePacking )')
    # A missing view is not an uninitialized texture. Under the device
    # guard, evict only unlocked views, retry once, and leave the old file
    # intact on failure. Never try to copy from a failed map into a buffer.
    text = edit(text, '    bool needsBuffer = mapPtr == nullptr;', '''    if (unlikely(!mapPtr &&
        pResource->GetMapMode() == D3D9_COMMON_TEXTURE_MAP_MODE_UNMAPPABLE)) {
      flight_trace::Span retry("RetryTextureLock", 0, true);
      UnmapTextures(true);
      mapPtr = pResource->GetData(Subresource);
      if (!mapPtr)
        return E_OUTOFMEMORY;
    }

    bool needsBuffer = mapPtr == nullptr;''')
    text = edit(text, '  void D3D9DeviceEx::UnmapTextures() {',
                '  void D3D9DeviceEx::UnmapTextures(bool emergency) {')
    text = edit(text, 'if (likely(mappedMemory < uint32_t(m_d3d9Options.textureMemory)))',
                'if (likely(!emergency && mappedMemory < uint32_t(m_d3d9Options.textureMemory)))')
    text = edit(text, 'uint32_t threshold = (m_d3d9Options.textureMemory / 4) * 3;',
                'uint32_t threshold = emergency ? 0u : (m_d3d9Options.textureMemory / 4) * 3;')
    return edit(text, 'm_memoryAllocator.getStats().memoryMapped', 'm_memoryAllocator.texturePressure()', 2)
