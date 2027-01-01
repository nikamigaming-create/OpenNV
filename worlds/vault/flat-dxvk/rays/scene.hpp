#pragma once

#include <atomic>
#include <cmath>
#include <optional>
#include "opennv_request.hpp"
#include "opennv_compose_spv.hpp"
#include "opennv_shade_spv.hpp"
#include "opennv_dust_spv.hpp"
#include "opennv_speck_spv.hpp"
#include "opennv_mirror.hpp"
#include "opennv_triangle_spv.hpp"

namespace dxvk::flat_light {
struct Api {
  Rc<vk::DeviceFn> fn;
  VkDevice dev;
  uint32_t family;
  float timestamp;
  explicit Api(const Rc<DxvkDevice>& device)
  : fn(device->vkd()), dev(fn->device()), family(device->queues().graphics.queueFamily),
    timestamp(0) {}
};

// Timestamp the copy, the interval between submissions (including the
// external GPU work and both handoffs), and the blend separately.
struct Stamp : RcObject {
  Rc<vk::DeviceFn> fn;
  VkQueryPool pool = VK_NULL_HANDLE;
  float period;
  uint32_t index;
  std::string notes;
  Stamp(const Api& vk, uint32_t i, std::string text) : fn(vk.fn), period(vk.timestamp), index(i), notes(std::move(text)) {
    VkQueryPoolCreateInfo ci = { VK_STRUCTURE_TYPE_QUERY_POOL_CREATE_INFO };
    ci.queryType = VK_QUERY_TYPE_TIMESTAMP;
    ci.queryCount = 4;
    if (fn->vkCreateQueryPool(vk.dev, &ci, nullptr, &pool) != VK_SUCCESS)
      Logger::warn("d3d9.rays unavailable GPU timer");
  }
  ~Stamp() {
    if (!pool) return;
    uint64_t t[4] = {};
    if (fn->vkGetQueryPoolResults(fn->device(), pool, 0, 4, sizeof(t), t, sizeof(t[0]), VK_QUERY_RESULT_64_BIT) == VK_SUCCESS
        && t[0] <= t[1] && t[1] <= t[2] && t[2] <= t[3]) {
      auto delta = [&](int a, int b) { return (t[b]-t[a])*double(period)*1.e-6; };
      Logger::info(str::format("d3d9.rays gpu_ms ", index, " ", delta(0,1), " ", delta(1,2),
                               " ", delta(2,3), " ", delta(0,3), notes));
    } else Logger::warn("d3d9.rays GPU timestamp missing");
    fn->vkDestroyQueryPool(fn->device(), pool, nullptr);
  }
};

// The game's own fog: gone at far-span, full at far, in between by a power.
struct Fog {
  float end = 0, span = 0, power = 0;
  float colour[3] = {};
  bool operator==(const Fog& o) const { return !std::memcmp(this,&o,sizeof(o)); }

  // The game's world shaders take far, span and power in their fifteenth
  // constant and the colour in the next. Other shaders keep other things there.
  static std::optional<Fog> from(const float* c) {
    Fog fog{c[0],c[1],c[2],{c[4],c[5],c[6]}};
    if (!(fog.end > 1 && fog.end < 1e7f && fog.span > 1 && fog.span < 1e7f && fog.power > .05f && fog.power < 20)) return std::nullopt;
    for (float v : fog.colour) if (!(v >= 0 && v <= 4)) return std::nullopt;
    return fog;
  }
};

struct Scene : RcObject {
  Api vk;
  const View data;
  const uint32_t width, height;
  const VkFormat format;
  uint64_t turn = 0;
  Peer peer;
  PendingPictures<Card,Picture> pending;
  Rc<DxvkFence> sync;
  VkBuffer draws = VK_NULL_HANDLE;
  VkDeviceMemory drawMemory = VK_NULL_HANDLE;
  void* drawData = nullptr;
  VkBuffer shared = VK_NULL_HANDLE, mail = VK_NULL_HANDLE;
  VkDeviceMemory allocation = VK_NULL_HANDLE, mailbox = VK_NULL_HANDLE;
  VkDescriptorSetLayout bindings = VK_NULL_HANDLE;
  VkPipelineLayout layout = VK_NULL_HANDLE;
  VkDescriptorPool pool = VK_NULL_HANDLE;
  VkDescriptorSet set = VK_NULL_HANDLE;
  VkImage before = VK_NULL_HANDLE;          // the picture as the game left it, for the flashlight and for what glows
  VkDeviceMemory store = VK_NULL_HANDLE;
  VkImageView beforeView = VK_NULL_HANDLE;
  VkPipeline compose = VK_NULL_HANDLE, dust = VK_NULL_HANDLE;
  static constexpr VkShaderStageFlags stages = VK_SHADER_STAGE_FRAGMENT_BIT | VK_SHADER_STAGE_VERTEX_BIT;

  Scene(const Rc<DxvkDevice>& device, const View& view, VkFormat colour)
  : vk(device), data(view), width(view.w), height(view.h), format(colour) {}

