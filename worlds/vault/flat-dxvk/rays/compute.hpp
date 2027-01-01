#pragma once
// A visible-surface triangle mesh reconstructed afresh from this frame's
// sampled depth, followed by a ray-query visibility pass.
namespace opennv_light {
struct Buffer {
  VkBuffer handle = VK_NULL_HANDLE;
  VkDeviceMemory memory = VK_NULL_HANDLE;
  VkDeviceAddress address = 0;
  VkDeviceSize bytes = 0;
  void* host = nullptr;
  void allocate(const Api& vk, VkDeviceSize size, VkBufferUsageFlags usage, bool mapped = false) {
    require(size && size <= (128ull << 20), "unsupported lighting buffer size");
    bytes = size;
    VkBufferCreateInfo ci = { VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO };
    ci.size = size;
    ci.usage = usage | VK_BUFFER_USAGE_SHADER_DEVICE_ADDRESS_BIT;
    require(vk.fn->vkCreateBuffer(vk.dev, &ci, nullptr, &handle) == VK_SUCCESS, "cannot create lighting buffer");
    VkMemoryRequirements req;
    vk.fn->vkGetBufferMemoryRequirements(vk.dev, handle, &req);
    const VkMemoryPropertyFlags kind = mapped
      ? VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT : VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT;
    uint32_t type = 0;
    for (; type < vk.memory.memoryTypeCount; type++)
      if ((req.memoryTypeBits & (1u << type)) && (vk.memory.memoryTypes[type].propertyFlags & kind) == kind) break;
    require(type < vk.memory.memoryTypeCount, "no local memory");
    VkMemoryAllocateFlagsInfo access = { VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_FLAGS_INFO };
    access.flags = VK_MEMORY_ALLOCATE_DEVICE_ADDRESS_BIT;
    VkMemoryAllocateInfo heap = { VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO };
    heap.pNext = &access;
    heap.allocationSize = req.size;
    heap.memoryTypeIndex = type;
    require(vk.fn->vkAllocateMemory(vk.dev, &heap, nullptr, &memory) == VK_SUCCESS, "no ray buffer memory");
    require(vk.fn->vkBindBufferMemory(vk.dev, handle, memory, 0) == VK_SUCCESS, "cannot bind ray buffer");
    require(!mapped || vk.fn->vkMapMemory(vk.dev, memory, 0, VK_WHOLE_SIZE, 0, &host) == VK_SUCCESS, "cannot map ray buffer");
    VkBufferDeviceAddressInfo ai = { VK_STRUCTURE_TYPE_BUFFER_DEVICE_ADDRESS_INFO };
    ai.buffer = handle;
    address = vk.fn->vkGetBufferDeviceAddress(vk.dev, &ai);
    require(address != 0, "missing ray buffer address");
  }
  void release(const Api& vk) {
    if (handle) vk.fn->vkDestroyBuffer(vk.dev, handle, nullptr);
    if (memory) vk.fn->vkFreeMemory(vk.dev, memory, nullptr);
  }
};

struct Index {
  Buffer backing;
  VkAccelerationStructureKHR handle = VK_NULL_HANDLE;
  VkAccelerationStructureGeometryKHR geometry = { VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_GEOMETRY_KHR };
  VkAccelerationStructureBuildGeometryInfoKHR info = { VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_BUILD_GEOMETRY_INFO_KHR };
  VkAccelerationStructureBuildRangeInfoKHR range = {};
  VkDeviceSize allocate(const Api& vk, VkAccelerationStructureTypeKHR type, uint32_t count) {
    range.primitiveCount = count;
    info.type = type;
    info.mode = VK_BUILD_ACCELERATION_STRUCTURE_MODE_BUILD_KHR;
    info.flags = VK_BUILD_ACCELERATION_STRUCTURE_PREFER_FAST_BUILD_BIT_KHR;
    info.geometryCount = 1;
    info.pGeometries = &geometry;
    VkAccelerationStructureBuildSizesInfoKHR sizes = { VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_BUILD_SIZES_INFO_KHR };
    vk.sizes(vk.dev, VK_ACCELERATION_STRUCTURE_BUILD_TYPE_DEVICE_KHR, &info, &count, &sizes);
    backing.allocate(vk, sizes.accelerationStructureSize, VK_BUFFER_USAGE_ACCELERATION_STRUCTURE_STORAGE_BIT_KHR);
    VkAccelerationStructureCreateInfoKHR request = { VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_CREATE_INFO_KHR };
    request.buffer = backing.handle;
    request.size = backing.bytes;
    request.type = type;
    require(vk.create(vk.dev, &request, nullptr, &handle) == VK_SUCCESS, "acceleration structure allocation failed");
    info.dstAccelerationStructure = handle;
    return sizes.buildScratchSize;
  }
  void record(const Api& vk, VkCommandBuffer cmd) const {
    const auto* draw = &range;
    vk.build(cmd, 1, &info, &draw);
  }
  void release(const Api& vk) {
    if (handle) vk.destroy(vk.dev, handle, nullptr);
    backing.release(vk);
  }
};

struct Scene {
  const Api& vk;
  const View view;
  const VkBuffer shared;
  uint32_t cellsX, cellsY, raysX, raysY;
  Buffer vertices, instance, scratch;
  Index mesh, scene;
  VkAccelerationStructureInstanceKHR entry = {};
  VkDescriptorSetLayout bindings = VK_NULL_HANDLE;
  VkPipelineLayout layout = VK_NULL_HANDLE;
  VkDescriptorPool pool = VK_NULL_HANDLE;
  VkDescriptorSet set = VK_NULL_HANDLE;
  VkPipeline reconstruct = VK_NULL_HANDLE, trace = VK_NULL_HANDLE;
  static constexpr VkShaderStageFlags stages = VK_SHADER_STAGE_COMPUTE_BIT;
  static_assert(sizeof(entry) == 64);

