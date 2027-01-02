#pragma once

#include "opennv_gpu.hpp"
#include "opennv_triangle_spv.hpp"
#include "opennv_steady_spv.hpp"
#include "opennv_crisp_spv.hpp"

namespace dxvk::flat_light {
// How far each picture is moved, in pixels: eight spots spread evenly over one pixel, over and over.
struct Nudge {
  float x = 0, y = 0;
  static Nudge at(uint32_t turn) {
    auto halton = [](uint32_t i, uint32_t base) {
      float f = 1, r = 0;
      for (; i; i /= base) { f /= float(base); r += f*float(i%base); }
      return r;
    };
    return {halton(turn%8+1,2)-.5f,halton(turn%8+1,3)-.5f};
  }
};

// Lays the last pictures of a place on top of each other. See steady.frag and crisp.frag.
struct Steady {
  struct Past {
    float across[4], down[4], away[4];
    int32_t width, height;
    Nudge aside;
    float nearest, farthest;
    int32_t bits;
    float trust;
    int32_t downsample;
  };
  static_assert(sizeof(Past) == 84);

  const Api& vk;
  const VkExtent2D size;
  Canvas kept[2];            // the one of last time and the one of now, in turns
  VkSampler soft = VK_NULL_HANDLE;
  VkDescriptorSetLayout bindings = VK_NULL_HANDLE;
  VkPipelineLayout layout = VK_NULL_HANDLE;
  VkDescriptorPool pool = VK_NULL_HANDLE;
  VkDescriptorSet sets[4] = {};      // for steadying into each of the two, then for showing each
  VkPipeline lay = VK_NULL_HANDLE, show = VK_NULL_HANDLE;
  uint32_t turn = 0;
  int32_t downsample = 1;
  Eye last{};
  static constexpr VkFormat Kept = VK_FORMAT_R16G16B16A16_SFLOAT;

  Steady(const Api& api, VkExtent2D extent) : vk(api), size(extent) {}
  Steady(const Steady&) = delete;