  void init(const Rc<DxvkDevice>& device, bool timing) {
    require(data.valid(),"invalid lighting parameters");
    peer.allocate();
    Packet& packet = *peer.packet;
    packet.view = data;
    packet.timing = timing;
    auto adapter = device->adapter();
    VkPhysicalDeviceIDProperties id = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_ID_PROPERTIES};
    VkPhysicalDeviceProperties2 properties = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2};
    properties.pNext = &id;
    device->vki()->vkGetPhysicalDeviceProperties2(adapter->handle(),&properties);
    vk.timestamp = properties.properties.limits.timestampPeriod;
    memcpy(packet.device,id.deviceUUID,VK_UUID_SIZE);
    memcpy(packet.driver,id.driverUUID,VK_UUID_SIZE);
    require(properties.properties.limits.minStorageBufferOffsetAlignment &&
            data.offset()%properties.properties.limits.minStorageBufferOffsetAlignment == 0 &&
            data.bytes() <= properties.properties.limits.maxStorageBufferRange, "unsupported buffer layout");
    VkExternalMemoryBufferCreateInfo external = {VK_STRUCTURE_TYPE_EXTERNAL_MEMORY_BUFFER_CREATE_INFO};
    external.handleTypes = gpuHandle;
    opennv_light::Handle gpu, post;
    share(adapter,sharedBuffer(data,external),shared,allocation,packet.type,packet.allocation,gpu);
    share(adapter,mailBuffer(external),mail,mailbox,packet.mailType,packet.mailAllocation,post);
    DxvkFenceCreateInfo semaphore{};
    semaphore.openNvPeer = true;
    semaphore.sharedType = fenceHandle;
    sync = device->createFence(semaphore);
    opennv_light::Handle timeline(sync->sharedHandle());
    require(timeline.valid(),"shared timeline export");
    prepareDraws(adapter);
    if (data.world()) keepPicture(adapter);
    prepareDescriptors();
    preparePipelines();
    peer.launch(gpu.value,post.value,timeline.value);
    const auto semaphoreHandle = sync->openNvTimeline();
    peer.monitor([this,semaphoreHandle](uint64_t& value) {
      return vk.fn->vkGetSemaphoreCounterValue(vk.dev,semaphoreHandle,&value) == VK_SUCCESS;
    },[this,semaphoreHandle](uint64_t value) {
      // The game's signal covers all earlier draws. Later ones are still
      // behind this wait. No shader may read a missing or partial picture.
      std::memset(drawData,0,2*sizeof(VkDrawIndirectCommand));
      VkSemaphoreSignalInfo signal = {VK_STRUCTURE_TYPE_SEMAPHORE_SIGNAL_INFO};
      signal.semaphore = semaphoreHandle;
      signal.value = value;
      return vk.fn->vkSignalSemaphore(vk.dev,&signal) == VK_SUCCESS;
    });
  }

  template<typename Adapter>
  void prepareDraws(const Adapter& adapter) {
    const VkDrawIndirectCommand commands[] = {{3,1,0,0},{6*maxSpecks,1,0,0}};
    VkBufferCreateInfo info = {VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
    info.size = sizeof(commands);
    info.usage = VK_BUFFER_USAGE_INDIRECT_BUFFER_BIT;
    require(vk.fn->vkCreateBuffer(vk.dev,&info,nullptr,&draws) == VK_SUCCESS,"lighting draw buffer");
    VkMemoryRequirements req;
    vk.fn->vkGetBufferMemoryRequirements(vk.dev,draws,&req);
    const auto& memory = adapter->memoryProperties();
    constexpr auto flags = VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
    VkMemoryAllocateInfo alloc = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
    alloc.allocationSize = req.size;
    while (alloc.memoryTypeIndex < memory.memoryTypeCount &&
           (!(req.memoryTypeBits & (1u<<alloc.memoryTypeIndex)) ||
           (memory.memoryTypes[alloc.memoryTypeIndex].propertyFlags & flags) != flags)) ++alloc.memoryTypeIndex;
    require(alloc.memoryTypeIndex < memory.memoryTypeCount &&
            vk.fn->vkAllocateMemory(vk.dev,&alloc,nullptr,&drawMemory) == VK_SUCCESS &&
            vk.fn->vkBindBufferMemory(vk.dev,draws,drawMemory,0) == VK_SUCCESS &&
            vk.fn->vkMapMemory(vk.dev,drawMemory,0,VK_WHOLE_SIZE,0,&drawData) == VK_SUCCESS,"lighting draw memory");
    std::memcpy(drawData,commands,sizeof(commands));
  }

  // Memory on the card that the 64-bit worker can open as well.
  template<typename Adapter>
  void share(const Adapter& adapter, const VkBufferCreateInfo& desc, VkBuffer& buffer, VkDeviceMemory& store,
             uint32_t& kind, uint64_t& bytes, opennv_light::Handle& handle) {
    require(vk.fn->vkCreateBuffer(vk.dev,&desc,nullptr,&buffer) == VK_SUCCESS,"create shared buffer");
    VkMemoryRequirements req;
    vk.fn->vkGetBufferMemoryRequirements(vk.dev,buffer,&req);
    const auto& memory = adapter->memoryProperties();
    uint32_t type = 0;
    for (; type < memory.memoryTypeCount; ++type)
      if ((req.memoryTypeBits & (1u<<type)) &&
          (memory.memoryTypes[type].propertyFlags & VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT)) break;
    require(type < memory.memoryTypeCount && req.size <= (128ull<<20), "no exportable device-local memory");
    kind = type;
    bytes = req.size;
    VkMemoryDedicatedAllocateInfo dedicated = {VK_STRUCTURE_TYPE_MEMORY_DEDICATED_ALLOCATE_INFO};
    dedicated.buffer = buffer;
    VkExportMemoryAllocateInfo exported = {VK_STRUCTURE_TYPE_EXPORT_MEMORY_ALLOCATE_INFO};
    exported.pNext = &dedicated;
    exported.handleTypes = gpuHandle;
    VkMemoryAllocateInfo alloc = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
    alloc.pNext = &exported;
    alloc.allocationSize = req.size;
    alloc.memoryTypeIndex = type;
    require(vk.fn->vkAllocateMemory(vk.dev,&alloc,nullptr,&store) == VK_SUCCESS,"external GPU allocation");
    require(vk.fn->vkBindBufferMemory(vk.dev,buffer,store,0) == VK_SUCCESS,"external GPU memory binding");
    VkMemoryGetWin32HandleInfoKHR exportInfo = {VK_STRUCTURE_TYPE_MEMORY_GET_WIN32_HANDLE_INFO_KHR};
    exportInfo.handleType = gpuHandle;
    exportInfo.memory = store;
    require(vk.fn->vkGetMemoryWin32HandleKHR &&
            vk.fn->vkGetMemoryWin32HandleKHR(vk.dev,&exportInfo,&handle.value) == VK_SUCCESS &&
            handle.valid(), "GPU allocation export");
  }

  template<typename Adapter>
  void keepPicture(const Adapter& adapter) {
    VkImageCreateInfo desc = {VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO};
    desc.imageType = VK_IMAGE_TYPE_2D;
    desc.format = format;
    desc.extent = {width,height,1};
    desc.mipLevels = desc.arrayLayers = 1;
    desc.samples = VK_SAMPLE_COUNT_1_BIT;
    desc.usage = VK_IMAGE_USAGE_TRANSFER_DST_BIT | VK_IMAGE_USAGE_SAMPLED_BIT;
    require(vk.fn->vkCreateImage(vk.dev,&desc,nullptr,&before) == VK_SUCCESS,"picture copy");
    VkMemoryRequirements req;
    vk.fn->vkGetImageMemoryRequirements(vk.dev,before,&req);
    const auto& memory = adapter->memoryProperties();
    VkMemoryAllocateInfo alloc = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
    alloc.allocationSize = req.size;
    while (alloc.memoryTypeIndex < memory.memoryTypeCount && !((req.memoryTypeBits & (1u<<alloc.memoryTypeIndex)) &&
           (memory.memoryTypes[alloc.memoryTypeIndex].propertyFlags & VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT))) ++alloc.memoryTypeIndex;
    require(alloc.memoryTypeIndex < memory.memoryTypeCount
            && vk.fn->vkAllocateMemory(vk.dev,&alloc,nullptr,&store) == VK_SUCCESS
            && vk.fn->vkBindImageMemory(vk.dev,before,store,0) == VK_SUCCESS,"picture copy memory");
    VkImageViewCreateInfo view = {VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO};
    view.image = before;
    view.viewType = VK_IMAGE_VIEW_TYPE_2D;
    view.format = format;
    view.subresourceRange = {VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,1};
    require(vk.fn->vkCreateImageView(vk.dev,&view,nullptr,&beforeView) == VK_SUCCESS,"picture copy view");
  }

  void prepareDescriptors() {
    constexpr auto storage = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;
    VkDescriptorSetLayoutBinding entries[] = {
      { 0,storage,1,stages,nullptr }, { 3,storage,1,stages,nullptr }, { 4,storage,1,stages,nullptr },
      { 5,VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE,1,stages,nullptr }
    };
    VkDescriptorSetLayoutCreateInfo desc = { VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO };
    desc.bindingCount = 4;
    desc.pBindings = entries;
    require(vk.fn->vkCreateDescriptorSetLayout(vk.dev,&desc,nullptr,&bindings) == VK_SUCCESS, "descriptor layout");
    VkPushConstantRange range = { stages,0,sizeof(Lens) };
    VkPipelineLayoutCreateInfo pipeline = { VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO };
    pipeline.setLayoutCount = 1;
    pipeline.pSetLayouts = &bindings;
    pipeline.pushConstantRangeCount = 1;
    pipeline.pPushConstantRanges = &range;
    require(vk.fn->vkCreatePipelineLayout(vk.dev,&pipeline,nullptr,&layout) == VK_SUCCESS, "pipeline layout");
    VkDescriptorPoolSize sizes[] = {{storage,3},{VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE,1}};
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
      {shared,0,data.pixels()}, {shared,data.offset(),data.probes()}, {shared,data.dust(),maxSpecks*16ull}
    };
    VkWriteDescriptorSet writes[3] = {};
    const uint32_t count = data.mode >= Light ? 3 : 2;
    for (uint32_t i = 0; i < count; ++i) {
      writes[i].sType = VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET;
      writes[i].dstSet = set;
      writes[i].dstBinding = entries[i].binding;
      writes[i].descriptorType = entries[i].descriptorType;
      writes[i].descriptorCount = 1;
      writes[i].pBufferInfo = buffers+i;
    }
    vk.fn->vkUpdateDescriptorSets(vk.dev,count,writes,0,nullptr);
    if (!beforeView) return;
    VkDescriptorImageInfo kept = {VK_NULL_HANDLE,beforeView,VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL};
    VkWriteDescriptorSet picture = {VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};
    picture.dstSet = set;
    picture.dstBinding = 5;
    picture.descriptorType = VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE;
    picture.descriptorCount = 1;
    picture.pImageInfo = &kept;
    vk.fn->vkUpdateDescriptorSets(vk.dev,1,&picture,0,nullptr);
  }

  struct Lens {
    View view;
    float nearest, farthest, torch;
    Fog fog;
    float left, width, top, height;
  };
  static_assert(sizeof(Lens) == 84);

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
    Shader vs(vk,VK_SHADER_STAGE_VERTEX_BIT,openNvTriangle);
    std::optional<Shader> paint;
    if (data.world()) paint.emplace(vk,VK_SHADER_STAGE_FRAGMENT_BIT,openNvShade);
    else paint.emplace(vk,VK_SHADER_STAGE_FRAGMENT_BIT,openNvCompose);
    VkPipelineShaderStageCreateInfo shaders[] = {vs.stage,paint->stage};
    VkPipelineRenderingCreateInfo formats = { VK_STRUCTURE_TYPE_PIPELINE_RENDERING_CREATE_INFO };
    formats.colorAttachmentCount = 1;
    formats.pColorAttachmentFormats = &format;
    VkPipelineVertexInputStateCreateInfo input = { VK_STRUCTURE_TYPE_PIPELINE_VERTEX_INPUT_STATE_CREATE_INFO };
    VkPipelineInputAssemblyStateCreateInfo tri = { VK_STRUCTURE_TYPE_PIPELINE_INPUT_ASSEMBLY_STATE_CREATE_INFO };
    tri.topology = VK_PRIMITIVE_TOPOLOGY_TRIANGLE_LIST;
    VkViewport viewport = {0.f, 0.f, float(width), float(height), 0.f, 1.f};
    VkRect2D scissor = {{0,0},{width,height}};
    VkPipelineViewportStateCreateInfo view = { VK_STRUCTURE_TYPE_PIPELINE_VIEWPORT_STATE_CREATE_INFO };
    view.viewportCount = view.scissorCount = 1;
    view.pViewports = &viewport;
    view.pScissors = &scissor;
    VkPipelineRasterizationStateCreateInfo raster = { VK_STRUCTURE_TYPE_PIPELINE_RASTERIZATION_STATE_CREATE_INFO };
    raster.lineWidth = 1.f;
    raster.polygonMode = VK_POLYGON_MODE_FILL;
    VkPipelineMultisampleStateCreateInfo samples = { VK_STRUCTURE_TYPE_PIPELINE_MULTISAMPLE_STATE_CREATE_INFO };
    samples.rasterizationSamples = VK_SAMPLE_COUNT_1_BIT;
    VkPipelineColorBlendAttachmentState blend = {};
    blend.blendEnable = VK_TRUE;
    blend.colorWriteMask = VK_COLOR_COMPONENT_R_BIT | VK_COLOR_COMPONENT_G_BIT | VK_COLOR_COMPONENT_B_BIT;
    blend.srcColorBlendFactor = VK_BLEND_FACTOR_ONE;
    blend.dstColorBlendFactor = VK_BLEND_FACTOR_ONE_MINUS_SRC_ALPHA;
    if (data.world()) blend.dstColorBlendFactor = VK_BLEND_FACTOR_SRC1_COLOR;
    blend.dstAlphaBlendFactor = VK_BLEND_FACTOR_ONE;
    VkPipelineColorBlendStateCreateInfo colour = { VK_STRUCTURE_TYPE_PIPELINE_COLOR_BLEND_STATE_CREATE_INFO };
    colour.attachmentCount = 1;
    colour.pAttachments = &blend;
    VkGraphicsPipelineCreateInfo info = { VK_STRUCTURE_TYPE_GRAPHICS_PIPELINE_CREATE_INFO };
    info.pNext = &formats;
    info.stageCount = 2;
    info.pStages = shaders;
    info.pVertexInputState = &input;
    info.pInputAssemblyState = &tri;
    info.pViewportState = &view;
    info.pRasterizationState = &raster;
    info.pMultisampleState = &samples;
    info.pColorBlendState = &colour;
    info.layout = layout;
    require(vk.fn->vkCreateGraphicsPipelines(vk.dev,VK_NULL_HANDLE,1,&info,nullptr,&compose) == VK_SUCCESS,
            "lighting blend pipeline");
    if (data.mode < Light) return;
    // Bits of dust are small bright spots on top of the finished picture.
    Shader corners(vk,VK_SHADER_STAGE_VERTEX_BIT,openNvSpeck), spot(vk,VK_SHADER_STAGE_FRAGMENT_BIT,openNvDust);
    VkPipelineShaderStageCreateInfo specks[] = {corners.stage,spot.stage};
    info.pStages = specks;
    blend.dstColorBlendFactor = VK_BLEND_FACTOR_ONE;
    require(vk.fn->vkCreateGraphicsPipelines(vk.dev,VK_NULL_HANDLE,1,&info,nullptr,&dust) == VK_SUCCESS,
            "dust pipeline");
  }

  ~Scene() {
    peer.join();
    if (drawData) vk.fn->vkUnmapMemory(vk.dev,drawMemory);
    if (draws) vk.fn->vkDestroyBuffer(vk.dev,draws,nullptr);
    if (drawMemory) vk.fn->vkFreeMemory(vk.dev,drawMemory,nullptr);
    for (auto p : {compose,dust}) if (p) vk.fn->vkDestroyPipeline(vk.dev,p,nullptr);
    if (pool) vk.fn->vkDestroyDescriptorPool(vk.dev, pool, nullptr);
    if (layout) vk.fn->vkDestroyPipelineLayout(vk.dev, layout, nullptr);
    if (bindings) vk.fn->vkDestroyDescriptorSetLayout(vk.dev, bindings, nullptr);
    if (beforeView) vk.fn->vkDestroyImageView(vk.dev,beforeView,nullptr);
    if (before) vk.fn->vkDestroyImage(vk.dev,before,nullptr);
    if (store) vk.fn->vkFreeMemory(vk.dev,store,nullptr);
    for (auto buffer : {shared,mail}) if (buffer) vk.fn->vkDestroyBuffer(vk.dev,buffer,nullptr);
    for (auto memory : {allocation,mailbox}) if (memory) vk.fn->vkFreeMemory(vk.dev,memory,nullptr);
  }

  // Put the new meshes in this frame's mail and describe the scene.
  void deliver(VkCommandBuffer cmd, const Rc<DxvkCommandList>& list, const WorldFrame& frame) {
    auto& world = peer.packet->world;
    frame.write(world);
    for (auto slot : frame.forgotten) pending.waiting.erase(slot);
    pending.retry(frame.cards,[&](Card card, const Picture& image) {
      card.offset = (world.mail+15)&~15u;
      if (world.cards == maxCards || card.offset+card.bytes > mailBytes) return false;
      if (!deliver(cmd,list,image,card)) return false;
      world.card[world.cards++] = card;
      world.mail = card.offset+card.bytes;
      return true;
    });
    for (size_t i=0; i<frame.cards.size(); ++i) {
      const auto& card = frame.cards[i];
      const auto& image = frame.pictures[i];
      if (!deliver(cmd,list,image,card)) {
        pending.failed(card,image);
        world.card[i].bytes = 0;
      }
    }
    // A mesh may have been copied to the card only now, and may be written again later.
    auto edge = [&](VkPipelineStageFlags2 before, VkAccessFlags2 wrote, VkPipelineStageFlags2 after, VkAccessFlags2 reads) {
      VkMemoryBarrier2 b = {VK_STRUCTURE_TYPE_MEMORY_BARRIER_2,nullptr,before,wrote,after,reads};
      VkDependencyInfo dep = {VK_STRUCTURE_TYPE_DEPENDENCY_INFO};
      dep.memoryBarrierCount = 1;
      dep.pMemoryBarriers = &b;
      vk.fn->vkCmdPipelineBarrier2(cmd,&dep);
    };
    constexpr auto all = VK_PIPELINE_STAGE_2_ALL_COMMANDS_BIT, copies = VK_PIPELINE_STAGE_2_ALL_TRANSFER_BIT;
    if (!frame.uploads.empty()) edge(all,VK_ACCESS_2_MEMORY_WRITE_BIT,copies,VK_ACCESS_2_TRANSFER_READ_BIT);
    for (size_t i=0; i<frame.uploads.size(); ++i) {
      for (const auto* copy : {&frame.vertices[i],&frame.indices[i]}) {
        const auto source = copy->source.getSliceInfo();
        const VkBufferCopy region = {source.offset,copy->target,source.size};
        vk.fn->vkCmdCopyBuffer(cmd,source.buffer,mail,1,&region);
        list->track(copy->source.buffer(),DxvkAccess::Read);
      }
    }
    if (!frame.uploads.empty()) edge(copies,0,all,0);
  }

  // The blocks of a compressed picture go over as they are.
  bool deliver(VkCommandBuffer cmd, const Rc<DxvkCommandList>& list, const Picture& picture, const Card& card) {
    const auto& image = picture.image;
    const auto whole = image->getAvailableSubresources();
    const auto layout = image->queryLayout(whole);
    if (layout == VK_IMAGE_LAYOUT_UNDEFINED) return false;
    VkImageMemoryBarrier2 b = {VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER_2};
    b.image = image->handle();
    b.subresourceRange = whole;
    b.srcQueueFamilyIndex = b.dstQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED;
    b.oldLayout = layout;
    b.newLayout = VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL;
    b.srcStageMask = VK_PIPELINE_STAGE_2_ALL_COMMANDS_BIT;
    b.srcAccessMask = VK_ACCESS_2_MEMORY_WRITE_BIT;
    b.dstStageMask = VK_PIPELINE_STAGE_2_ALL_TRANSFER_BIT;
    b.dstAccessMask = VK_ACCESS_2_TRANSFER_READ_BIT;
    VkDependencyInfo dep = {VK_STRUCTURE_TYPE_DEPENDENCY_INFO};
    dep.imageMemoryBarrierCount = 1;
    dep.pImageMemoryBarriers = &b;
    vk.fn->vkCmdPipelineBarrier2(cmd,&dep);
    VkBufferImageCopy region = {};
    region.bufferOffset = card.offset;
    region.imageSubresource = {VK_IMAGE_ASPECT_COLOR_BIT,picture.level,0,1};
    region.imageExtent = {card.wide,card.tall,1};
    vk.fn->vkCmdCopyImageToBuffer(cmd,image->handle(),VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,mail,1,&region);
    std::swap(b.oldLayout,b.newLayout);
    std::swap(b.srcStageMask,b.dstStageMask);
    b.srcAccessMask = VK_ACCESS_2_TRANSFER_READ_BIT;
    b.dstAccessMask = VK_ACCESS_2_MEMORY_READ_BIT;
    vk.fn->vkCmdPipelineBarrier2(cmd,&dep);
    list->track(image,DxvkAccess::Read);
    return true;
  }

  void record(DxvkContext* ctx, const Rc<DxvkDevice>& device, const Rc<DxvkImageView>& target,
              const Rc<DxvkImage>& surface, const Rc<Stamp>& timing, const WorldFrame* world, const Fog& fog) {
    peer.check();
    VkQueryPool timer = timing ? timing->pool : VK_NULL_HANDLE;
    auto list = ctx->beginExternalRendering();
    auto cmd = list->openNvGraphicsCommands();
    const auto& f = vk.fn;
    auto colours = target->subresources();
    auto depths = surface->getAvailableSubresources();
    auto dst = target->image();
    VkImageLayout colourLayout = dst->queryLayout(colours);
    VkImageLayout depthLayout = surface->queryLayout(depths);
    VkImageView attachment = target->handle();
    require(attachment && depthLayout != VK_IMAGE_LAYOUT_UNDEFINED && colourLayout != VK_IMAGE_LAYOUT_UNDEFINED,
            "uninitialized game attachments");
    constexpr auto copy = VK_PIPELINE_STAGE_2_ALL_TRANSFER_BIT;
    constexpr auto colour = VK_PIPELINE_STAGE_2_COLOR_ATTACHMENT_OUTPUT_BIT;
    auto image = [](VkImage handle, VkImageSubresourceRange range, VkImageLayout before, VkImageLayout after,
                    VkPipelineStageFlags2 steps, VkAccessFlags2 access) {
      VkImageMemoryBarrier2 b = { VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER_2 };
      b.image = handle;
      b.subresourceRange = range;
      b.oldLayout = before;
      b.newLayout = after;
      b.srcStageMask = VK_PIPELINE_STAGE_2_ALL_COMMANDS_BIT;
      b.srcAccessMask = VK_ACCESS_2_MEMORY_READ_BIT | VK_ACCESS_2_MEMORY_WRITE_BIT;
      b.dstStageMask = steps;
      b.dstAccessMask = access;
      b.srcQueueFamilyIndex = b.dstQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED;
      return b;
    };
    auto handoff = [&](VkImageMemoryBarrier2& b, bool back, bool share) {
      if (back) {
        std::swap(b.oldLayout,b.newLayout);
        std::swap(b.srcStageMask,b.dstStageMask);
        std::swap(b.srcAccessMask,b.dstAccessMask);
      }
      VkDependencyInfo dep = {VK_STRUCTURE_TYPE_DEPENDENCY_INFO};
      dep.imageMemoryBarrierCount = 1;
      dep.pImageMemoryBarriers = &b;
      VkBufferMemoryBarrier2 edges[] = {transfer(shared,vk.family,back),transfer(mail,vk.family,back)};
      VkMemoryBarrier2 indirect = {VK_STRUCTURE_TYPE_MEMORY_BARRIER_2,nullptr,
        VK_PIPELINE_STAGE_2_HOST_BIT,VK_ACCESS_2_HOST_WRITE_BIT,
        VK_PIPELINE_STAGE_2_DRAW_INDIRECT_BIT,VK_ACCESS_2_INDIRECT_COMMAND_READ_BIT};
      auto& edge = edges[0];
      if (share) {
        if (!back) {
          dep.memoryBarrierCount = 1;
          dep.pMemoryBarriers = &indirect;
        }
        dep.bufferMemoryBarrierCount = 2;
        dep.pBufferMemoryBarriers = edges;
      } else if (!back && turn != 0) {
        // The prior composition sampled this buffer on this queue. Finish
        // those reads before the next transfer overwrites the depth.
        edge.srcQueueFamilyIndex = edge.dstQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED;
        edge.srcStageMask = VK_PIPELINE_STAGE_2_FRAGMENT_SHADER_BIT;
        edge.srcAccessMask = VK_ACCESS_2_SHADER_STORAGE_READ_BIT;
        edge.dstStageMask = VK_PIPELINE_STAGE_2_ALL_TRANSFER_BIT;
        edge.dstAccessMask = VK_ACCESS_2_TRANSFER_WRITE_BIT;
        dep.bufferMemoryBarrierCount = 1;
        dep.pBufferMemoryBarriers = &edge;
      }
      f->vkCmdPipelineBarrier2(cmd,&dep);
    };
    auto read = image(surface->handle(),depths,depthLayout,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,
                      copy,VK_ACCESS_2_TRANSFER_READ_BIT);
    auto write = image(dst->handle(),colours,colourLayout,VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL,
                       colour,VK_ACCESS_2_COLOR_ATTACHMENT_READ_BIT|VK_ACCESS_2_COLOR_ATTACHMENT_WRITE_BIT);
    list->track(surface,DxvkAccess::Read);
    list->track(Rc<Scene>(this));
    if (timing) list->track(timing);
    auto stamp = [&](uint32_t slot) {
      if (timer) f->vkCmdWriteTimestamp2(cmd, VK_PIPELINE_STAGE_2_BOTTOM_OF_PIPE_BIT, timer, slot);
    };
    if (timer) f->vkCmdResetQueryPool(cmd, timer, 0, 4);
    stamp(0);
    handoff(read,false,false);
    VkBufferImageCopy region = {};
    region.imageSubresource = { VK_IMAGE_ASPECT_DEPTH_BIT, 0, 0, 1 };
    region.imageExtent = {width,height,1};
    f->vkCmdCopyImageToBuffer(cmd, surface->handle(), VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL, shared, 1, &region);
    if (world) deliver(cmd,list,*world);
    handoff(read,true,true);
    stamp(1);
    list->signalFence(sync,postedValue(++turn));
    ctx->flushCommandList(nullptr,0);
    peer.post(LONG(turn));
    list = ctx->beginExternalRendering();
    peer.armed = uint32_t(turn);
    list->openNvWait(sync,resumeValue(turn));
    list->track(Rc<Scene>(this));
    list->track(dst,DxvkAccess::Write);
    if (timing) list->track(timing);
    cmd = list->openNvGraphicsCommands();
    stamp(2);
    handoff(write,false,true);
    const bool torch = world && world->eye.flashlight > 0;
    if (torch || data.mode >= Light) {
      auto step = [&](VkImageMemoryBarrier2 b) {
        VkDependencyInfo dep = {VK_STRUCTURE_TYPE_DEPENDENCY_INFO};
        dep.imageMemoryBarrierCount = 1;
        dep.pImageMemoryBarriers = &b;
        f->vkCmdPipelineBarrier2(cmd,&dep);
      };
      const VkImageSubresourceRange all = {VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,1};
      constexpr auto painted = VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL, from = VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL, to = VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL;
      step(image(dst->handle(),colours,painted,from,copy,VK_ACCESS_2_TRANSFER_READ_BIT));
      step(image(before,all,VK_IMAGE_LAYOUT_UNDEFINED,to,copy,VK_ACCESS_2_TRANSFER_WRITE_BIT));
      VkImageCopy whole = {};
      whole.srcSubresource = {VK_IMAGE_ASPECT_COLOR_BIT,0,colours.baseArrayLayer,1};
      whole.dstSubresource = {VK_IMAGE_ASPECT_COLOR_BIT,0,0,1};
      whole.extent = {width,height,1};
      f->vkCmdCopyImage(cmd,dst->handle(),from,before,to,1,&whole);
      step(image(before,all,to,VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL,VK_PIPELINE_STAGE_2_FRAGMENT_SHADER_BIT,VK_ACCESS_2_SHADER_SAMPLED_READ_BIT));
      step(image(dst->handle(),colours,from,painted,colour,VK_ACCESS_2_COLOR_ATTACHMENT_READ_BIT|VK_ACCESS_2_COLOR_ATTACHMENT_WRITE_BIT));
    }
    const Eye eye = world ? world->eye : Eye{};
    const Lens lens{data,world ? eye.nearest : 1.f,world ? eye.farthest : 1.f,torch ? 1.f : 0.f,fog,eye.left,eye.width,eye.top,eye.height};
    f->vkCmdPushConstants(cmd,layout,stages,0,sizeof(lens),&lens);
    VkRenderingAttachmentInfo output = { VK_STRUCTURE_TYPE_RENDERING_ATTACHMENT_INFO };
    output.imageView = attachment;
    output.imageLayout = VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL;
    output.loadOp = VK_ATTACHMENT_LOAD_OP_LOAD;
    output.storeOp = VK_ATTACHMENT_STORE_OP_STORE;
    VkRenderingInfo rendering = { VK_STRUCTURE_TYPE_RENDERING_INFO };
    rendering.renderArea = {{0,0},{width,height}};
    rendering.layerCount = 1;
    rendering.colorAttachmentCount = 1;
    rendering.pColorAttachments = &output;
    f->vkCmdBeginRendering(cmd,&rendering);
    f->vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_GRAPHICS,compose);
    f->vkCmdBindDescriptorSets(cmd,VK_PIPELINE_BIND_POINT_GRAPHICS,layout,0,1,&set,0,nullptr);
    f->vkCmdDrawIndirect(cmd,draws,0,1,sizeof(VkDrawIndirectCommand));
    if (dust) {
      f->vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_GRAPHICS,dust);
      f->vkCmdDrawIndirect(cmd,draws,sizeof(VkDrawIndirectCommand),1,sizeof(VkDrawIndirectCommand));
    }
    f->vkCmdEndRendering(cmd);
    handoff(write,true,false);
    stamp(3);
    if (device->canUseDescriptorHeap()) list->invalidateDescriptorHeapBinding();
  }
};