  Scene(const Api& api, const View& data, VkBuffer resources)
  : vk(api), view(data), shared(resources),
    cellsX(divide(view.w-1,view.spacing)), cellsY(divide(view.h-1,view.spacing)),
    raysX(divide(view.w,view.step)), raysY(divide(view.h,view.step)) {}

  // Called after construction so a partially initialized scene is releasable.
  void init() {
    const uint32_t count = cellsX*cellsY*2;
    require(count && count <= vk.limits.maxPrimitiveCount && vk.limits.maxGeometryCount
            && vk.limits.maxInstanceCount, "lighting mesh exceeds device limits");
    constexpr auto input = VK_BUFFER_USAGE_ACCELERATION_STRUCTURE_BUILD_INPUT_READ_ONLY_BIT_KHR;
    constexpr auto data = VK_BUFFER_USAGE_STORAGE_BUFFER_BIT;
    vertices.allocate(vk, count*3ull*16, data | input);
    instance.allocate(vk, sizeof(entry), input | VK_BUFFER_USAGE_TRANSFER_DST_BIT);
    mesh.geometry.geometryType = VK_GEOMETRY_TYPE_TRIANGLES_KHR;
    mesh.geometry.flags = VK_GEOMETRY_OPAQUE_BIT_KHR;
    auto& triangles = mesh.geometry.geometry.triangles;
    triangles.sType = VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_GEOMETRY_TRIANGLES_DATA_KHR;
    triangles.vertexFormat = VK_FORMAT_R32G32B32_SFLOAT;
    triangles.vertexData.deviceAddress = vertices.address;
    triangles.vertexStride = 16;
    triangles.maxVertex = count*3-1;
    triangles.indexType = VK_INDEX_TYPE_NONE_KHR;
    auto fine = mesh.allocate(vk, VK_ACCELERATION_STRUCTURE_TYPE_BOTTOM_LEVEL_KHR, count);
    VkAccelerationStructureDeviceAddressInfoKHR address = { VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_DEVICE_ADDRESS_INFO_KHR };
    address.accelerationStructure = mesh.handle;
    entry.accelerationStructureReference = vk.address(vk.dev, &address);
    require(entry.accelerationStructureReference != 0, "acceleration structure missing its address");
    entry.mask = 255;
    entry.flags = VK_GEOMETRY_INSTANCE_TRIANGLE_FACING_CULL_DISABLE_BIT_KHR;
    for (uint32_t i = 0; i < 3; ++i) entry.transform.matrix[i][i] = 1.f;
    scene.geometry.geometryType = VK_GEOMETRY_TYPE_INSTANCES_KHR;
    auto& objects = scene.geometry.geometry.instances;
    objects.sType = VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_GEOMETRY_INSTANCES_DATA_KHR;
    objects.data.deviceAddress = instance.address;
    auto root = scene.allocate(vk, VK_ACCELERATION_STRUCTURE_TYPE_TOP_LEVEL_KHR, 1);
    scratch.allocate(vk, std::max(fine, root)+vk.alignment, data);
    const VkDeviceSize mask = vk.alignment-1;
    mesh.info.scratchData.deviceAddress = scene.info.scratchData.deviceAddress = (scratch.address+mask)&~mask;
    prepareDescriptors();
    preparePipelines();
  }