  void init(const VkPhysicalDeviceMemoryProperties& memory, VkFormat format, VkBuffer shared, const View& view, VkImageView picture) {
    downsample = view.step;
    for (auto& k : kept) k.create(vk,memory,Kept,size,VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT|VK_IMAGE_USAGE_SAMPLED_BIT);
    VkSamplerCreateInfo sampler = {VK_STRUCTURE_TYPE_SAMPLER_CREATE_INFO};
    sampler.magFilter = sampler.minFilter = VK_FILTER_LINEAR;
    sampler.addressModeU = sampler.addressModeV = sampler.addressModeW = VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_EDGE;
    require(vk.fn->vkCreateSampler(vk.dev,&sampler,nullptr,&soft) == VK_SUCCESS,"steady sampler");
    const VkDescriptorType kinds[] = {VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE,VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER,
                                      VK_DESCRIPTOR_TYPE_STORAGE_BUFFER};
    VkDescriptorSetLayoutBinding entries[4] = {};
    VkDescriptorPoolSize sizes[4] = {};
    for (uint32_t i=0; i<4; ++i) {
      entries[i] = {i,kinds[i],1,VK_SHADER_STAGE_FRAGMENT_BIT,nullptr};
      sizes[i] = {kinds[i],uint32_t(std::size(sets))};
    }
    VkDescriptorSetLayoutCreateInfo desc = {VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO};
    desc.bindingCount = 4;
    desc.pBindings = entries;
    require(vk.fn->vkCreateDescriptorSetLayout(vk.dev,&desc,nullptr,&bindings) == VK_SUCCESS,"steady descriptor layout");
    const VkPushConstantRange range = {VK_SHADER_STAGE_FRAGMENT_BIT,0,sizeof(Past)};
    VkPipelineLayoutCreateInfo pipeline = {VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};
    pipeline.setLayoutCount = 1;
    pipeline.pSetLayouts = &bindings;
    pipeline.pushConstantRangeCount = 1;
    pipeline.pPushConstantRanges = &range;
    require(vk.fn->vkCreatePipelineLayout(vk.dev,&pipeline,nullptr,&layout) == VK_SUCCESS,"steady pipeline layout");
    VkDescriptorPoolCreateInfo bank = {VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};
    bank.maxSets = uint32_t(std::size(sets));
    bank.poolSizeCount = 4;
    bank.pPoolSizes = sizes;
    require(vk.fn->vkCreateDescriptorPool(vk.dev,&bank,nullptr,&pool) == VK_SUCCESS,"steady descriptors");
    const VkDescriptorSetLayout each[] = {bindings,bindings,bindings,bindings};
    VkDescriptorSetAllocateInfo allocation = {VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};
    allocation.descriptorPool = pool;
    allocation.descriptorSetCount = bank.maxSets;
    allocation.pSetLayouts = each;
    require(vk.fn->vkAllocateDescriptorSets(vk.dev,&allocation,sets) == VK_SUCCESS,"steady sets");
    const VkDescriptorBufferInfo deep = {shared,0,view.pixels()}, light = {shared,view.offset(),view.probes()};
    for (uint32_t i=0; i<bank.maxSets; ++i) {
      const VkDescriptorImageInfo fresh = {VK_NULL_HANDLE,i < 2 ? picture : kept[i-2].view,VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL};
      const VkDescriptorImageInfo old = {soft,kept[1-i%2].view,VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL};
      VkWriteDescriptorSet writes[4] = {};
      for (uint32_t k=0; k<4; ++k) {
        writes[k].sType = VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET;
        writes[k].dstSet = sets[i];
        writes[k].dstBinding = k;
        writes[k].descriptorCount = 1;
        writes[k].descriptorType = kinds[k];
      }
      writes[0].pBufferInfo = &deep;
      writes[1].pImageInfo = &fresh;
      writes[2].pImageInfo = &old;
      writes[3].pBufferInfo = &light;
      vk.fn->vkUpdateDescriptorSets(vk.dev,4,writes,0,nullptr);
    }
    Shader corners(vk,VK_SHADER_STAGE_VERTEX_BIT,openNvTriangle);
    Shader steadied(vk,VK_SHADER_STAGE_FRAGMENT_BIT,openNvSteady), crisp(vk,VK_SHADER_STAGE_FRAGMENT_BIT,openNvCrisp);
    VkPipelineColorBlendAttachmentState colours = {}, everything = {};
    colours.colorWriteMask = VK_COLOR_COMPONENT_R_BIT | VK_COLOR_COMPONENT_G_BIT | VK_COLOR_COMPONENT_B_BIT;   // the game keeps its own things in alpha
    everything.colorWriteMask = colours.colorWriteMask | VK_COLOR_COMPONENT_A_BIT;
    lay = painter(vk,size,corners,steadied,layout,{Kept},{everything});
    show = painter(vk,size,corners,crisp,layout,{format},{colours});
  }

  ~Steady() {
    for (auto p : {lay,show}) if (p) vk.fn->vkDestroyPipeline(vk.dev,p,nullptr);
    if (pool) vk.fn->vkDestroyDescriptorPool(vk.dev,pool,nullptr);
    if (layout) vk.fn->vkDestroyPipelineLayout(vk.dev,layout,nullptr);
    if (bindings) vk.fn->vkDestroyDescriptorSetLayout(vk.dev,bindings,nullptr);
    if (soft) vk.fn->vkDestroySampler(vk.dev,soft,nullptr);
    for (auto& k : kept) k.destroy(vk);
  }

  // The eye here looks straight ahead, without the nudge.
  Past past(const Eye& eye, Nudge aside, int32_t bits) const {
    Past p{{},{},{},int32_t(size.width),int32_t(size.height),aside,eye.nearest,eye.farthest,bits,0,downsample};
    if (!turn || last.where != eye.where) return p;
    // Where a pixel looks is corner + u*side + v*fall, all times its distance.
    float corner[3], side[3], fall[3], moved[3], across[3], down[3], gone = 0;
    for (int i=0; i<3; ++i) {
      corner[i] = eye.forward[i]+eye.right[i]*eye.left+eye.up[i]*eye.top;
      side[i] = eye.right[i]*eye.width;
      fall[i] = -eye.up[i]*eye.height;
      moved[i] = eye.origin[i]-last.origin[i];
      gone += moved[i]*moved[i];
      across[i] = (last.right[i]-last.left*last.forward[i])/last.width;
      down[i] = (last.top*last.forward[i]-last.up[i])/last.height;
    }
    if (gone > 1000.f*1000.f) return p;
    auto row = [&](float (&out)[4], const float (&axis)[3]) {
      const float* parts[] = {corner,side,fall,moved};
      for (int k=0; k<4; ++k) out[k] = axis[0]*parts[k][0]+axis[1]*parts[k][1]+axis[2]*parts[k][2];
    };
    row(p.across,across);
    row(p.down,down);
    row(p.away,last.forward);
    p.trust = 1;
    return p;
  }