// D3D9 counters are touched under LockDevice. All Vulkan objects, including
// the cached scene, are owned by the serial DXVK command stream.
struct Controller {
  uint32_t draws = 0;
  bool shaded = false;
  Rc<Scene> scene;
  uint32_t frames = 0;
  std::atomic<bool> disabled = false;
  bool timers = false;
  float strength = 0.75f, air = 1.f;
  int32_t mode = Contact;
  int32_t head = 0;      // where the flashlight sits: 0 the left glove, 1 the brow
  std::string control;   // beside a timed private game only
  // The game's side of the world pass. Every new worker starts empty, so its
  // number tells the game's side to send everything again.
  std::atomic<uint32_t> epoch = 1;
  Mirror mirror;
  game::Snapshot snapshot;
  game::Trail trail;
  void* vertexClass = nullptr;
  void* indexClass = nullptr;
  void* textureClass = nullptr;
  uint32_t looks = 0;
  float lookMs = 0, worstLook = 0, worstRead = 0;

  explicit Controller(const Config& config) {
    timers = config.getOption<bool>("d3d9.openNvRayTiming", false);
    strength = .01f * float(std::clamp(config.getOption<int32_t>("d3d9.openNvRayStrength", 75), 0, 150));
    air = .01f * float(std::clamp(config.getOption<int32_t>("d3d9.openNvRayAir", 100), 0, 300));
    head = config.getOption<int32_t>("d3d9.openNvRayHeadMount", 0) != 0;
    mode = std::clamp(config.getOption<int32_t>("d3d9.openNvRayView", 0), int32_t(Contact), int32_t(LightView));
    Logger::info(str::format("d3d9.rays requested, strength ", strength, " mode ", mode));
    if (timers) {
      char path[MAX_PATH*4];
      const DWORD n = GetModuleFileNameA(nullptr,path,DWORD(std::size(path)));
      if (n && n < std::size(path)) control = std::string(path,n).substr(0,std::string(path,n).find_last_of('\\')+1)+"rays.txt";
    }
    if (mode >= Shadows && !game::supported()) {
      Logger::warn("d3d9.rays disabled: the world pass knows only Fallout New Vegas 1.4.0.525");
      disabled = true;
    }
  }

