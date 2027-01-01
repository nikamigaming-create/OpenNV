#pragma once

#include <vector>
#include "opennv_exchange.hpp"

namespace dxvk::flat_light {
using namespace opennv_light;

struct Api {
  Rc<vk::DeviceFn> fn;
  VkDevice dev;
  uint32_t family;
  float timestamp;
  explicit Api(const Rc<DxvkDevice>& device)
  : fn(device->vkd()), dev(fn->device()), family(device->queues().graphics.queueFamily),
    timestamp(0) {}
};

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

// A picture of our own on the card.
struct Canvas {
  VkImage image = VK_NULL_HANDLE;
  VkDeviceMemory store = VK_NULL_HANDLE;
  VkImageView view = VK_NULL_HANDLE;
  static constexpr VkImageSubresourceRange all = {VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,1};

  void create(const Api& vk, const VkPhysicalDeviceMemoryProperties& memory, VkFormat format, VkExtent2D size, VkImageUsageFlags usage) {
    VkImageCreateInfo desc = {VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO};
    desc.imageType = VK_IMAGE_TYPE_2D;
    desc.format = format;
    desc.extent = {size.width,size.height,1};
    desc.mipLevels = desc.arrayLayers = 1;
    desc.samples = VK_SAMPLE_COUNT_1_BIT;
    desc.usage = usage;
    require(vk.fn->vkCreateImage(vk.dev,&desc,nullptr,&image) == VK_SUCCESS,"picture copy");
    VkMemoryRequirements req;
    vk.fn->vkGetImageMemoryRequirements(vk.dev,image,&req);
    VkMemoryAllocateInfo alloc = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
    alloc.allocationSize = req.size;
    while (alloc.memoryTypeIndex < memory.memoryTypeCount && !((req.memoryTypeBits & (1u<<alloc.memoryTypeIndex)) &&
           (memory.memoryTypes[alloc.memoryTypeIndex].propertyFlags & VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT))) ++alloc.memoryTypeIndex;
    require(alloc.memoryTypeIndex < memory.memoryTypeCount
            && vk.fn->vkAllocateMemory(vk.dev,&alloc,nullptr,&store) == VK_SUCCESS
            && vk.fn->vkBindImageMemory(vk.dev,image,store,0) == VK_SUCCESS,"picture copy memory");
    VkImageViewCreateInfo info = {VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO};
    info.image = image;
    info.viewType = VK_IMAGE_VIEW_TYPE_2D;
    info.format = format;
    info.subresourceRange = all;
    require(vk.fn->vkCreateImageView(vk.dev,&info,nullptr,&view) == VK_SUCCESS,"picture copy view");
  }

  void destroy(const Api& vk) {
    if (view) vk.fn->vkDestroyImageView(vk.dev,view,nullptr);
    if (image) vk.fn->vkDestroyImage(vk.dev,image,nullptr);
    if (store) vk.fn->vkFreeMemory(vk.dev,store,nullptr);
  }
};

// A pass that paints over the whole picture, or puts spots on it.
inline VkPipeline painter(const Api& vk, VkExtent2D size, const Shader& corners, const Shader& paint, VkPipelineLayout layout,
                          const std::vector<VkFormat>& targets, const std::vector<VkPipelineColorBlendAttachmentState>& blends) {
  const VkPipelineShaderStageCreateInfo stages[] = {corners.stage,paint.stage};
  VkPipelineRenderingCreateInfo formats = { VK_STRUCTURE_TYPE_PIPELINE_RENDERING_CREATE_INFO };
  formats.colorAttachmentCount = uint32_t(targets.size());
  formats.pColorAttachmentFormats = targets.data();
  VkPipelineVertexInputStateCreateInfo input = { VK_STRUCTURE_TYPE_PIPELINE_VERTEX_INPUT_STATE_CREATE_INFO };
  VkPipelineInputAssemblyStateCreateInfo tri = { VK_STRUCTURE_TYPE_PIPELINE_INPUT_ASSEMBLY_STATE_CREATE_INFO };
  tri.topology = VK_PRIMITIVE_TOPOLOGY_TRIANGLE_LIST;
  const VkViewport viewport = {0.f, 0.f, float(size.width), float(size.height), 0.f, 1.f};
  const VkRect2D scissor = {{0,0},size};
  VkPipelineViewportStateCreateInfo view = { VK_STRUCTURE_TYPE_PIPELINE_VIEWPORT_STATE_CREATE_INFO };
  view.viewportCount = view.scissorCount = 1;
  view.pViewports = &viewport;
  view.pScissors = &scissor;
  VkPipelineRasterizationStateCreateInfo raster = { VK_STRUCTURE_TYPE_PIPELINE_RASTERIZATION_STATE_CREATE_INFO };
  raster.lineWidth = 1.f;
  raster.polygonMode = VK_POLYGON_MODE_FILL;
  VkPipelineMultisampleStateCreateInfo samples = { VK_STRUCTURE_TYPE_PIPELINE_MULTISAMPLE_STATE_CREATE_INFO };
  samples.rasterizationSamples = VK_SAMPLE_COUNT_1_BIT;
  VkPipelineColorBlendStateCreateInfo colour = { VK_STRUCTURE_TYPE_PIPELINE_COLOR_BLEND_STATE_CREATE_INFO };
  colour.attachmentCount = uint32_t(blends.size());
  colour.pAttachments = blends.data();
  VkGraphicsPipelineCreateInfo info = { VK_STRUCTURE_TYPE_GRAPHICS_PIPELINE_CREATE_INFO };
  info.pNext = &formats;
  info.stageCount = 2;
  info.pStages = stages;
  info.pVertexInputState = &input;
  info.pInputAssemblyState = &tri;
  info.pViewportState = &view;
  info.pRasterizationState = &raster;
  info.pMultisampleState = &samples;
  info.pColorBlendState = &colour;
  info.layout = layout;
  VkPipeline made = VK_NULL_HANDLE;
  require(vk.fn->vkCreateGraphicsPipelines(vk.dev,VK_NULL_HANDLE,1,&info,nullptr,&made) == VK_SUCCESS,"lighting blend pipeline");
  return made;
}
} // namespace dxvk::flat_light
