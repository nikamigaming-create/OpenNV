// The x86 ICD need not implement acceleration structures. Only the worker
// requests the ray-query extensions. Match both Vulkan UUIDs before importing.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#define VK_NO_PROTOTYPES
#define VK_USE_PLATFORM_WIN32_KHR
#include <windows.h>
#include <vulkan/vulkan.h>
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
#include "exchange.hpp"
#include "opennv_mesh_spv.hpp"
#include "opennv_query_spv.hpp"

namespace opennv_light {
static_assert(sizeof(void*) == 8);

struct Api {
  HMODULE loader = nullptr;
  VkInstance instance = VK_NULL_HANDLE;
  VkDevice dev = VK_NULL_HANDLE;
  VkQueue queue = VK_NULL_HANDLE;
  uint32_t family = UINT32_MAX;
  VkPhysicalDeviceMemoryProperties memory{};
  uint32_t alignment = 0;
  VkPhysicalDeviceAccelerationStructurePropertiesKHR limits =
      { VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_ACCELERATION_STRUCTURE_PROPERTIES_KHR };
  float timestamp = 0;
  const Api* fn = this;
  PFN_vkGetInstanceProcAddr instanceProc = nullptr;
  PFN_vkGetDeviceProcAddr deviceProc = nullptr;
  PFN_vkDestroyInstance vkDestroyInstance = nullptr;
  PFN_vkAllocateCommandBuffers vkAllocateCommandBuffers = nullptr;
  PFN_vkAllocateDescriptorSets vkAllocateDescriptorSets = nullptr;
  PFN_vkAllocateMemory vkAllocateMemory = nullptr;
  PFN_vkBeginCommandBuffer vkBeginCommandBuffer = nullptr;
  PFN_vkBindBufferMemory vkBindBufferMemory = nullptr;
  PFN_vkCmdBindDescriptorSets vkCmdBindDescriptorSets = nullptr;
  PFN_vkCmdBindPipeline vkCmdBindPipeline = nullptr;
  PFN_vkCmdDispatch vkCmdDispatch = nullptr;
  PFN_vkCmdPipelineBarrier2 vkCmdPipelineBarrier2 = nullptr;
  PFN_vkCmdPushConstants vkCmdPushConstants = nullptr;
  PFN_vkCmdResetQueryPool vkCmdResetQueryPool = nullptr;
  PFN_vkCmdUpdateBuffer vkCmdUpdateBuffer = nullptr;
  PFN_vkCmdWriteTimestamp2 vkCmdWriteTimestamp2 = nullptr;
  PFN_vkCreateBuffer vkCreateBuffer = nullptr;
  PFN_vkCreateCommandPool vkCreateCommandPool = nullptr;
  PFN_vkCreateComputePipelines vkCreateComputePipelines = nullptr;
  PFN_vkCreateDescriptorPool vkCreateDescriptorPool = nullptr;
  PFN_vkCreateDescriptorSetLayout vkCreateDescriptorSetLayout = nullptr;
  PFN_vkCreatePipelineLayout vkCreatePipelineLayout = nullptr;
  PFN_vkCreateQueryPool vkCreateQueryPool = nullptr;
  PFN_vkCreateSemaphore vkCreateSemaphore = nullptr;
  PFN_vkCreateShaderModule vkCreateShaderModule = nullptr;
  PFN_vkDestroyBuffer vkDestroyBuffer = nullptr;
  PFN_vkDestroyCommandPool vkDestroyCommandPool = nullptr;
  PFN_vkDestroyDescriptorPool vkDestroyDescriptorPool = nullptr;
  PFN_vkDestroyDescriptorSetLayout vkDestroyDescriptorSetLayout = nullptr;
  PFN_vkDestroyDevice vkDestroyDevice = nullptr;
  PFN_vkDestroyPipeline vkDestroyPipeline = nullptr;
  PFN_vkDestroyPipelineLayout vkDestroyPipelineLayout = nullptr;
  PFN_vkDestroyQueryPool vkDestroyQueryPool = nullptr;
  PFN_vkDestroySemaphore vkDestroySemaphore = nullptr;
  PFN_vkDestroyShaderModule vkDestroyShaderModule = nullptr;
  PFN_vkEndCommandBuffer vkEndCommandBuffer = nullptr;
  PFN_vkFreeMemory vkFreeMemory = nullptr;
  PFN_vkGetBufferDeviceAddress vkGetBufferDeviceAddress = nullptr;
  PFN_vkGetBufferMemoryRequirements vkGetBufferMemoryRequirements = nullptr;
  PFN_vkGetDeviceQueue vkGetDeviceQueue = nullptr;
  PFN_vkGetQueryPoolResults vkGetQueryPoolResults = nullptr;
  PFN_vkImportSemaphoreWin32HandleKHR vkImportSemaphoreWin32HandleKHR = nullptr;
  PFN_vkQueueSubmit vkQueueSubmit = nullptr;
  PFN_vkUpdateDescriptorSets vkUpdateDescriptorSets = nullptr;
  PFN_vkWaitSemaphores vkWaitSemaphores = nullptr;
  PFN_vkCreateAccelerationStructureKHR create = nullptr;
  PFN_vkDestroyAccelerationStructureKHR destroy = nullptr;
  PFN_vkGetAccelerationStructureDeviceAddressKHR address = nullptr;
  PFN_vkGetAccelerationStructureBuildSizesKHR sizes = nullptr;
  PFN_vkCmdBuildAccelerationStructuresKHR build = nullptr;
  void init(const Packet& data) {
    loader = LoadLibraryExW(L"vulkan-1.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32);
    require(loader != nullptr, "Windows Vulkan loader unavailable");
    instanceProc = reinterpret_cast<PFN_vkGetInstanceProcAddr>(GetProcAddress(loader, "vkGetInstanceProcAddr"));
    require(instanceProc != nullptr, "Vulkan loader entry point");
#define INSTANCE(key) \
    auto key = reinterpret_cast<PFN_##key>(instanceProc(instance, #key)); \
    require(key != nullptr, #key)
    INSTANCE(vkCreateInstance);
    VkApplicationInfo app = {VK_STRUCTURE_TYPE_APPLICATION_INFO};
    app.apiVersion = VK_API_VERSION_1_3;
    app.pApplicationName = "OpenNV Lighting";
    VkInstanceCreateInfo request = {VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};
    request.pApplicationInfo = &app;
    require(vkCreateInstance(&request,nullptr,&instance) == VK_SUCCESS, "64-bit Vulkan 1.3 unavailable");
    vkDestroyInstance = reinterpret_cast<PFN_vkDestroyInstance>(instanceProc(instance,"vkDestroyInstance"));
    INSTANCE(vkEnumeratePhysicalDevices);
    INSTANCE(vkGetPhysicalDeviceProperties2);
    INSTANCE(vkGetPhysicalDeviceFeatures2);
    INSTANCE(vkGetPhysicalDeviceMemoryProperties);
    INSTANCE(vkGetPhysicalDeviceFormatProperties);
    INSTANCE(vkGetPhysicalDeviceQueueFamilyProperties);
    deviceProc = reinterpret_cast<PFN_vkGetDeviceProcAddr>(instanceProc(instance,"vkGetDeviceProcAddr"));
    require(vkDestroyInstance && deviceProc, "missing Vulkan loader functions");
    INSTANCE(vkCreateDevice);
#undef INSTANCE
    uint32_t count = 0;
    require(vkEnumeratePhysicalDevices(instance,&count,nullptr) == VK_SUCCESS && count, "no GPU");
    std::vector<VkPhysicalDevice> adapters(count);
    require(vkEnumeratePhysicalDevices(instance,&count,adapters.data()) == VK_SUCCESS, "changed GPU list");
    VkPhysicalDevice gpu = VK_NULL_HANDLE;
    VkPhysicalDeviceIDProperties id = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_ID_PROPERTIES};
    id.pNext = &limits;
    VkPhysicalDeviceProperties2 properties = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2};
    properties.pNext = &id;
    for (auto adapter : adapters) {
      vkGetPhysicalDeviceProperties2(adapter,&properties);
      if (!memcmp(id.deviceUUID,data.device,VK_UUID_SIZE) && !memcmp(id.driverUUID,data.driver,VK_UUID_SIZE)) {
        gpu = adapter;
        break;
      }
    }
    require(gpu && properties.properties.apiVersion >= VK_API_VERSION_1_3, "no matching 64-bit Vulkan adapter and driver");
    alignment = limits.minAccelerationStructureScratchOffsetAlignment;
    require(alignment && !(alignment & (alignment-1)), "no acceleration structures");
    vkGetPhysicalDeviceMemoryProperties(gpu,&memory);
    VkFormatProperties vertex = {};
    vkGetPhysicalDeviceFormatProperties(gpu,VK_FORMAT_R32G32B32_SFLOAT,&vertex);
    require(vertex.bufferFeatures & VK_FORMAT_FEATURE_ACCELERATION_STRUCTURE_VERTEX_BUFFER_BIT_KHR,
            "invalid acceleration structure vertex format");
    const auto& caps = properties.properties.limits;
    require(data.view.offset() % caps.minStorageBufferOffsetAlignment == 0 &&
            caps.maxStorageBufferRange >= data.view.bytes(), "unsupported storage limits");
    vkGetPhysicalDeviceQueueFamilyProperties(gpu,&count,nullptr);
    std::vector<VkQueueFamilyProperties> queues(count);
    vkGetPhysicalDeviceQueueFamilyProperties(gpu,&count,queues.data());
    for (uint32_t i=0; i<count; ++i) {
      if (queues[i].queueCount && (queues[i].queueFlags & VK_QUEUE_COMPUTE_BIT)) {
        family = i;
        if (queues[i].timestampValidBits == 64) timestamp = caps.timestampPeriod;
        break;
      }
    }
    require(family != UINT32_MAX && (!data.timing || timestamp > 0), "compute queue or timer unavailable");
    VkPhysicalDeviceRayQueryFeaturesKHR queries = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_RAY_QUERY_FEATURES_KHR};
    VkPhysicalDeviceAccelerationStructureFeaturesKHR scene = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_ACCELERATION_STRUCTURE_FEATURES_KHR};
    VkPhysicalDeviceVulkan13Features thirteen = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_3_FEATURES};
    VkPhysicalDeviceVulkan12Features twelve = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_FEATURES};
    VkPhysicalDeviceFeatures2 supported = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2};
    supported.pNext = &twelve;
    twelve.pNext = &thirteen;
    thirteen.pNext = &scene;
    scene.pNext = &queries;
    vkGetPhysicalDeviceFeatures2(gpu,&supported);
    require(queries.rayQuery && scene.accelerationStructure && twelve.bufferDeviceAddress &&
            twelve.timelineSemaphore && thirteen.synchronization2, "unsupported 64-bit ray or sync features");
    // Enable only the five features used below.
    twelve = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_FEATURES, &thirteen};
    thirteen = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_3_FEATURES, &scene};
    scene = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_ACCELERATION_STRUCTURE_FEATURES_KHR, &queries};
    twelve.bufferDeviceAddress = twelve.timelineSemaphore = thirteen.synchronization2 = scene.accelerationStructure = VK_TRUE;
    const char* extensions[] = {VK_KHR_EXTERNAL_MEMORY_WIN32_EXTENSION_NAME, VK_KHR_EXTERNAL_SEMAPHORE_WIN32_EXTENSION_NAME,
      VK_KHR_RAY_QUERY_EXTENSION_NAME, VK_KHR_ACCELERATION_STRUCTURE_EXTENSION_NAME, VK_KHR_DEFERRED_HOST_OPERATIONS_EXTENSION_NAME};
    const float priority = 1.f;
    VkDeviceQueueCreateInfo queueInfo = {VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};
    queueInfo.queueFamilyIndex = family;
    queueInfo.queueCount = 1;
    queueInfo.pQueuePriorities = &priority;
    VkDeviceCreateInfo info = {VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};
    info.pNext = &twelve;
    info.queueCreateInfoCount = 1;
    info.pQueueCreateInfos = &queueInfo;
    info.enabledExtensionCount = uint32_t(std::size(extensions));
    info.ppEnabledExtensionNames = extensions;
    require(vkCreateDevice(gpu,&info,nullptr,&dev) == VK_SUCCESS, "64-bit Vulkan device creation");