  // A test compares the same view with and without rays in one session.
  int32_t choose() {
    if (control.empty() || (asked++)%16) return mode;
    if (FILE* file = std::fopen(control.c_str(),"r")) {
      int wanted = mode, mount = head;
      if (std::fscanf(file,"%d %d",&wanted,&mount) >= 1 && wanted >= Off && wanted <= LightView
          && (wanted < Shadows || game::supported())) { mode = wanted; head = mount != 0; }
      std::fclose(file);
    }
    return mode;
  }
  uint32_t asked = 0;

  // The game narrows the lens of this same camera for the hands before it
  // clears the depth, so the camera is noted while the world is being drawn.
  static constexpr uint32_t WorldDraws = 24;
  std::optional<Eye> camera;
  // Of the widest targets in this picture, the world is the one with the most
  // draws. What water mirrors is narrower, and its shimmer has fewer draws.
  const void* world = nullptr;
  uint32_t most = 0, widest = 0;
  Fog fog;                 // what most draws of this picture say
  uint32_t votes = 0;
  void drew(const void* target, uint32_t width, const float* constants) {
    if (mode >= Light && width >= widest) {
      if (const auto said = Fog::from(constants)) {
        if (fog == *said) ++votes;
        else if (votes) --votes;
        else { fog = *said; votes = 1; }
      }
    }
    if (++draws < WorldDraws || width < widest) return;
    if (width > widest) { widest = width; most = 0; world = nullptr; }
    if (draws <= most) return;
    most = draws;
    if (std::exchange(world,target) == target) return;
    if (mode < Shadows || disabled) return;
    game::Snapshot glance;
    game::Reader reader{vertexClass,indexClass,glance};
    camera.reset();
    if (game::guarded(&reader,&game::Reader::glimpse) > 0) camera = glance.eye;
  }

