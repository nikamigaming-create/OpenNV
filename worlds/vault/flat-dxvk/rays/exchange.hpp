#pragma once
#include <cstdint>
#include <stdexcept>

// Only metadata goes through host memory. Depth and occlusion stay in a
// dedicated GPU allocation shared by the same physical adapter on both sides.
namespace opennv_light {
inline void require(bool ok, const char* text) {
  if (!ok) throw std::runtime_error(text);
}

constexpr auto gpuHandle = VK_EXTERNAL_MEMORY_HANDLE_TYPE_OPAQUE_WIN32_BIT;
constexpr auto fenceHandle = VK_EXTERNAL_SEMAPHORE_HANDLE_TYPE_OPAQUE_WIN32_BIT;
constexpr uint32_t version = 1;
constexpr uint32_t divide(uint32_t n, uint32_t d) { return (n+d-1)/d; }

struct View {
  int32_t w, h, spacing, step, bits;
  float slope, strength;
  int32_t mode;
  VkDeviceSize pixels() const { return uint64_t(w)*h*4; }
  VkDeviceSize probes() const { return uint64_t(divide(w,step))*divide(h,step)*8; }
  VkDeviceSize offset() const { return (pixels() + 4095) & ~4095ull; }
  VkDeviceSize bytes() const { return offset() + probes(); }
  bool valid() const {
    return w >= 320 && h >= 180 && w <= 4096 && h <= 4096 && int64_t(w)*h <= 4096*2304
        && (bits == 24 || bits == 32) && spacing >= 4 && spacing <= 16 && step >= 2 && step <= 16
        && slope > 0 && slope < 4 && strength >= 0 && strength <= 1.5f && mode >= 0 && mode <= 1;
  }
};

struct alignas(8) Packet {
  uint32_t revision;
  uint32_t type;
  uint64_t allocation;
  uint8_t device[VK_UUID_SIZE], driver[VK_UUID_SIZE];
  View view;
  uint32_t timing;
  volatile LONG ready;
  volatile LONG finished;
  volatile LONG sample;
  float meshMs, queryMs;
  char status[160];
};
static_assert(sizeof(View) == 32 && sizeof(Packet) == 264 && offsetof(Packet,view) == 48);

struct Handle {
  HANDLE value = nullptr;
  Handle() = default;
  explicit Handle(HANDLE h) : value(h) {}
  Handle(const Handle&) = delete;
  Handle& operator=(const Handle&) = delete;
  ~Handle() { if (valid()) CloseHandle(value); }
  bool valid() const { return value && value != INVALID_HANDLE_VALUE; }
};

inline VkBufferCreateInfo sharedBuffer(const View& view, const VkExternalMemoryBufferCreateInfo& spec) {
  VkBufferCreateInfo desc = { VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO };
  desc.pNext = &spec;
  desc.size = view.bytes();
  desc.usage = VK_BUFFER_USAGE_STORAGE_BUFFER_BIT | VK_BUFFER_USAGE_TRANSFER_DST_BIT;
  return desc;
}

inline VkBufferMemoryBarrier2 transfer(VkBuffer buffer, uint32_t queue, bool release) {
  VkBufferMemoryBarrier2 item = { VK_STRUCTURE_TYPE_BUFFER_MEMORY_BARRIER_2 };
  item.srcQueueFamilyIndex = release ? queue : VK_QUEUE_FAMILY_EXTERNAL;
  item.dstQueueFamilyIndex = release ? VK_QUEUE_FAMILY_EXTERNAL : queue;
  item.buffer = buffer;
  item.size = VK_WHOLE_SIZE;
  if (release) {
    item.srcStageMask = VK_PIPELINE_STAGE_2_ALL_COMMANDS_BIT;
    item.srcAccessMask = VK_ACCESS_2_MEMORY_READ_BIT | VK_ACCESS_2_MEMORY_WRITE_BIT;
  } else {
    item.dstStageMask = VK_PIPELINE_STAGE_2_ALL_COMMANDS_BIT;
    item.dstAccessMask = VK_ACCESS_2_MEMORY_READ_BIT | VK_ACCESS_2_MEMORY_WRITE_BIT;
  }
  return item;
}
} // namespace opennv_light