#define DEVICE(field, key) \
    field = reinterpret_cast<PFN_##key>(deviceProc(dev, #key)); \
    require(field != nullptr, #key)
    DEVICE(vkAllocateCommandBuffers, vkAllocateCommandBuffers);
    DEVICE(vkAllocateDescriptorSets, vkAllocateDescriptorSets);
    DEVICE(vkAllocateMemory, vkAllocateMemory);
    DEVICE(vkBeginCommandBuffer, vkBeginCommandBuffer);
    DEVICE(vkBindBufferMemory, vkBindBufferMemory);
    DEVICE(vkCmdBindDescriptorSets, vkCmdBindDescriptorSets);
    DEVICE(vkCmdBindPipeline, vkCmdBindPipeline);
    DEVICE(vkCmdDispatch, vkCmdDispatch);
    DEVICE(vkCmdPipelineBarrier2, vkCmdPipelineBarrier2);
    DEVICE(vkCmdPushConstants, vkCmdPushConstants);
    DEVICE(vkCmdResetQueryPool, vkCmdResetQueryPool);
    DEVICE(vkCmdUpdateBuffer, vkCmdUpdateBuffer);
    DEVICE(vkCmdWriteTimestamp2, vkCmdWriteTimestamp2);
    DEVICE(vkCreateBuffer, vkCreateBuffer);
    DEVICE(vkCreateCommandPool, vkCreateCommandPool);
    DEVICE(vkCreateComputePipelines, vkCreateComputePipelines);
    DEVICE(vkCreateDescriptorPool, vkCreateDescriptorPool);
    DEVICE(vkCreateDescriptorSetLayout, vkCreateDescriptorSetLayout);
    DEVICE(vkCreatePipelineLayout, vkCreatePipelineLayout);
    DEVICE(vkCreateQueryPool, vkCreateQueryPool);
    DEVICE(vkCreateSemaphore, vkCreateSemaphore);
    DEVICE(vkCreateShaderModule, vkCreateShaderModule);
    DEVICE(vkDestroyBuffer, vkDestroyBuffer);
    DEVICE(vkDestroyCommandPool, vkDestroyCommandPool);
    DEVICE(vkDestroyDescriptorPool, vkDestroyDescriptorPool);
    DEVICE(vkDestroyDescriptorSetLayout, vkDestroyDescriptorSetLayout);
    DEVICE(vkDestroyDevice, vkDestroyDevice);
    DEVICE(vkDestroyPipeline, vkDestroyPipeline);
    DEVICE(vkDestroyPipelineLayout, vkDestroyPipelineLayout);
    DEVICE(vkDestroyQueryPool, vkDestroyQueryPool);
    DEVICE(vkDestroySemaphore, vkDestroySemaphore);
    DEVICE(vkDestroyShaderModule, vkDestroyShaderModule);
    DEVICE(vkEndCommandBuffer, vkEndCommandBuffer);
    DEVICE(vkFreeMemory, vkFreeMemory);
    DEVICE(vkGetBufferDeviceAddress, vkGetBufferDeviceAddress);
    DEVICE(vkGetBufferMemoryRequirements, vkGetBufferMemoryRequirements);
    DEVICE(vkGetDeviceQueue, vkGetDeviceQueue);
    DEVICE(vkGetQueryPoolResults, vkGetQueryPoolResults);
    DEVICE(vkImportSemaphoreWin32HandleKHR, vkImportSemaphoreWin32HandleKHR);
    DEVICE(vkQueueSubmit, vkQueueSubmit);
    DEVICE(vkUpdateDescriptorSets, vkUpdateDescriptorSets);
    DEVICE(vkWaitSemaphores, vkWaitSemaphores);
    DEVICE(create, vkCreateAccelerationStructureKHR);
    DEVICE(destroy, vkDestroyAccelerationStructureKHR);
    DEVICE(address, vkGetAccelerationStructureDeviceAddressKHR);
    DEVICE(sizes, vkGetAccelerationStructureBuildSizesKHR);
    DEVICE(build, vkCmdBuildAccelerationStructuresKHR);
#undef DEVICE
    vkGetDeviceQueue(dev,family,0,&queue);
  }

  ~Api() {
    if (vkDestroyDevice && dev) vkDestroyDevice(dev,nullptr);
    if (vkDestroyInstance && instance) vkDestroyInstance(instance,nullptr);
    if (loader) FreeLibrary(loader);
  }
};
} // namespace opennv_light