  // A test wants to know why a picture came without light.
  std::string clears;
  bool lit = false;
  uint32_t dark = 0;
  void cleared(uint32_t count, uint32_t flags, float z, const void* target, uint32_t width) {
    if (timers && mode >= Shadows && dark%120 == 1 && clears.size() < 600)
      clears += str::format(" [", width, " flags ", flags, " z ", z, " rects ", count, target == world ? " world" : "", camera ? " camera" : "", "]");
  }
  void missing() {
    if (timers && mode >= Shadows) {
      if (lit) dark = 0;
      else if (dark++%120 == 1)
        Logger::info(str::format("d3d9.rays no light: shaded ", shaded, " widest ", widest, " most ", most, " camera ", camera.has_value(), " clears", clears));
    }
    lit = false;
    clears.clear();
  }

  // Has the light of the place stood still for the last two seconds? The
  // clock moves it too slowly to count. Kept light forgets sooner after a door.
  bool settled(const Eye& eye) {
    float now[10] = {float(eye.lamps)};
    for (int i=0; i<3; ++i) { now[1+i] = eye.ambient[i]*4; now[4+i] = eye.sunColour[i]*4; now[7+i] = eye.sun[i]*4; }
    float change = eye.where == where ? 0.f : 1.f;
    for (size_t i=0; i<std::size(now); ++i) change = std::max(change,std::fabs(now[i]-lightOf[i]));
    if (change > .1f) {
      std::copy(std::begin(now),std::end(now),lightOf);
      where = eye.where;
      changed = pictures;
    }
    return pictures-changed > 120;
  }
  float lightOf[10] = {};
  uint32_t where = 0, changed = 0, pictures = 0;