  // The picture without this pass must be ready to be read, and the target to be painted on.
  void record(VkCommandBuffer cmd, VkImageView target, const Eye& eye, Nudge aside, int32_t bits) {
    const uint32_t mine = turn%2;
    const Past p = past(eye,aside,bits);
    constexpr auto reads = VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL, paints = VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL;
    if (!turn) turned(cmd,kept[1-mine].image,VK_IMAGE_LAYOUT_UNDEFINED,reads);
    turned(cmd,kept[mine].image,VK_IMAGE_LAYOUT_UNDEFINED,paints);
    vk.fn->vkCmdPushConstants(cmd,layout,VK_SHADER_STAGE_FRAGMENT_BIT,0,sizeof(p),&p);
    cover(cmd,lay,sets[mine],kept[mine].view);
    turned(cmd,kept[mine].image,paints,reads);
    cover(cmd,show,sets[2+mine],target);
    last = eye;
    ++turn;
  }

private:
  void cover(VkCommandBuffer cmd, VkPipeline pipeline, VkDescriptorSet set, VkImageView target) const {
    VkRenderingAttachmentInfo output = {VK_STRUCTURE_TYPE_RENDERING_ATTACHMENT_INFO};
    output.imageView = target;
    output.imageLayout = VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL;
    output.loadOp = VK_ATTACHMENT_LOAD_OP_LOAD;
    output.storeOp = VK_ATTACHMENT_STORE_OP_STORE;
    VkRenderingInfo rendering = {VK_STRUCTURE_TYPE_RENDERING_INFO};
    rendering.renderArea = {{0,0},size};
    rendering.layerCount = 1;
    rendering.colorAttachmentCount = 1;
    rendering.pColorAttachments = &output;
    vk.fn->vkCmdBeginRendering(cmd,&rendering);
    vk.fn->vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_GRAPHICS,pipeline);
    vk.fn->vkCmdBindDescriptorSets(cmd,VK_PIPELINE_BIND_POINT_GRAPHICS,layout,0,1,&set,0,nullptr);
    vk.fn->vkCmdDraw(cmd,3,1,0,0);
    vk.fn->vkCmdEndRendering(cmd);
  }

  void turned(VkCommandBuffer cmd, VkImage image, VkImageLayout from, VkImageLayout to) const {
    VkImageMemoryBarrier2 b = {VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER_2};
    b.image = image;
    b.subresourceRange = Canvas::all;
    b.oldLayout = from;
    b.newLayout = to;
    b.srcStageMask = b.dstStageMask = VK_PIPELINE_STAGE_2_FRAGMENT_SHADER_BIT | VK_PIPELINE_STAGE_2_COLOR_ATTACHMENT_OUTPUT_BIT;
    b.srcAccessMask = VK_ACCESS_2_COLOR_ATTACHMENT_WRITE_BIT;
    b.dstAccessMask = VK_ACCESS_2_SHADER_SAMPLED_READ_BIT | VK_ACCESS_2_COLOR_ATTACHMENT_WRITE_BIT;
    b.srcQueueFamilyIndex = b.dstQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED;
    VkDependencyInfo dep = {VK_STRUCTURE_TYPE_DEPENDENCY_INFO};
    dep.imageMemoryBarrierCount = 1;
    dep.pImageMemoryBarriers = &b;
    vk.fn->vkCmdPipelineBarrier2(cmd,&dep);
  }
};
} // namespace dxvk::flat_light
