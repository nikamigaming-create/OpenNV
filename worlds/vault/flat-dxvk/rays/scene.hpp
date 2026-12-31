#pragma once

#include <cmath>
#include "opennv_request.hpp"
#include "opennv_compose_spv.hpp"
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
  float meshMs = -1, queryMs = -1;
  Stamp(const Api& vk, uint32_t i) : fn(vk.fn), period(vk.timestamp), index(i) {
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
                               " ", delta(2,3), " ", delta(0,3), " mesh ", meshMs, " queries ", queryMs));
    } else Logger::warn("d3d9.rays GPU timestamp missing");
    fn->vkDestroyQueryPool(fn->device(), pool, nullptr);
  }
};

struct Scene : RcObject {
  Api vk;
  const View data;
  const uint32_t width, height;
  const VkFormat format;
  uint64_t turn = 0;
  Peer peer;
  Rc<DxvkFence> sync;
  VkBuffer shared = VK_NULL_HANDLE;
  VkDeviceMemory allocation = VK_NULL_HANDLE;
  VkDescriptorSetLayout bindings = VK_NULL_HANDLE;
  VkPipelineLayout layout = VK_NULL_HANDLE;
  VkDescriptorPool pool = VK_NULL_HANDLE;
  VkDescriptorSet set = VK_NULL_HANDLE;
  VkPipeline compose = VK_NULL_HANDLE;
  static constexpr VkShaderStageFlags stages = VK_SHADER_STAGE_FRAGMENT_BIT;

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
    auto desc = sharedBuffer(data,external);
    require(vk.fn->vkCreateBuffer(vk.dev,&desc,nullptr,&shared) == VK_SUCCESS,"create shared depth and AO");
    VkMemoryRequirements req;
    vk.fn->vkGetBufferMemoryRequirements(vk.dev,shared,&req);
    const auto& memory = adapter->memoryProperties();
    uint32_t type = 0;
    for (; type < memory.memoryTypeCount; ++type)
      if ((req.memoryTypeBits & (1u<<type)) &&
          (memory.memoryTypes[type].propertyFlags & VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT)) break;
    require(type < memory.memoryTypeCount && req.size <= (128ull<<20), "no exportable device-local memory");
    packet.type = type;
    packet.allocation = req.size;
    VkMemoryDedicatedAllocateInfo dedicated = {VK_STRUCTURE_TYPE_MEMORY_DEDICATED_ALLOCATE_INFO};
    dedicated.buffer = shared;
    VkExportMemoryAllocateInfo share = {VK_STRUCTURE_TYPE_EXPORT_MEMORY_ALLOCATE_INFO};
    share.pNext = &dedicated;
    share.handleTypes = gpuHandle;
    VkMemoryAllocateInfo alloc = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
    alloc.pNext = &share;
    alloc.allocationSize = req.size;
    alloc.memoryTypeIndex = type;
    require(vk.fn->vkAllocateMemory(vk.dev,&alloc,nullptr,&allocation) == VK_SUCCESS,"external GPU allocation");
    require(vk.fn->vkBindBufferMemory(vk.dev,shared,allocation,0) == VK_SUCCESS,"external GPU memory binding");
    VkMemoryGetWin32HandleInfoKHR exportInfo = {VK_STRUCTURE_TYPE_MEMORY_GET_WIN32_HANDLE_INFO_KHR};
    exportInfo.handleType = gpuHandle;
    exportInfo.memory = allocation;
    opennv_light::Handle gpu;
    require(vk.fn->vkGetMemoryWin32HandleKHR &&
            vk.fn->vkGetMemoryWin32HandleKHR(vk.dev,&exportInfo,&gpu.value) == VK_SUCCESS &&
            gpu.valid(), "GPU allocation export");
    DxvkFenceCreateInfo semaphore{};
    semaphore.openNvPeer = true;
    semaphore.sharedType = fenceHandle;
    sync = device->createFence(semaphore);
    opennv_light::Handle timeline(sync->sharedHandle());
    require(timeline.valid(),"shared timeline export");
    prepareDescriptors();
    preparePipelines();
    peer.launch(gpu.value,timeline.value);
  }

  void prepareDescriptors() {
    constexpr auto storage = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;
    VkDescriptorSetLayoutBinding entries[] = {
      { 0,storage,1,stages,nullptr }, { 3,storage,1,stages,nullptr }
    };
    VkDescriptorSetLayoutCreateInfo desc = { VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO };
    desc.bindingCount = 2;
    desc.pBindings = entries;
    require(vk.fn->vkCreateDescriptorSetLayout(vk.dev,&desc,nullptr,&bindings) == VK_SUCCESS, "descriptor layout");
    VkPushConstantRange range = { stages,0,sizeof(View) };
    VkPipelineLayoutCreateInfo pipeline = { VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO };
    pipeline.setLayoutCount = 1;
    pipeline.pSetLayouts = &bindings;
    pipeline.pushConstantRangeCount = 1;
    pipeline.pPushConstantRanges = &range;
    require(vk.fn->vkCreatePipelineLayout(vk.dev,&pipeline,nullptr,&layout) == VK_SUCCESS, "pipeline layout");
    VkDescriptorPoolSize sizes[] = {{storage,2}};
    VkDescriptorPoolCreateInfo bank = { VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO };
    bank.maxSets = 1;
    bank.poolSizeCount = 1;
    bank.pPoolSizes = sizes;
    require(vk.fn->vkCreateDescriptorPool(vk.dev,&bank,nullptr,&pool) == VK_SUCCESS, "descriptors");
    VkDescriptorSetAllocateInfo allocation = { VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO };
    allocation.descriptorPool = pool;
    allocation.descriptorSetCount = 1;
    allocation.pSetLayouts = &bindings;
    require(vk.fn->vkAllocateDescriptorSets(vk.dev,&allocation,&set) == VK_SUCCESS, "set allocation");
    VkDescriptorBufferInfo buffers[] = {
      {shared,0,data.pixels()}, {shared,data.offset(),data.probes()}
    };
    VkWriteDescriptorSet writes[2] = {};
    for (uint32_t i = 0; i < 2; ++i) {
      writes[i].sType = VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET;
      writes[i].dstSet = set;
      writes[i].dstBinding = entries[i].binding;
      writes[i].descriptorType = entries[i].descriptorType;
      writes[i].descriptorCount = 1;
      writes[i].pBufferInfo = buffers+i;
    }
    vk.fn->vkUpdateDescriptorSets(vk.dev,2,writes,0,nullptr);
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
    Shader vs(vk,VK_SHADER_STAGE_VERTEX_BIT,openNvTriangle);
    Shader fs(vk,VK_SHADER_STAGE_FRAGMENT_BIT,openNvCompose);
    VkPipelineShaderStageCreateInfo shaders[] = {vs.stage,fs.stage};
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
  }

  ~Scene() {
    if (compose) vk.fn->vkDestroyPipeline(vk.dev, compose, nullptr);
    if (pool) vk.fn->vkDestroyDescriptorPool(vk.dev, pool, nullptr);
    if (layout) vk.fn->vkDestroyPipelineLayout(vk.dev, layout, nullptr);
    if (bindings) vk.fn->vkDestroyDescriptorSetLayout(vk.dev, bindings, nullptr);
    if (shared) vk.fn->vkDestroyBuffer(vk.dev,shared,nullptr);
    if (allocation) vk.fn->vkFreeMemory(vk.dev,allocation,nullptr);
  }

  void waitResult() {
    uint64_t value = 2 * turn;
    VkSemaphore semaphore = sync->handle();
    VkSemaphoreWaitInfo wait = {VK_STRUCTURE_TYPE_SEMAPHORE_WAIT_INFO};
    wait.semaphoreCount = 1;
    wait.pSemaphores = &semaphore;
    wait.pValues = &value;
    // Never put a wait for an unresponsive process on the game's GPU queue.
    const auto result = vk.fn->vkWaitSemaphores(vk.dev,&wait,turn==1 ? 2000000000ull : 500000000ull);
    peer.check();
    require(result == VK_SUCCESS,"64-bit ray query timed out");
  }

  void record(DxvkContext* ctx, const Rc<DxvkDevice>& device, const Rc<DxvkImageView>& target,
              const Rc<DxvkImage>& surface, const Rc<Stamp>& timing) {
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
      auto edge = transfer(shared,vk.family,back);
      if (share) {
        dep.bufferMemoryBarrierCount = 1;
        dep.pBufferMemoryBarriers = &edge;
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
    handoff(read,true,true);
    stamp(1);
    list->signalFence(sync,++turn*2-1);
    ctx->flushCommandList(nullptr,0);
    waitResult();
    if (timer) {
      auto packet = peer.packet;
      auto now = GetTickCount64();
      while (InterlockedCompareExchange(&packet->sample,0,0) != LONG(turn) && GetTickCount64()-now < 10)
        SwitchToThread();
      if (packet->sample == LONG(turn)) {
        timing->meshMs = packet->meshMs;
        timing->queryMs = packet->queryMs;
      } else Logger::warn("d3d9.rays GPU timestamp missing");
    }
    list = ctx->beginExternalRendering();
    list->openNvWait(sync,turn*2);
    list->track(Rc<Scene>(this));
    list->track(dst,DxvkAccess::Write);
    if (timing) list->track(timing);
    cmd = list->openNvGraphicsCommands();
    stamp(2);
    handoff(write,false,true);
    f->vkCmdPushConstants(cmd,layout,stages,0,sizeof(data),&data);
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
    f->vkCmdDraw(cmd,3,1,0,0);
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
  bool disabled = false;
  bool timers = false;
  float strength = 0.75f;
  int32_t mode = 0;

  explicit Controller(const Config& config) {
    timers = config.getOption<bool>("d3d9.openNvRayTiming", false);
    strength = .01f * float(std::clamp(config.getOption<int32_t>("d3d9.openNvRayStrength", 75), 0, 150));
    mode = std::clamp(config.getOption<int32_t>("d3d9.openNvRayView", 0), 0, 1);
    Logger::info(str::format("d3d9.rays requested, strength ", strength, " debug ", mode));
  }

  void run(DxvkContext* ctx, const Rc<DxvkDevice>& device, const Rc<DxvkImageView>& target,
           const Rc<DxvkImage>& depth) {
    if (disabled) return;
    try {
      const auto& z = depth->info();
      const auto& rt = target->image()->info();
      const auto w = z.extent.width, h = z.extent.height;
      int32_t bits = 0;
      if (z.format == VK_FORMAT_D24_UNORM_S8_UINT || z.format == VK_FORMAT_X8_D24_UNORM_PACK32)
        bits = 24;
      if (z.format == VK_FORMAT_D32_SFLOAT || z.format == VK_FORMAT_D32_SFLOAT_S8_UINT)
        bits = 32;
      require(w >= 320 && h >= 180 && w <= 4096 && h <= 4096 && uint64_t(w)*h <= 4096ull*2304
        && rt.extent.width == w && rt.extent.height == h && bits
        && (z.usage & VK_IMAGE_USAGE_TRANSFER_SRC_BIT) && (rt.usage & VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT)
        && z.sampleCount == VK_SAMPLE_COUNT_1_BIT && rt.sampleCount == VK_SAMPLE_COUNT_1_BIT
        && z.mipLevels == 1 && z.numLayers == 1 && target->subresources().layerCount == 1
        && target->subresources().baseMipLevel == 0 && target->subresources().levelCount == 1,
        "unsupported lighting attachments");
      const auto format = target->info().format;
      require(format == VK_FORMAT_R16G16B16A16_SFLOAT,"expected Gamebryo HDR target");
      View view{int32_t(w),int32_t(h),6,4,bits,.575f,strength,mode};
      if (scene == nullptr || scene->width != w || scene->height != h || scene->format != format || scene->data.bits != bits) {
        scene = nullptr;
        Rc<Scene> next = new Scene(device,view,format);
        next->init(device,timers);
        scene = std::move(next);
        Logger::info(str::format("d3d9.rays ready ", w, "x", h, " depth ", bits,
          " primitives ", 2*divide(w-1,view.spacing)*divide(h-1,view.spacing),
          " probes ", divide(w,view.step)*divide(h,view.step)));
      }
      Rc<Stamp> stamp;
      if (timers && scene->vk.timestamp > 0 && !(frames%30))
        stamp = new Stamp(scene->vk,frames);
      scene->record(ctx,device,target,depth,stamp);
      if (!frames++) Logger::info("d3d9.rays first hardware ray query pass recorded");
    } catch (const std::exception& e) {
      Logger::warn(str::format("d3d9.rays disabled: ",e.what()));
      disabled = true;
      scene = nullptr;
    }
  }
};
} // namespace dxvk::flat_light
