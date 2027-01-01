#pragma once
#include <cstdint>
#include <stdexcept>

// Only descriptions go through host memory. Depth, shade and mesh data stay in
// dedicated GPU allocations shared by the same physical adapter on both sides.
namespace opennv_light {
inline void require(bool ok, const char* text) {
  if (!ok) throw std::runtime_error(text);
}

constexpr auto gpuHandle = VK_EXTERNAL_MEMORY_HANDLE_TYPE_OPAQUE_WIN32_BIT;
constexpr auto fenceHandle = VK_EXTERNAL_SEMAPHORE_HANDLE_TYPE_OPAQUE_WIN32_BIT;
constexpr uint32_t version = 11;
constexpr uint32_t divide(uint32_t n, uint32_t d) { return (n+d-1)/d; }

// The first two know only the depth picture. The others trace the game's own
// meshes, and Agreement paints where those meshes and the picture differ.
// Light adds what other surfaces cast back.
enum Mode : int32_t { Off = -1, Contact, ContactView, Shadows, ShadowView, Agreement, Light, LightView };

// Bits of dust that can be in view at once: 32 by 32 by 16 around the camera.
constexpr uint32_t maxSpecks = 16384;

struct View {
  int32_t w, h, spacing, step, bits;
  float slope, strength;
  int32_t mode;   // see Mode
  VkDeviceSize pixels() const { return uint64_t(w)*h*4; }
  VkDeviceSize probes() const { return uint64_t(divide(w,step))*divide(h,step)*(world() ? 28 : 8); }
  VkDeviceSize offset() const { return (pixels() + 4095) & ~4095ull; }
  VkDeviceSize dust() const { return (offset()+probes()+4095) & ~4095ull; }
  VkDeviceSize bytes() const { return mode >= Light ? dust()+maxSpecks*16ull : offset()+probes(); }
  bool world() const { return mode >= Shadows; }
  bool valid() const {
    return w >= 320 && h >= 180 && w <= 4096 && h <= 4096 && int64_t(w)*h <= 4096*2304
        && (bits == 24 || bits == 32) && spacing >= 4 && spacing <= 16 && step >= 2 && step <= 16
        && slope > 0 && slope < 4 && strength >= 0 && strength <= 1.5f && mode >= Contact && mode <= LightView;
  }
};

// The world the rays see. Places are relative to the camera, along the game's
// own axes. Both processes and the shaders share these layouts.
constexpr uint32_t maxObjects = 24576, maxUploads = 128, maxPieces = 4096, maxRetired = 1024, maxLamps = 192, maxGhosts = 16, maxBones = 8192, Rigid = UINT32_MAX;
constexpr uint32_t maxCards = 256, NoTone = 0xffffff;
constexpr VkDeviceSize mailBytes = 16ull << 20;

struct Eye {
  float origin[3];     uint32_t indoors;
  float forward[3];    float nearest;
  float right[3];      float farthest;
  float up[3];         float left;
  float ambient[3];    float width;
  float sunColour[3];  float top;
  float sun[3];        float height;
  uint32_t lamps, objects;
  float reach, flashlight;
  float seconds, air;           // for the drift of the dust, and how much of it there is
  uint32_t memory, where;       // how many looks a kept light is worth at most, and which room or land this is
  float torch[3];               // where the flashlight is; it points along the view
  uint32_t frame;
  float ghost[maxGhosts][4];    // middle and reach of each creature that the game draws nearly unseen
  uint32_t ghosts, spare;
  float aside[2];               // how far this picture was drawn aside, in pixels
};

struct Lamp {
  float place[3], radius;
  float colour[3], own;         // own: 1 is the glow around the player, -1 a lamp of a glowing bed
};

// Offsets are bytes into this frame's mail. Without pieces the indices are a
// triangle list. Each piece is one strip.
struct Upload {
  uint32_t slot, vertices, vertexOffset, stride;
  uint32_t indexOffset, triangles, firstPiece, pieces;
  // Only for bodies: where one vertex keeps its bone shares and bone numbers.
  uint32_t weights = Rigid, shares = 0, palette = 0;
  // Only for cut-out surfaces: the picture with the holes, where a vertex
  // keeps its place in it, and the least cover that still stops light.
  uint32_t card = Rigid, corner = 0, limit = 0, spare[2] = {};
};
// One picture as the game compressed it: BC1, BC2 or BC3.
struct Card { uint32_t slot, offset, bytes, wide, tall, kind; };
struct Piece { uint32_t first, count; };

struct Object {
  uint32_t slot, flags;        // kind of surface, and above it the slot of its colour
  uint32_t firstBone, bones;   // a body stands where its bones do. Without bones the first number says which thing this is
  float place[12];
};

struct World {
  Eye eye;
  Lamp lamp[maxLamps];
  uint32_t uploads, pieces, retired, objects, mail, bones, cards;
  Upload upload[maxUploads];
  Piece piece[maxPieces];
  uint32_t retire[maxRetired];
  Card card[maxCards];
  Object object[maxObjects];
  float bone[maxBones][12];
};
static_assert(sizeof(Eye) == 432 && sizeof(Lamp) == 32 && sizeof(Upload) == 64 && sizeof(Object) == 64);

struct alignas(8) Packet {
  uint32_t revision;
  uint32_t type;
  uint64_t allocation;
  uint8_t device[VK_UUID_SIZE], driver[VK_UUID_SIZE];
  View view;
  uint32_t timing;
  volatile LONG ready;
  volatile LONG finished;
  // The game posts a turn. The worker takes it once its work is queued behind
  // the game's, so neither processor waits for the other's drawing.
  volatile LONG posted, taken;
  volatile LONG sample;
  float meshMs, queryMs;
  // How much of the picture the rays found again, from the last sample.
  uint32_t seen, agreed, meshes, triangles;
  uint32_t mailType;
  uint64_t mailAllocation;
  char status[160];
  World world;
};
static_assert(sizeof(View) == 32 && offsetof(Packet,view) == 48 && sizeof(Packet)%8 == 0);

struct Handle {
  HANDLE value = nullptr;
  Handle() = default;
  explicit Handle(HANDLE h) : value(h) {}
  Handle(const Handle&) = delete;
  Handle& operator=(const Handle&) = delete;
  ~Handle() { if (valid()) CloseHandle(value); }
  bool valid() const { return value && value != INVALID_HANDLE_VALUE; }
};

inline VkBufferCreateInfo mailBuffer(const VkExternalMemoryBufferCreateInfo& spec) {
  VkBufferCreateInfo desc = { VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO };
  desc.pNext = &spec;
  desc.size = mailBytes;
  desc.usage = VK_BUFFER_USAGE_TRANSFER_SRC_BIT | VK_BUFFER_USAGE_TRANSFER_DST_BIT;
  return desc;
}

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