  void prepareDescriptors() {
    constexpr auto storage = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;
    constexpr auto acceleration = VK_DESCRIPTOR_TYPE_ACCELERATION_STRUCTURE_KHR;
    VkDescriptorSetLayoutBinding entries[] = {
      { 0,storage,1,stages,nullptr }, { 1,storage,1,VK_SHADER_STAGE_COMPUTE_BIT,nullptr },
      { 2,acceleration,1,VK_SHADER_STAGE_COMPUTE_BIT,nullptr }, { 3,storage,1,stages,nullptr }
    };
    VkDescriptorSetLayoutCreateInfo desc = { VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO };
    desc.bindingCount = 4;
    desc.pBindings = entries;
    require(vk.fn->vkCreateDescriptorSetLayout(vk.dev,&desc,nullptr,&bindings) == VK_SUCCESS, "descriptor layout");
    VkPushConstantRange range = { stages,0,sizeof(View) };
    VkPipelineLayoutCreateInfo pipeline = { VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO };
    pipeline.setLayoutCount = 1;
    pipeline.pSetLayouts = &bindings;
    pipeline.pushConstantRangeCount = 1;
    pipeline.pPushConstantRanges = &range;
    require(vk.fn->vkCreatePipelineLayout(vk.dev,&pipeline,nullptr,&layout) == VK_SUCCESS, "pipeline layout");
    VkDescriptorPoolSize sizes[] = {{storage,3}, {acceleration,1}};
    VkDescriptorPoolCreateInfo bank = { VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO };
    bank.maxSets = 1;
    bank.poolSizeCount = 2;
    bank.pPoolSizes = sizes;
    require(vk.fn->vkCreateDescriptorPool(vk.dev,&bank,nullptr,&pool) == VK_SUCCESS, "descriptors");
    VkDescriptorSetAllocateInfo allocation = { VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO };
    allocation.descriptorPool = pool;
    allocation.descriptorSetCount = 1;
    allocation.pSetLayouts = &bindings;
    require(vk.fn->vkAllocateDescriptorSets(vk.dev,&allocation,&set) == VK_SUCCESS, "set allocation");
    VkDescriptorBufferInfo buffers[] = {
      {shared,0,view.pixels()}, {vertices.handle,0,vertices.bytes}, {}, {shared,view.offset(),view.probes()}
    };
    VkWriteDescriptorSetAccelerationStructureKHR accel = { VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET_ACCELERATION_STRUCTURE_KHR };
    accel.accelerationStructureCount = 1;
    accel.pAccelerationStructures = &scene.handle;
    VkWriteDescriptorSet writes[4] = {};
    for (uint32_t i = 0; i < 4; ++i) {
      writes[i].sType = VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET;
      writes[i].dstSet = set;
      writes[i].dstBinding = i;
      writes[i].descriptorType = entries[i].descriptorType;
      writes[i].descriptorCount = 1;
      if (i == 2) writes[i].pNext = &accel;
      else writes[i].pBufferInfo = buffers+i;
    }
    vk.fn->vkUpdateDescriptorSets(vk.dev,4,writes,0,nullptr);
  }

  struct Shader {
    const Api& vk;
    VkPipelineShaderStageCreateInfo stage = { VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO };
    template<size_t N>
    Shader(const Api& api, VkShaderStageFlagBits type, const uint32_t (&words)[N]) : vk(api) {
      VkShaderModuleCreateInfo info = { VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO };
      info.codeSize = sizeof(words);
      info.pCode = words;
      stage.pName = "main";
      stage.stage = type;
      require(vk.fn->vkCreateShaderModule(vk.dev,&info,nullptr,&stage.module) == VK_SUCCESS, "lighting shader");
    }
    ~Shader() { vk.fn->vkDestroyShaderModule(vk.dev,stage.module,nullptr); }
  };