#include "compute.hpp"

namespace opennv_light {
struct Worker {
  const Api& vk;
  VkDevice dev;
  VkBuffer shared = VK_NULL_HANDLE;
  VkDeviceMemory allocation = VK_NULL_HANDLE;
  VkSemaphore timeline = VK_NULL_HANDLE;
  VkCommandPool commands = VK_NULL_HANDLE;
  VkCommandBuffer cmd = VK_NULL_HANDLE;
  VkQueryPool timer = VK_NULL_HANDLE;

  explicit Worker(const Api& api) : vk(api), dev(api.dev) {}
  void init(const Packet& data, HANDLE gpu, HANDLE fence) {
    VkExternalMemoryBufferCreateInfo external = {VK_STRUCTURE_TYPE_EXTERNAL_MEMORY_BUFFER_CREATE_INFO};
    external.handleTypes = gpuHandle;
    const auto desc = sharedBuffer(data.view,external);
    require(vk.vkCreateBuffer(dev,&desc,nullptr,&shared) == VK_SUCCESS,"external lighting buffer");
    VkMemoryRequirements req;
    vk.vkGetBufferMemoryRequirements(dev,shared,&req);
    require(req.size == data.allocation && data.type < vk.memory.memoryTypeCount &&
            (req.memoryTypeBits & (1u<<data.type)), "incompatible shared allocation");
    VkMemoryDedicatedAllocateInfo dedicated = {VK_STRUCTURE_TYPE_MEMORY_DEDICATED_ALLOCATE_INFO};
    dedicated.buffer = shared;
    VkImportMemoryWin32HandleInfoKHR source = {VK_STRUCTURE_TYPE_IMPORT_MEMORY_WIN32_HANDLE_INFO_KHR};
    source.pNext = &dedicated;
    source.handleType = gpuHandle;
    source.handle = gpu;
    VkMemoryAllocateInfo alloc = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
    alloc.pNext = &source;
    alloc.allocationSize = req.size;
    alloc.memoryTypeIndex = data.type;
    require(vk.vkAllocateMemory(dev,&alloc,nullptr,&allocation) == VK_SUCCESS, "GPU allocation import");
    require(vk.vkBindBufferMemory(dev,shared,allocation,0) == VK_SUCCESS, "GPU memory bind");
    VkSemaphoreTypeCreateInfo type = {VK_STRUCTURE_TYPE_SEMAPHORE_TYPE_CREATE_INFO};
    type.semaphoreType = VK_SEMAPHORE_TYPE_TIMELINE;
    VkSemaphoreCreateInfo semaphore = {VK_STRUCTURE_TYPE_SEMAPHORE_CREATE_INFO};
    semaphore.pNext = &type;
    require(vk.vkCreateSemaphore(dev,&semaphore,nullptr,&timeline) == VK_SUCCESS, "create timeline");
    VkImportSemaphoreWin32HandleInfoKHR imported = {VK_STRUCTURE_TYPE_IMPORT_SEMAPHORE_WIN32_HANDLE_INFO_KHR};
    imported.semaphore = timeline;
    imported.handleType = fenceHandle;
    imported.handle = fence;
    require(vk.vkImportSemaphoreWin32HandleKHR(dev,&imported) == VK_SUCCESS,"timeline semaphore import");
    VkCommandPoolCreateInfo pool = {VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};
    pool.queueFamilyIndex = vk.family;
    require(vk.vkCreateCommandPool(dev,&pool,nullptr,&commands) == VK_SUCCESS, "create commands");
    VkCommandBufferAllocateInfo list = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};
    list.commandPool = commands;
    list.commandBufferCount = 1;
    list.level = VK_COMMAND_BUFFER_LEVEL_PRIMARY;
    require(vk.vkAllocateCommandBuffers(dev,&list,&cmd) == VK_SUCCESS,"allocate commands");
    if (data.timing) {
      VkQueryPoolCreateInfo info = {VK_STRUCTURE_TYPE_QUERY_POOL_CREATE_INFO};
      info.queryType = VK_QUERY_TYPE_TIMESTAMP;
      info.queryCount = 3;
      require(vk.vkCreateQueryPool(dev,&info,nullptr,&timer) == VK_SUCCESS,"ray query timer");
    }
  }