  // The closest lamp, for the log.
  static std::string nearest(const WorldFrame& frame) {
    const Lamp* best = nullptr;
    auto away = [](const Lamp& l) { return l.place[0]*l.place[0]+l.place[1]*l.place[1]+l.place[2]*l.place[2]; };
    for (const auto& lamp : frame.lamps) if (!best || away(lamp) < away(*best)) best = &lamp;
    return best ? str::format(std::sqrt(away(*best)), " radius ", best->radius, " own ", best->own) : "none";
  }

  // Look at the game's scene on the thread that is drawing it.
  std::shared_ptr<WorldFrame> look(IDirect3DVertexBuffer9* vertices, IDirect3DIndexBuffer9* indices,
                                   IDirect3DBaseTexture9* const* textures, size_t count) {
    if (mode < Shadows || disabled || !camera) return nullptr;
    if (vertices) vertexClass = game::at<void*>(vertices,0);
    if (indices) indexClass = game::at<void*>(indices,0);
    for (size_t i=0; i<count && !textureClass; ++i)
      if (textures[i] && textures[i]->GetType() == D3DRTYPE_TEXTURE) textureClass = game::at<void*>(textures[i],0);
    const auto began = high_resolution_clock::now();
    const uint32_t worker = epoch;
    snapshot.begin(*std::exchange(camera,std::nullopt),trail);
    game::Reader reader{vertexClass,indexClass,snapshot,textureClass};
    reader.head = head != 0;
    reader.trail = &trail;
    const int found = game::guarded(&reader,&game::Reader::run);
    if (found < 0) {
      Logger::warn("d3d9.rays disabled: the game's scene could not be read");
      disabled = true;
    }
    if (found <= 0) return nullptr;
    auto frame = std::make_shared<WorldFrame>();
    const auto read = high_resolution_clock::now();
    mirror.update(snapshot,worker,*frame);
    lit = true;
    frame->eye.reach = 20000.f;
    frame->eye.air = air;
    frame->eye.memory = settled(frame->eye) ? 512 : 48;
    frame->eye.frame = ++pictures;
    frame->eye.seconds = float(GetTickCount64()%3600000)*.001f;
    lookMs = std::chrono::duration<float,std::milli>(high_resolution_clock::now()-began).count();
    worstLook = std::max(worstLook,lookMs);
    const float readMs = std::chrono::duration<float,std::milli>(read-began).count();
    worstRead = std::max(worstRead,readMs);
    if (timers && !(looks++%300)) {
      const auto& c = snapshot.counts;
      const auto& e = frame->eye;
      Logger::info(str::format("d3d9.rays scene nodes ", c.nodes, " shapes ", c.shapes, " placed ", frame->objects.size(),
        " skinned ", c.skinned, " distant ", c.distant, " blended ", c.blended, " tested ", c.tested, " cut ", c.cut, " effects ", c.effects,
        " unready ", c.unready, " foreign ", c.foreign, " hidden ", c.hidden, " refused ", mirror.refused, " crooked ", mirror.crooked,
        " waiting ", mirror.waiting, " meshes ", mirror.size(), " pictures ", mirror.pictures(), " lamps ", e.lamps, " roots ", trail.now.size(), " opened ", trail.opened, " read_ms ", readMs, " worst_read ", worstRead, " look_ms ", lookMs, " worst ", worstLook));
      Logger::info(str::format("d3d9.rays light indoors ", e.indoors, " cloaked ", e.ghosts, " flashlight ", e.flashlight, " at ", e.torch[0], " ", e.torch[1], " ", e.torch[2], " near ", nearest(*frame), " sun ", e.sun[0], " ", e.sun[1], " ", e.sun[2],
        " colour ", e.sunColour[0], " ", e.sunColour[1], " ", e.sunColour[2],
        " ambient ", e.ambient[0], " ", e.ambient[1], " ", e.ambient[2],
        " lens ", e.left, " ", e.width, " ", e.top, " ", e.height, " ", e.nearest, " ", e.farthest,
        " fog ", fog.end, " ", fog.span, " ", fog.power, " ", fog.colour[0], " ", fog.colour[1], " ", fog.colour[2], " votes ", votes));
      worstLook = worstRead = 0;
    }
    return frame;
  }