  void preparePipelines() {
    auto compute = [&](const auto& words, VkPipeline& pipeline) {
      Shader shader(vk,VK_SHADER_STAGE_COMPUTE_BIT,words);
      VkComputePipelineCreateInfo info = { VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO };
      info.stage = shader.stage;
      info.layout = layout;
      require(vk.fn->vkCreateComputePipelines(vk.dev,VK_NULL_HANDLE,1,&info,nullptr,&pipeline) == VK_SUCCESS,
              "lighting compute pipeline");
    };
    compute(openNvMesh,reconstruct);
    compute(openNvQuery,trace);
  }

  ~Scene() {
    if (trace) vk.fn->vkDestroyPipeline(vk.dev, trace, nullptr);
    if (reconstruct) vk.fn->vkDestroyPipeline(vk.dev, reconstruct, nullptr);
    if (pool) vk.fn->vkDestroyDescriptorPool(vk.dev, pool, nullptr);
    if (layout) vk.fn->vkDestroyPipelineLayout(vk.dev, layout, nullptr);
    if (bindings) vk.fn->vkDestroyDescriptorSetLayout(vk.dev, bindings, nullptr);
    scene.release(vk);
    mesh.release(vk);
    scratch.release(vk);
    instance.release(vk);
    vertices.release(vk);
  }

  void record(VkCommandBuffer cmd, VkQueryPool timer, uint32_t which) {
    const auto& f = vk.fn;
    constexpr auto copy = VK_PIPELINE_STAGE_2_ALL_TRANSFER_BIT;
    constexpr auto compute = VK_PIPELINE_STAGE_2_COMPUTE_SHADER_BIT;
    constexpr auto build = VK_PIPELINE_STAGE_2_ACCELERATION_STRUCTURE_BUILD_BIT_KHR;
    constexpr auto asRead = VK_ACCESS_2_ACCELERATION_STRUCTURE_READ_BIT_KHR;
    constexpr auto asWrite = VK_ACCESS_2_ACCELERATION_STRUCTURE_WRITE_BIT_KHR;
    auto barrier = [&](VkPipelineStageFlags2 from, VkAccessFlags2 src, VkPipelineStageFlags2 to, VkAccessFlags2 dest) {
      VkMemoryBarrier2 m = { VK_STRUCTURE_TYPE_MEMORY_BARRIER_2 };
      m.srcStageMask = from;
      m.srcAccessMask = src;
      m.dstStageMask = to;
      m.dstAccessMask = dest;
      VkDependencyInfo dep = { VK_STRUCTURE_TYPE_DEPENDENCY_INFO };
      dep.memoryBarrierCount = 1;
      dep.pMemoryBarriers = &m;
      f->vkCmdPipelineBarrier2(cmd, &dep);
    };
    auto stamp = [&](uint32_t slot) {
      if (timer) f->vkCmdWriteTimestamp2(cmd, VK_PIPELINE_STAGE_2_BOTTOM_OF_PIPE_BIT, timer, 3*which+slot);
    };
    if (timer) f->vkCmdResetQueryPool(cmd, timer, 3*which, 3);
    stamp(0);
    f->vkCmdUpdateBuffer(cmd, instance.handle, 0, sizeof(entry), &entry);
    barrier(copy,VK_ACCESS_2_TRANSFER_WRITE_BIT,compute | build,VK_ACCESS_2_SHADER_READ_BIT | asRead);
    f->vkCmdPushConstants(cmd,layout,stages,0,sizeof(view),&view);
    f->vkCmdBindDescriptorSets(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,layout,0,1,&set,0,nullptr);
    f->vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,reconstruct);
    f->vkCmdDispatch(cmd,divide(cellsX,8),divide(cellsY,8),1);
    barrier(compute,VK_ACCESS_2_SHADER_WRITE_BIT,build,VK_ACCESS_2_SHADER_READ_BIT | asRead);
    mesh.record(vk,cmd);
    // The top level reads the BLAS and reuses its scratch space.
    barrier(build,asRead | asWrite,build,asRead | asWrite);
    scene.record(vk,cmd);
    barrier(build,asWrite,compute,asRead);
    stamp(1);
    f->vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,trace);
    f->vkCmdDispatch(cmd,divide(raysX,8),divide(raysY,8),1);
    stamp(2);
  }
};
} // namespace opennv_light