  void record(Scene& scene) {
    VkCommandBufferBeginInfo begin = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
    require(vk.vkBeginCommandBuffer(cmd,&begin) == VK_SUCCESS, "begin compute");
    auto handoff = [&](bool release) {
      const auto item = transfer(shared,vk.family,release);
      VkDependencyInfo dep = {VK_STRUCTURE_TYPE_DEPENDENCY_INFO};
      dep.bufferMemoryBarrierCount = 1;
      dep.pBufferMemoryBarriers = &item;
      vk.vkCmdPipelineBarrier2(cmd,&dep);
    };
    handoff(false);
    scene.record(cmd,timer);
    handoff(true);
    require(vk.vkEndCommandBuffer(cmd) == VK_SUCCESS, "end compute");
  }

  bool wait(uint64_t value) {
    VkSemaphoreWaitInfo wait = {VK_STRUCTURE_TYPE_SEMAPHORE_WAIT_INFO};
    wait.semaphoreCount = 1;
    wait.pSemaphores = &timeline;
    wait.pValues = &value;
    auto result = vk.vkWaitSemaphores(dev,&wait,100000000ull);
    require(result == VK_SUCCESS || result == VK_TIMEOUT, "compute timeline unavailable");
    return result == VK_SUCCESS;
  }

  void run(Packet& data, HANDLE parent) {
    Scene scene(vk,data.view,shared);
    scene.init();
    record(scene);
    InterlockedExchange(&data.ready,1);
    for (uint64_t odd=1;;odd+=2) {
      do {
        if (data.finished || WaitForSingleObject(parent,0) != WAIT_TIMEOUT) return;
      } while (!wait(odd));
      uint64_t even = odd+1;
      VkTimelineSemaphoreSubmitInfo counts = {VK_STRUCTURE_TYPE_TIMELINE_SEMAPHORE_SUBMIT_INFO};
      counts.waitSemaphoreValueCount = counts.signalSemaphoreValueCount = 1;
      counts.pWaitSemaphoreValues = &odd;
      counts.pSignalSemaphoreValues = &even;
      VkPipelineStageFlags start = VK_PIPELINE_STAGE_ALL_COMMANDS_BIT;
      VkSubmitInfo submit = {VK_STRUCTURE_TYPE_SUBMIT_INFO};
      submit.pNext = &counts;
      submit.waitSemaphoreCount = submit.signalSemaphoreCount = 1;
      submit.pWaitSemaphores = submit.pSignalSemaphores = &timeline;
      submit.pWaitDstStageMask = &start;
      submit.commandBufferCount = 1;
      submit.pCommandBuffers = &cmd;
      require(vk.vkQueueSubmit(vk.queue,1,&submit,VK_NULL_HANDLE) == VK_SUCCESS, "submit compute work");
      // Reuse this command buffer only after this dispatch retires.
      while (!wait(even)) {}
      if (timer) {
        uint64_t t[3]{};
        require(vk.vkGetQueryPoolResults(dev,timer,0,3,sizeof(t),t,sizeof(t[0]),VK_QUERY_RESULT_64_BIT) == VK_SUCCESS &&
                t[0] <= t[1] && t[1] <= t[2], "missing compute times");
        data.meshMs = float((t[1]-t[0])*double(vk.timestamp)*1.e-6);
        data.queryMs = float((t[2]-t[1])*double(vk.timestamp)*1.e-6);
        InterlockedExchange(&data.sample,LONG(even/2));
      }
    }
  }
  ~Worker() {
    if (commands) vk.vkDestroyCommandPool(dev,commands,nullptr);
    if (timer) vk.vkDestroyQueryPool(dev,timer,nullptr);
    if (timeline) vk.vkDestroySemaphore(dev,timeline,nullptr);
    if (shared) vk.vkDestroyBuffer(dev,shared,nullptr);
    if (allocation) vk.vkFreeMemory(dev,allocation,nullptr);
  }
};
} // namespace opennv_light