  void run(DxvkContext* ctx, const Rc<DxvkDevice>& device, const Rc<DxvkImageView>& target,
           const Rc<DxvkImage>& depth, int32_t kind, const std::shared_ptr<WorldFrame>& world, const Fog& air) {
    if (disabled || kind == Off || (kind >= Shadows && !world)) return;
    try {
      const auto& z = depth->info();
      const auto& rt = target->image()->info();
      // The depth may be larger than the picture: below 2048 lines the game shares it with its shadow maps.
      const auto w = rt.extent.width, h = rt.extent.height;
      int32_t bits = 0;
      if (z.format == VK_FORMAT_D24_UNORM_S8_UINT || z.format == VK_FORMAT_X8_D24_UNORM_PACK32)
        bits = 24;
      if (z.format == VK_FORMAT_D32_SFLOAT || z.format == VK_FORMAT_D32_SFLOAT_S8_UINT)
        bits = 32;
      if (!(w >= 320 && h >= 180 && w <= 4096 && h <= 4096 && uint64_t(w)*h <= 4096ull*2304
        && z.extent.width >= w && z.extent.height >= h && bits
        && (z.usage & VK_IMAGE_USAGE_TRANSFER_SRC_BIT) && (rt.usage & VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT)
        && (kind < Shadows || (rt.usage & VK_IMAGE_USAGE_TRANSFER_SRC_BIT))
        && z.sampleCount == VK_SAMPLE_COUNT_1_BIT && rt.sampleCount == VK_SAMPLE_COUNT_1_BIT
        && z.mipLevels == 1 && z.numLayers == 1 && target->subresources().layerCount == 1
        && target->subresources().baseMipLevel == 0 && target->subresources().levelCount == 1))
        throw std::runtime_error(str::format("unsupported lighting attachments, picture ", w, "x", h, " of ", uint32_t(rt.sampleCount), " depth ",
          z.extent.width, "x", z.extent.height, " of ", uint32_t(z.sampleCount), " format ", uint32_t(z.format)));
      const auto format = target->info().format;
      require(format == VK_FORMAT_R16G16B16A16_SFLOAT,"expected Gamebryo HDR target");
      View view{int32_t(w),int32_t(h),6,kind >= Shadows ? 2 : 4,bits,.575f,strength,kind};
      if (scene == nullptr || scene->width != w || scene->height != h || scene->format != format || scene->data.bits != bits
          || scene->data.mode != kind) {
        if (scene != nullptr) ++epoch;
        scene = nullptr;
        Rc<Scene> next = new Scene(device,view,format);
        next->init(device,timers);
        scene = std::move(next);
        Logger::info(str::format("d3d9.rays ready ", w, "x", h, " depth ", bits,
          " probes ", divide(w,view.step)*divide(h,view.step)));
      }
      // Meshes meant for the previous worker cannot be used by this one.
      if (world && world->epoch != epoch) return;
      Rc<Stamp> stamp;
      if (timers && scene->vk.timestamp > 0 && !(frames%30)) {
        const auto& p = *scene->peer.packet;
        std::string notes = str::format(" mesh ", p.sample ? p.meshMs : -1.f, " queries ", p.sample ? p.queryMs : -1.f);
        if (world) notes += str::format(" agreed ", p.agreed, "/", p.seen, " meshes ", p.meshes, " triangles ", p.triangles);
        stamp = new Stamp(scene->vk,frames,std::move(notes));
      }
      scene->record(ctx,device,target,depth,stamp,world.get(),air);
      if (!frames++) Logger::info("d3d9.rays first hardware ray query pass recorded");
    } catch (const std::exception& e) {
      Logger::warn(str::format("d3d9.rays disabled: ",e.what()));
      disabled = true;
      scene = nullptr;
    }
  }
};
} // namespace dxvk::flat_light