int wmain(int argc, wchar_t** argv) {
  using namespace opennv_light;
  if (argc != 6 || std::wstring(argv[1]) != L"--gpu-bridge") return 2;
  auto handle = [](const wchar_t* text) {
    wchar_t* end = nullptr;
    auto n = wcstoull(text,&end,10);
    if (!n || n > UINT32_MAX || *end) return HANDLE(nullptr);
    return reinterpret_cast<HANDLE>(UINT_PTR(n));
  };
  Handle mapping(handle(argv[2])), gpu(handle(argv[3])), fence(handle(argv[4])), parent(handle(argv[5]));
  if (!mapping.valid() || !gpu.valid() || !fence.valid() || !parent.valid()) return 3;
  auto* data = static_cast<Packet*>(MapViewOfFile(mapping.value,FILE_MAP_ALL_ACCESS,0,0,sizeof(Packet)));
  if (!data) return 4;
  int result = 0;
  try {
    require(data->revision == version && data->view.valid() && data->timing <= 1, "invalid worker protocol");
    Api vk;
    vk.init(*data);
    Worker task(vk);
    task.init(*data,gpu.value,fence.value);
    task.run(*data,parent.value);
  } catch (const std::exception& error) {
    snprintf(data->status,sizeof(data->status),"%s",error.what());
    InterlockedExchange(&data->ready,-1);
    result = 5;
  }
  UnmapViewOfFile(data);
  return result;
}
