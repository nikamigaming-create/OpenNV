#pragma once
#include <array>
#include <deque>
#include <map>

// The game's own meshes as the rays see them. Each mesh is built once when it
// arrives. Every frame only the list of places is rebuilt, so moved doors and
// objects are always where the game has them.
namespace opennv_light {
// One large allocation shared by many small structures.
struct Shelf {
  struct Block { Buffer buffer; std::map<VkDeviceSize,VkDeviceSize> gaps; };
  struct Place { uint32_t block = UINT32_MAX; VkDeviceSize offset = 0, bytes = 0; };
  static constexpr VkDeviceSize Size = 64ull << 20, Step = 256, Most = 24;
  std::vector<Block> blocks;
  VkBufferUsageFlags usage;
  explicit Shelf(VkBufferUsageFlags kind) : usage(kind) {}

  Place take(const Api& vk, VkDeviceSize bytes) {
    bytes = (bytes+Step-1)&~(Step-1);
    require(bytes <= Size,"one mesh is too large for the ray scene");
    for (uint32_t i=0; i<=blocks.size(); ++i) {
      if (i == blocks.size()) {
        require(i < Most,"the ray scene is out of graphics memory");
        blocks.emplace_back();
        blocks[i].buffer.allocate(vk,Size,usage);
        blocks[i].gaps[0] = Size;
      }
      auto& gaps = blocks[i].gaps;
      for (auto gap = gaps.begin(); gap != gaps.end(); ++gap) {
        if (gap->second < bytes) continue;
        const Place place{i,gap->first,bytes};
        const auto left = gap->second-bytes;
        gaps.erase(gap);
        if (left) gaps[place.offset+bytes] = left;
        return place;
      }
    }
    return {};
  }

  void give(const Place& place) {
    if (place.block == UINT32_MAX) return;
    auto& gaps = blocks[place.block].gaps;
    auto gap = gaps.emplace(place.offset,place.bytes).first;
    if (auto next = std::next(gap); next != gaps.end() && gap->first+gap->second == next->first) {
      gap->second += next->second;
      gaps.erase(next);
    }
    if (gap != gaps.begin()) {
      auto last = std::prev(gap);
      if (last->first+last->second == gap->first) {
        last->second += gap->second;
        gaps.erase(gap);
      }
    }
  }
};

struct Mesh {
  VkAccelerationStructureKHR handle = VK_NULL_HANDLE;
  VkDeviceAddress address = 0;
  Shelf::Place place;
  uint32_t triangles = 0;
  // A surface with holes keeps where its corners lie in the picture.
  Shelf::Place corners;
  uint32_t card = Rigid, limit = 0;
  // A body keeps its resting vertices and its corners, and is built again
  // from this frame's bones.
  Shelf::Place rest;
  Upload shape{};
  VkDeviceSize room = 0;
  uint64_t bent = 0;            // the turn that last built this body
  VkDeviceAddress flesh = 0, before = 0;      // its corners of that turn, and of the one before if it was there
  bool body() const { return rest.block != UINT32_MAX; }
};

// The holes and the colour of one surface in this frame, as holes.glsl reads them.
struct Cut { VkDeviceAddress corners, blocks, tone; uint32_t wide, tall, kind, limit, toneKind, step; };
static_assert(sizeof(Cut) == 48);

// Where something that moves was in the last picture, beside the camera of that time, as shadow.comp reads it.
// A body bends, so its corners of that time are kept. Anything else only needs its old place.
struct Step {
  float place[12];
  VkDeviceAddress flesh = 0, corners = 0;
  uint32_t wide = 0, spare[3] = {};      // bytes of one corner's number
};
struct Steps {
  static constexpr uint32_t Most = 4096;
  float across[4], down[4], away[4];     // from a place to where the last picture showed it; the last number says how many steps follow
  Step step[Most];
};
static_assert(sizeof(Step) == 80 && sizeof(Steps) == 48+80*Steps::Most);

struct Living {
  static constexpr uint32_t Frames = 3, Moving = 4;    // the last beside the kinds of surface in game.hpp
  static constexpr VkDeviceSize CellBytes = (1ull << 19)*32;       // as in cells.glsl
  bool blank = true;
  static constexpr VkDeviceSize ScratchBytes = 64ull << 20, OrderBytes = 32ull << 20,
    BodyBytes = 32ull << 20;
  static constexpr VkShaderStageFlags stage = VK_SHADER_STAGE_COMPUTE_BIT;
  struct Turn {
    Buffer places, eye, tally, bones, cuts, steps;
    VkDescriptorSet set = VK_NULL_HANDLE;
    std::vector<VkDescriptorSet> skins;   // one for each block of resting bodies
    std::vector<Mesh> gone;       // freed once this turn comes round again
    std::vector<Shelf::Place> goneCards;
  };

  const Api& vk;
  const View view;
  const VkBuffer shared, mail;
  Buffer letters, order, scratch, top, bodies, cuts, glow, haze, spots, cells;
  VkDeviceAddress scratchAt = 0;
  VkAccelerationStructureKHR scene = VK_NULL_HANDLE;
  std::array<Turn,Frames> turns;
  std::vector<Mesh> meshes;
  Shelf shelf{VK_BUFFER_USAGE_ACCELERATION_STRUCTURE_STORAGE_BIT_KHR};
  Shelf resting{VK_BUFFER_USAGE_STORAGE_BUFFER_BIT | VK_BUFFER_USAGE_TRANSFER_DST_BIT
    | VK_BUFFER_USAGE_ACCELERATION_STRUCTURE_BUILD_INPUT_READ_ONLY_BIT_KHR};
  Shelf cutting{VK_BUFFER_USAGE_STORAGE_BUFFER_BIT | VK_BUFFER_USAGE_TRANSFER_DST_BIT};
  struct Held { Shelf::Place place; Card card; };
  std::vector<Held> cards;
  struct Stood { uint32_t who; float place[12]; };
  std::vector<Stood> stood, stands;      // all rigid things of the last picture, and of this one
  Eye last{};
  uint32_t standing = 0;
  uint64_t triangles = 0, now = 0;
  VkDescriptorSetLayout bindings = VK_NULL_HANDLE, stripBindings = VK_NULL_HANDLE, skinBindings = VK_NULL_HANDLE;
  VkPipelineLayout layout = VK_NULL_HANDLE, stripLayout = VK_NULL_HANDLE, skinLayout = VK_NULL_HANDLE;
  VkDescriptorPool pool = VK_NULL_HANDLE;
  VkDescriptorSet stripSet = VK_NULL_HANDLE;
  VkPipeline trace = VK_NULL_HANDLE, bounce = VK_NULL_HANDLE, fog = VK_NULL_HANDLE, shine = VK_NULL_HANDLE, dust = VK_NULL_HANDLE, settle = VK_NULL_HANDLE, unroll = VK_NULL_HANDLE, note = VK_NULL_HANDLE, bend = VK_NULL_HANDLE;

  Living(const Api& api, const View& data, VkBuffer pictures, VkBuffer post)
  : vk(api), view(data), shared(pictures), mail(post) {}

  VkAccelerationStructureGeometryKHR instances(VkDeviceAddress places) const {
    VkAccelerationStructureGeometryKHR g = {VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_GEOMETRY_KHR};
    g.geometryType = VK_GEOMETRY_TYPE_INSTANCES_KHR;
    g.geometry.instances.sType = VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_GEOMETRY_INSTANCES_DATA_KHR;
    g.geometry.instances.data.deviceAddress = places;
    return g;
  }

  static VkAccelerationStructureBuildGeometryInfoKHR plan(VkAccelerationStructureTypeKHR type,
      const VkAccelerationStructureGeometryKHR* geometry, bool lasting) {
    VkAccelerationStructureBuildGeometryInfoKHR info = {VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_BUILD_GEOMETRY_INFO_KHR};
    info.type = type;
    info.mode = VK_BUILD_ACCELERATION_STRUCTURE_MODE_BUILD_KHR;
    info.flags = lasting ? VK_BUILD_ACCELERATION_STRUCTURE_PREFER_FAST_TRACE_BIT_KHR
                         : VK_BUILD_ACCELERATION_STRUCTURE_PREFER_FAST_BUILD_BIT_KHR;
    if (type == VK_ACCELERATION_STRUCTURE_TYPE_BOTTOM_LEVEL_KHR) info.flags |= VK_BUILD_ACCELERATION_STRUCTURE_ALLOW_DATA_ACCESS_KHR;
    info.geometryCount = 1;
    info.pGeometries = geometry;
    return info;
  }

  VkDeviceSize measure(const VkAccelerationStructureBuildGeometryInfoKHR& info, uint32_t count, VkDeviceSize& bytes) const {
    VkAccelerationStructureBuildSizesInfoKHR sizes = {VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_BUILD_SIZES_INFO_KHR};
    vk.sizes(vk.dev,VK_ACCELERATION_STRUCTURE_BUILD_TYPE_DEVICE_KHR,&info,&count,&sizes);
    bytes = sizes.accelerationStructureSize;
    return sizes.buildScratchSize;
  }

  VkAccelerationStructureKHR create(VkBuffer buffer, VkDeviceSize offset, VkDeviceSize bytes, VkAccelerationStructureTypeKHR type) const {
    VkAccelerationStructureCreateInfoKHR ci = {VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_CREATE_INFO_KHR};
    ci.buffer = buffer;
    ci.offset = offset;
    ci.size = bytes;
    ci.type = type;
    VkAccelerationStructureKHR handle = VK_NULL_HANDLE;
    require(vk.create(vk.dev,&ci,nullptr,&handle) == VK_SUCCESS,"ray mesh allocation failed");
    return handle;
  }

  void init() {
    require(maxObjects <= vk.limits.maxInstanceCount,"too few ray instances on this card");
    constexpr auto input = VK_BUFFER_USAGE_ACCELERATION_STRUCTURE_BUILD_INPUT_READ_ONLY_BIT_KHR;
    constexpr auto storage = VK_BUFFER_USAGE_STORAGE_BUFFER_BIT;
    letters.allocate(vk,mailBytes,input | storage | VK_BUFFER_USAGE_TRANSFER_DST_BIT | VK_BUFFER_USAGE_TRANSFER_SRC_BIT);
    order.allocate(vk,OrderBytes,input | storage | VK_BUFFER_USAGE_TRANSFER_SRC_BIT);
    bodies.allocate(vk,2*BodyBytes,input | storage);
    cuts.allocate(vk,maxObjects*sizeof(Cut),storage | VK_BUFFER_USAGE_TRANSFER_DST_BIT);
    haze.allocate(vk,uint64_t(divide(view.w,2*view.step))*divide(view.h,2*view.step)*16,storage);
    spots.allocate(vk,16*32,storage);
    cells.allocate(vk,CellBytes,storage | VK_BUFFER_USAGE_TRANSFER_DST_BIT);
    glow.allocate(vk,uint64_t(divide(view.w,2*view.step))*divide(view.h,2*view.step)*8,storage);
    scratch.allocate(vk,ScratchBytes,storage);
    scratchAt = (scratch.address+vk.alignment-1)&~VkDeviceAddress(vk.alignment-1);
    for (auto& turn : turns) {
      turn.places.allocate(vk,sizeof(VkAccelerationStructureInstanceKHR)*maxObjects,input,true);
      turn.eye.allocate(vk,sizeof(Eye)+sizeof(Lamp)*maxLamps,storage,true);
      turn.tally.allocate(vk,8,storage,true);
      turn.bones.allocate(vk,maxBones*48,storage,true);
      turn.cuts.allocate(vk,cuts.bytes,VK_BUFFER_USAGE_TRANSFER_SRC_BIT,true);
      turn.steps.allocate(vk,sizeof(Steps),storage,true);
      memset(turn.tally.host,0,8);
    }
    const auto geometry = instances(turns[0].places.address);
    VkDeviceSize bytes = 0;
    const auto need = measure(plan(VK_ACCELERATION_STRUCTURE_TYPE_TOP_LEVEL_KHR,&geometry,false),maxObjects,bytes);
    require(need+vk.alignment <= ScratchBytes,"too little room to arrange the ray scene");
    top.allocate(vk,bytes,VK_BUFFER_USAGE_ACCELERATION_STRUCTURE_STORAGE_BIT_KHR);
    scene = create(top.handle,0,bytes,VK_ACCELERATION_STRUCTURE_TYPE_TOP_LEVEL_KHR);
    prepareDescriptors();
    trace = pipeline(openNvShadow,layout);
    if (view.mode >= Light) {
      bounce = pipeline(openNvBounce,layout);
      fog = pipeline(openNvHaze,layout);
      shine = pipeline(openNvSpots,layout);
      dust = pipeline(openNvMotes,layout);
      settle = pipeline(openNvSettle,layout);
    }
    unroll = pipeline(openNvStrips,stripLayout);
    note = pipeline(openNvCorner,stripLayout);
    bend = pipeline(openNvSkin,skinLayout);
  }

  void prepareLayout(uint32_t count, bool scenes, uint32_t constants, VkDescriptorSetLayout& set, VkPipelineLayout& out) {
    VkDescriptorSetLayoutBinding entries[12] = {};
    for (uint32_t i=0; i<count; ++i)
      entries[i] = {i,scenes && i == 2 ? VK_DESCRIPTOR_TYPE_ACCELERATION_STRUCTURE_KHR : VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,1,stage,nullptr};
    VkDescriptorSetLayoutCreateInfo desc = {VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO};
    desc.bindingCount = count;
    desc.pBindings = entries;
    require(vk.vkCreateDescriptorSetLayout(vk.dev,&desc,nullptr,&set) == VK_SUCCESS,"world descriptor layout");
    VkPushConstantRange range = {stage,0,constants};
    VkPipelineLayoutCreateInfo info = {VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};
    info.setLayoutCount = 1;
    info.pSetLayouts = &set;
    info.pushConstantRangeCount = 1;
    info.pPushConstantRanges = &range;
    require(vk.vkCreatePipelineLayout(vk.dev,&info,nullptr,&out) == VK_SUCCESS,"world pipeline layout");
  }

  void prepareDescriptors() {
    prepareLayout(12,true,sizeof(View),bindings,layout);
    prepareLayout(2,false,32,stripBindings,stripLayout);
    prepareLayout(3,false,36,skinBindings,skinLayout);
    VkDescriptorPoolSize sizes[] = {{VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,11*Frames+2+3*Frames*uint32_t(Shelf::Most)},
                                    {VK_DESCRIPTOR_TYPE_ACCELERATION_STRUCTURE_KHR,Frames}};
    VkDescriptorPoolCreateInfo bank = {VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};
    bank.maxSets = Frames+1+Frames*uint32_t(Shelf::Most);
    bank.poolSizeCount = 2;
    bank.pPoolSizes = sizes;
    require(vk.vkCreateDescriptorPool(vk.dev,&bank,nullptr,&pool) == VK_SUCCESS,"world descriptors");
    for (auto& turn : turns) {
      turn.set = set(bindings);
      write(turn.set,0,shared,0,view.pixels());
      write(turn.set,1,turn.eye.handle,0,turn.eye.bytes);
      write(turn.set,3,shared,view.offset(),view.probes());
      write(turn.set,4,turn.tally.handle,0,8);
      write(turn.set,5,cuts.handle,0,cuts.bytes);
      write(turn.set,6,glow.handle,0,glow.bytes);
      write(turn.set,7,haze.handle,0,haze.bytes);
      write(turn.set,9,spots.handle,0,spots.bytes);
      write(turn.set,10,cells.handle,0,cells.bytes);
      write(turn.set,11,turn.steps.handle,0,turn.steps.bytes);
      if (view.mode >= Light) write(turn.set,8,shared,view.dust(),maxSpecks*16ull);
      VkWriteDescriptorSetAccelerationStructureKHR item = {VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET_ACCELERATION_STRUCTURE_KHR};
      item.accelerationStructureCount = 1;
      item.pAccelerationStructures = &scene;
      VkWriteDescriptorSet entry = {VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};
      entry.pNext = &item;
      entry.dstSet = turn.set;
      entry.dstBinding = 2;
      entry.descriptorCount = 1;
      entry.descriptorType = VK_DESCRIPTOR_TYPE_ACCELERATION_STRUCTURE_KHR;
      vk.vkUpdateDescriptorSets(vk.dev,1,&entry,0,nullptr);
    }
    stripSet = set(stripBindings);
    write(stripSet,0,letters.handle,0,letters.bytes);
    write(stripSet,1,order.handle,0,order.bytes);
  }

  VkDescriptorSet set(VkDescriptorSetLayout kind) const {
    VkDescriptorSetAllocateInfo info = {VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};
    info.descriptorPool = pool;
    info.descriptorSetCount = 1;
    info.pSetLayouts = &kind;
    VkDescriptorSet made = VK_NULL_HANDLE;
    require(vk.vkAllocateDescriptorSets(vk.dev,&info,&made) == VK_SUCCESS,"world descriptor set");
    return made;
  }

  void write(VkDescriptorSet target, uint32_t binding, VkBuffer buffer, VkDeviceSize offset, VkDeviceSize bytes) const {
    VkDescriptorBufferInfo info = {buffer,offset,bytes};
    VkWriteDescriptorSet entry = {VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};
    entry.dstSet = target;
    entry.dstBinding = binding;
    entry.descriptorCount = 1;
    entry.descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;
    entry.pBufferInfo = &info;
    vk.vkUpdateDescriptorSets(vk.dev,1,&entry,0,nullptr);
  }

  template<size_t N> VkPipeline pipeline(const uint32_t (&words)[N], VkPipelineLayout kind) const {
    Scene::Shader shader(vk,VK_SHADER_STAGE_COMPUTE_BIT,words);
    VkComputePipelineCreateInfo info = {VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO};
    info.stage = shader.stage;
    info.layout = kind;
    VkPipeline made = VK_NULL_HANDLE;
    require(vk.vkCreateComputePipelines(vk.dev,VK_NULL_HANDLE,1,&info,nullptr,&made) == VK_SUCCESS,"world pipeline");
    return made;
  }

  void release(const Mesh& mesh) {
    if (mesh.handle) vk.destroy(vk.dev,mesh.handle,nullptr);
    shelf.give(mesh.place);
    resting.give(mesh.rest);
    cutting.give(mesh.corners);
  }

  void retire(Turn& turn, uint32_t slot) {
    if (slot >= meshes.size() || !meshes[slot].handle) return;
    turn.gone.push_back(meshes[slot]);
    --standing;
    triangles -= meshes[slot].triangles;
    meshes[slot] = {};
  }

  void barrier(VkCommandBuffer cmd, VkPipelineStageFlags2 from, VkAccessFlags2 source,
               VkPipelineStageFlags2 to, VkAccessFlags2 target) const {
    VkMemoryBarrier2 m = {VK_STRUCTURE_TYPE_MEMORY_BARRIER_2};
    m.srcStageMask = from;
    m.srcAccessMask = source;
    m.dstStageMask = to;
    m.dstAccessMask = target;
    VkDependencyInfo dep = {VK_STRUCTURE_TYPE_DEPENDENCY_INFO};
    dep.memoryBarrierCount = 1;
    dep.pMemoryBarriers = &m;
    vk.vkCmdPipelineBarrier2(cmd,&dep);
  }

  static constexpr auto Build = VK_PIPELINE_STAGE_2_ACCELERATION_STRUCTURE_BUILD_BIT_KHR;
  static constexpr auto Read = VK_ACCESS_2_ACCELERATION_STRUCTURE_READ_BIT_KHR;
  static constexpr auto Write = VK_ACCESS_2_ACCELERATION_STRUCTURE_WRITE_BIT_KHR;
  static constexpr auto Compute = VK_PIPELINE_STAGE_2_COMPUTE_SHADER_BIT;

  // The order buffer holds three 32-bit corners for each triangle of a strip.
  void unrollStrips(VkCommandBuffer cmd, const World& w, std::vector<VkDeviceSize>& starts) const {
    VkDeviceSize used = 0;
    bool any = false;
    for (uint32_t i=0; i<w.uploads; ++i) {
      const auto& item = w.upload[i];
      starts.push_back(used);
      if (!item.pieces) continue;
      require(item.firstPiece <= w.pieces && item.pieces <= w.pieces-item.firstPiece
              && used+item.triangles*12ull <= OrderBytes,"invalid mesh strips");
      if (!any) {
        vk.vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,unroll);
        vk.vkCmdBindDescriptorSets(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,stripLayout,0,1,&stripSet,0,nullptr);
        any = true;
      }
      uint32_t done = 0;
      for (uint32_t k=0; k<item.pieces; ++k) {
        const auto& piece = w.piece[item.firstPiece+k];
        if (piece.count < 3) continue;
        const uint32_t count = piece.count-2;
        require(done+count <= item.triangles && item.indexOffset+2ull*(piece.first+piece.count) <= w.mail,"invalid mesh strip");
        const uint32_t strip[] = {item.indexOffset/2+piece.first,uint32_t(used/4)+3*done,count};
        vk.vkCmdPushConstants(cmd,stripLayout,stage,0,sizeof(strip),strip);
        vk.vkCmdDispatch(cmd,divide(count,64),1,1);
        done += count;
      }
      require(done == item.triangles,"incomplete mesh strips");
      used += item.triangles*12ull;
    }
    if (any) barrier(cmd,Compute,VK_ACCESS_2_SHADER_STORAGE_WRITE_BIT,Compute | Build | VK_PIPELINE_STAGE_2_ALL_TRANSFER_BIT,
                     VK_ACCESS_2_SHADER_READ_BIT | VK_ACCESS_2_TRANSFER_READ_BIT);
  }

  // Keep the pictures that came with this mail.
  void hang(VkCommandBuffer cmd, const World& w, Turn& turn) {
    require(w.cards <= maxCards,"invalid picture list");
    for (uint32_t i=0; i<w.cards; ++i) {
      const auto& card = w.card[i];
      require(card.slot < maxObjects,"invalid picture slot");
      if (card.slot >= cards.size()) cards.resize(card.slot+1);
      auto& held = cards[card.slot];
      if (held.place.block != UINT32_MAX) turn.goneCards.push_back(held.place);
      held = {};
      if (!card.bytes) continue;
      require(card.kind >= 1 && card.kind <= 3 && card.wide && card.tall
              && card.wide <= 8192 && card.tall <= 8192 && card.offset%4 == 0 && uint64_t(card.offset)+card.bytes <= w.mail
              && card.bytes == divide(card.wide,4)*divide(card.tall,4)*(card.kind == 1 ? 8 : 16),"invalid picture");
      held = {cutting.take(vk,card.bytes),card};
      const VkBufferCopy region = {card.offset,held.place.offset,card.bytes};
      vk.vkCmdCopyBuffer(cmd,letters.handle,cutting.blocks[held.place.block].buffer.handle,1,&region);
    }
  }

  // Note where the corners of a surface with holes lie in its picture.
  void pin(VkCommandBuffer cmd, const Upload& item, VkDeviceSize unrolled, Mesh& mesh) {
    require(item.corner%4 == 0 && item.corner+8 <= item.stride,"invalid surface with holes");
    mesh.corners = cutting.take(vk,item.triangles*24ull);
    mesh.card = item.card;
    mesh.limit = item.limit;
    struct { VkDeviceAddress to; uint32_t first, stride, from, triangles, unrolled, spare; } surface = {
      cutting.blocks[mesh.corners.block].buffer.address+mesh.corners.offset,(item.vertexOffset+item.corner)/4,item.stride/4,
      item.pieces ? uint32_t(unrolled/4) : item.indexOffset/2,item.triangles,item.pieces ? 1u : 0u,0};
    static_assert(sizeof(surface) == 32);
    vk.vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,note);
    vk.vkCmdBindDescriptorSets(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,stripLayout,0,1,&stripSet,0,nullptr);
    vk.vkCmdPushConstants(cmd,stripLayout,stage,0,sizeof(surface),&surface);
    vk.vkCmdDispatch(cmd,divide(item.triangles,64),1,1);
  }

  // Keep a body's resting vertices, then its corners.
  void keep(VkCommandBuffer cmd, const Upload& item, VkDeviceSize corners, Mesh& mesh) {
    require(item.weights < item.stride && item.palette < item.stride && item.weights%4 == 0 && item.palette%4 == 0
            && item.shares && item.shares <= 4 && item.weights+4*item.shares <= item.stride,"invalid body");
    const VkDeviceSize flesh = VkDeviceSize(item.vertices)*item.stride;
    require(item.vertexOffset+flesh <= letters.bytes,"invalid body size");
    const VkDeviceSize size = item.pieces ? item.triangles*12ull : item.triangles*6ull;
    mesh.rest = resting.take(vk,flesh+size);
    mesh.shape = item;
    const auto target = resting.blocks[mesh.rest.block].buffer.handle;
    const VkBufferCopy one = {item.vertexOffset,mesh.rest.offset,flesh};
    const VkBufferCopy two = {item.pieces ? corners : VkDeviceSize(item.indexOffset),mesh.rest.offset+flesh,size};
    vk.vkCmdCopyBuffer(cmd,letters.handle,target,1,&one);
    vk.vkCmdCopyBuffer(cmd,item.pieces ? order.handle : letters.handle,target,1,&two);
  }

  VkDescriptorSet skins(Turn& turn, uint32_t block) const {
    while (turn.skins.size() <= block) {
      const auto made = set(skinBindings);
      write(made,0,resting.blocks[turn.skins.size()].buffer.handle,0,Shelf::Size);
      write(made,1,turn.bones.handle,0,turn.bones.bytes);
      write(made,2,bodies.handle,0,bodies.bytes);
      turn.skins.push_back(made);
    }
    return turn.skins[block];
  }

  // Bend every body in view of the lamps, then build it again.
  void move(VkCommandBuffer cmd, const World& w, Turn& turn) {
    require(w.bones <= maxBones && w.objects <= maxObjects,"invalid bones");
    memcpy(turn.bones.host,w.bone,w.bones*48ull);
    std::vector<VkAccelerationStructureGeometryKHR> geometry;
    std::vector<VkAccelerationStructureBuildGeometryInfoKHR> builds;
    std::vector<VkAccelerationStructureBuildRangeInfoKHR> ranges;
    std::vector<const VkAccelerationStructureBuildRangeInfoKHR*> list;
    geometry.reserve(w.objects);
    // The bodies of the last picture stay in the other half.
    const VkDeviceSize half = now%2 ? BodyBytes : 0;
    VkDeviceSize used = 0, room = 0;
    for (uint32_t i=0; i<w.objects; ++i) {
      const auto& item = w.object[i];
      if (!item.bones || item.slot >= meshes.size() || !meshes[item.slot].body()) continue;
      auto& mesh = meshes[item.slot];
      const auto& shape = mesh.shape;
      const VkDeviceSize size = shape.vertices*12ull;
      require(item.firstBone <= w.bones && item.bones <= w.bones-item.firstBone,"invalid bone range");
      if (used+size > BodyBytes || room+mesh.room+vk.alignment > ScratchBytes) break;
      if (builds.empty()) {
        barrier(cmd,VK_PIPELINE_STAGE_2_ALL_TRANSFER_BIT,VK_ACCESS_2_TRANSFER_WRITE_BIT,Compute | Build,VK_ACCESS_2_SHADER_READ_BIT);
        vk.vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,bend);
      }
      const auto from = skins(turn,mesh.rest.block);
      vk.vkCmdBindDescriptorSets(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,skinLayout,0,1,&from,0,nullptr);
      const uint32_t piece[] = {uint32_t(mesh.rest.offset/4),shape.stride/4,shape.weights/4,shape.palette/4,
                                shape.shares,item.firstBone,item.bones,shape.vertices,uint32_t((half+used)/4)};
      vk.vkCmdPushConstants(cmd,skinLayout,stage,0,sizeof(piece),piece);
      vk.vkCmdDispatch(cmd,divide(shape.vertices,64),1,1);
      geometry.push_back(triangle(shape,bodies.address+half+used,12,
        resting.blocks[mesh.rest.block].buffer.address+mesh.rest.offset+VkDeviceSize(shape.vertices)*shape.stride));
      auto info = plan(VK_ACCELERATION_STRUCTURE_TYPE_BOTTOM_LEVEL_KHR,&geometry.back(),false);
      info.dstAccelerationStructure = mesh.handle;
      info.scratchData.deviceAddress = scratchAt+room;
      builds.push_back(info);
      ranges.push_back({shape.triangles,0,0,0});
      mesh.before = mesh.bent+1 == now ? mesh.flesh : 0;
      mesh.flesh = bodies.address+half+used;
      mesh.bent = now;
      used += size;
      room += mesh.room;
    }
    if (builds.empty()) return;
    barrier(cmd,Compute,VK_ACCESS_2_SHADER_STORAGE_WRITE_BIT,Build,VK_ACCESS_2_SHADER_READ_BIT);
    for (const auto& range : ranges) list.push_back(&range);
    vk.build(cmd,uint32_t(builds.size()),builds.data(),list.data());
    barrier(cmd,Build,Read | Write,Build,Read | Write);
  }

  VkAccelerationStructureGeometryKHR triangle(const Upload& item, VkDeviceAddress places, uint32_t stride, VkDeviceAddress corners) const {
    VkAccelerationStructureGeometryKHR g = {VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_GEOMETRY_KHR};
    g.geometryType = VK_GEOMETRY_TYPE_TRIANGLES_KHR;
    g.flags = item.card == Rigid ? VK_GEOMETRY_OPAQUE_BIT_KHR : 0;
    auto& t = g.geometry.triangles;
    t.sType = VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_GEOMETRY_TRIANGLES_DATA_KHR;
    t.vertexFormat = VK_FORMAT_R32G32B32_SFLOAT;
    t.vertexData.deviceAddress = places;
    t.vertexStride = stride;
    t.maxVertex = item.vertices-1;
    t.indexType = item.pieces ? VK_INDEX_TYPE_UINT32 : VK_INDEX_TYPE_UINT16;
    t.indexData.deviceAddress = corners;
    return g;
  }

  void receive(VkCommandBuffer cmd, const World& w, Turn& turn) {
    require(w.uploads <= maxUploads && w.pieces <= maxPieces && w.mail <= mailBytes,"invalid mesh list");
    if (!w.uploads && !w.cards) return;
    VkBufferCopy region = {0,0,w.mail};
    vk.vkCmdCopyBuffer(cmd,mail,letters.handle,1,&region);
    barrier(cmd,VK_PIPELINE_STAGE_2_ALL_TRANSFER_BIT,VK_ACCESS_2_TRANSFER_WRITE_BIT,
            Compute | Build | VK_PIPELINE_STAGE_2_ALL_TRANSFER_BIT,VK_ACCESS_2_SHADER_READ_BIT | VK_ACCESS_2_TRANSFER_READ_BIT);
    hang(cmd,w,turn);
    std::vector<VkDeviceSize> starts;
    unrollStrips(cmd,w,starts);
    std::vector<VkAccelerationStructureGeometryKHR> geometry(w.uploads);
    std::vector<VkAccelerationStructureBuildGeometryInfoKHR> builds;
    std::vector<VkAccelerationStructureBuildRangeInfoKHR> ranges;
    VkDeviceSize room = 0;
    auto flush = [&] {
      if (builds.empty()) return;
      std::vector<const VkAccelerationStructureBuildRangeInfoKHR*> list;
      for (const auto& range : ranges) list.push_back(&range);
      vk.build(cmd,uint32_t(builds.size()),builds.data(),list.data());
      barrier(cmd,Build,Read | Write,Build,Read | Write);
      builds.clear();
      ranges.clear();
      room = 0;
    };
    for (uint32_t i=0; i<w.uploads; ++i) {
      const auto& item = w.upload[i];
      if (!item.vertices) continue;
      require(item.slot < 1u<<20 && item.vertices && item.triangles && item.stride >= 12 && item.stride <= 256 && !(item.stride%4)
              && item.vertexOffset%4 == 0 && item.indexOffset%4 == 0
              && item.vertexOffset+uint64_t(item.vertices-1)*item.stride+12 <= w.mail
              && (item.pieces || item.indexOffset+6ull*item.triangles <= w.mail),"invalid mesh");
      if (item.slot >= meshes.size()) meshes.resize(item.slot+1);
      retire(turn,item.slot);
      const bool body = item.weights != Rigid;
      geometry[i] = triangle(item,letters.address+item.vertexOffset,item.stride,
        item.pieces ? order.address+starts[i] : letters.address+item.indexOffset);
      auto info = plan(VK_ACCELERATION_STRUCTURE_TYPE_BOTTOM_LEVEL_KHR,&geometry[i],!body);
      Mesh mesh;
      VkDeviceSize bytes = 0;
      const auto need = (measure(info,item.triangles,bytes)+vk.alignment-1)&~VkDeviceSize(vk.alignment-1);
      require(need+vk.alignment <= ScratchBytes,"one mesh needs too much room");
      if (room+need+vk.alignment > ScratchBytes) flush();
      mesh.place = shelf.take(vk,bytes);
      mesh.triangles = item.triangles;
      mesh.handle = create(shelf.blocks[mesh.place.block].buffer.handle,mesh.place.offset,bytes,info.type);
      VkAccelerationStructureDeviceAddressInfoKHR ask = {VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_DEVICE_ADDRESS_INFO_KHR};
      ask.accelerationStructure = mesh.handle;
      mesh.address = vk.address(vk.dev,&ask);
      mesh.room = need;
      if (item.card != Rigid) pin(cmd,item,starts[i],mesh);
      if (body) keep(cmd,item,starts[i],mesh);
      else {
        info.dstAccelerationStructure = mesh.handle;
        info.scratchData.deviceAddress = scratchAt+room;
        room += need;
        builds.push_back(info);
        ranges.push_back({item.triangles,0,0,0});
      }
      meshes[item.slot] = mesh;
      ++standing;
      triangles += mesh.triangles;
    }
    flush();
    barrier(cmd,Compute | VK_PIPELINE_STAGE_2_ALL_TRANSFER_BIT,VK_ACCESS_2_SHADER_STORAGE_WRITE_BIT | VK_ACCESS_2_TRANSFER_WRITE_BIT,
            Compute,VK_ACCESS_2_SHADER_READ_BIT);
  }

  VkDeviceAddress at(const Shelf::Place& place) const { return cutting.blocks[place.block].buffer.address+place.offset; }
  const Held* picture(uint32_t slot) const {
    return slot < cards.size() && cards[slot].place.block != UINT32_MAX ? &cards[slot] : nullptr;
  }

  // What the rays find on one surface. False when the picture of its holes never came.
  bool dress(const Mesh& mesh, uint32_t tone, Cut& cut) const {
    cut = {};
    if (const auto* paint = picture(tone)) {
      cut.tone = at(paint->place);
      cut.toneKind = paint->card.kind;
    }
    if (mesh.card == Rigid) return true;
    const auto* held = picture(mesh.card);
    if (!held) return false;
    cut.corners = at(mesh.corners);
    cut.blocks = at(held->place);
    cut.wide = held->card.wide;
    cut.tall = held->card.tall;
    cut.kind = held->card.kind;
    cut.limit = mesh.limit;
    return true;
  }

  // Where the last picture had a place. Its camera is taken without the shift that it was drawn with.
  void look(Steps& steps) const {
    const float pixel = last.width/float(view.w), corner = last.left+last.aside[0]*pixel, upper = last.top-last.aside[1]*pixel;
    for (int i=0; i<3; ++i) {
      steps.across[i] = (last.right[i]-corner*last.forward[i])/last.width;
      steps.down[i] = (upper*last.forward[i]-last.up[i])/last.height;
      steps.away[i] = last.forward[i];
    }
  }

  // Did this thing move since the last picture? The list keeps its order but for a few that came or went.
  bool stepped(const Object& item, const Eye& eye, size_t& next, Step& step) const {
    constexpr size_t Skip = 16;
    for (size_t i=next; i<std::min(next+Skip,stood.size()); ++i) {
      if (stood[i].who != item.firstBone) continue;
      next = i+1;
      const auto& was = stood[i].place;
      float turned = 0, gone = 0;
      for (int k=0; k<12; ++k) {
        const float change = std::abs(item.place[k]-was[k]+(k%4 == 3 ? eye.origin[k/4]-last.origin[k/4] : 0.f));
        (k%4 == 3 ? gone : turned) += change;
      }
      // Far from the middle of the map a place is only good to a hundredth.
      if (gone < .06f && turned < .0003f) return false;
      memcpy(step.place,was,sizeof(was));
      return true;
    }
    return false;
  }

  uint32_t arrange(VkCommandBuffer cmd, const World& w, Turn& turn) {
    require(w.objects <= maxObjects && w.eye.lamps <= maxLamps && w.eye.ghosts <= maxGhosts,"invalid scene list");
    auto* target = static_cast<VkAccelerationStructureInstanceKHR*>(turn.places.host);
    auto* holes = static_cast<Cut*>(turn.cuts.host);
    auto& steps = *static_cast<Steps*>(turn.steps.host);
    const bool follows = now > 1 && last.where == w.eye.where;
    if (follows) look(steps);
    uint32_t count = 0, moving = 0;
    size_t next = 0;
    stands.clear();
    for (uint32_t i=0; i<w.objects; ++i) {
      const auto& item = w.object[i];
      Step step{{1,0,0,0, 0,1,0,0, 0,0,1,0}};
      bool moves = false;
      if (!item.bones) {
        moves = follows && stepped(item,w.eye,next,step);
        Stood& here = stands.emplace_back();
        here.who = item.firstBone;
        memcpy(here.place,item.place,sizeof(here.place));
      }
      if (item.slot >= meshes.size() || !meshes[item.slot].address) continue;
      // A body that found no room this time would stand where it stood before.
      if (meshes[item.slot].body() && meshes[item.slot].bent != now) continue;
      VkAccelerationStructureInstanceKHR entry = {};
      memcpy(&entry.transform,item.place,sizeof(item.place));
      if (!dress(meshes[item.slot],item.flags >> 8,holes[count])) continue;
      if (const auto& mesh = meshes[item.slot]; follows && mesh.body() && mesh.before) {
        moves = true;
        step.flesh = mesh.before;
        step.corners = resting.blocks[mesh.rest.block].buffer.address+mesh.rest.offset+VkDeviceSize(mesh.shape.vertices)*mesh.shape.stride;
        step.wide = mesh.shape.pieces ? 4 : 2;
      }
      moves = moves && moving < Steps::Most;
      if (moves) {
        steps.step[moving] = step;
        holes[count].step = ++moving;
      }
      entry.instanceCustomIndex = count;
      entry.mask = (item.flags & 0xff) | (moves ? Moving : 0);
      entry.flags = VK_GEOMETRY_INSTANCE_TRIANGLE_FACING_CULL_DISABLE_BIT_KHR;
      entry.accelerationStructureReference = meshes[item.slot].address;
      target[count++] = entry;
    }
    steps.away[3] = float(moving);
    std::swap(stood,stands);
    last = w.eye;
    memcpy(turn.eye.host,&w.eye,sizeof(Eye));
    memcpy(static_cast<uint8_t*>(turn.eye.host)+sizeof(Eye),w.lamp,sizeof(w.lamp));
    if (count) {
      const VkBufferCopy region = {0,0,count*sizeof(Cut)};
      vk.vkCmdCopyBuffer(cmd,turn.cuts.handle,cuts.handle,1,&region);
      barrier(cmd,VK_PIPELINE_STAGE_2_ALL_TRANSFER_BIT,VK_ACCESS_2_TRANSFER_WRITE_BIT,Compute,VK_ACCESS_2_SHADER_READ_BIT);
    }
    return count;
  }

  // The last answers of this turn's buffers, read before they are used again.
  void collect(uint32_t which, Packet& data) {
    auto& turn = turns[which];
    for (const auto& mesh : turn.gone) release(mesh);
    turn.gone.clear();
    for (const auto& place : turn.goneCards) cutting.give(place);
    turn.goneCards.clear();
    auto* counts = static_cast<uint32_t*>(turn.tally.host);
    data.seen = counts[0];
    data.agreed = counts[1];
    data.meshes = standing;
    data.triangles = uint32_t(triangles);
    counts[0] = counts[1] = 0;
  }

  void record(VkCommandBuffer cmd, VkQueryPool timer, uint32_t which, const World& w) {
    auto& turn = turns[which];
    ++now;
    auto stamp = [&](uint32_t slot) {
      if (timer) vk.vkCmdWriteTimestamp2(cmd,VK_PIPELINE_STAGE_2_BOTTOM_OF_PIPE_BIT,timer,3*which+slot);
    };
    if (timer) vk.vkCmdResetQueryPool(cmd,timer,3*which,3);
    stamp(0);
    // The turn before this one may still be tracing what is about to change.
    constexpr auto Copying = VK_PIPELINE_STAGE_2_ALL_TRANSFER_BIT;
    constexpr auto Touch = VK_ACCESS_2_MEMORY_READ_BIT | VK_ACCESS_2_MEMORY_WRITE_BIT;
    barrier(cmd,Compute | Build | Copying,Touch,Compute | Build | Copying,Touch);
    receive(cmd,w,turn);
    move(cmd,w,turn);
    require(w.retired <= maxRetired,"invalid retirement list");
    for (uint32_t i=0; i<w.retired; ++i) retire(turn,w.retire[i]);
    const auto geometry = instances(turn.places.address);
    auto info = plan(VK_ACCELERATION_STRUCTURE_TYPE_TOP_LEVEL_KHR,&geometry,false);
    info.dstAccelerationStructure = scene;
    info.scratchData.deviceAddress = scratchAt;
    VkAccelerationStructureBuildRangeInfoKHR range = {arrange(cmd,w,turn),0,0,0};
    const auto* ranges = &range;
    vk.build(cmd,1,&info,&ranges);
    barrier(cmd,Build,Write,Compute,Read);
    stamp(1);
    vk.vkCmdBindDescriptorSets(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,layout,0,1,&turn.set,0,nullptr);
    vk.vkCmdPushConstants(cmd,layout,stage,0,sizeof(view),&view);
    if (bounce) {
      if (std::exchange(blank,false)) {
        vk.vkCmdFillBuffer(cmd,cells.handle,0,cells.bytes,0);
        barrier(cmd,VK_PIPELINE_STAGE_2_ALL_TRANSFER_BIT,VK_ACCESS_2_TRANSFER_WRITE_BIT,Compute,Touch);
      }
      vk.vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,shine);
      vk.vkCmdDispatch(cmd,1,1,1);
      vk.vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,settle);
      vk.vkCmdDispatch(cmd,uint32_t(CellBytes/32/256),1,1);
      barrier(cmd,Compute,VK_ACCESS_2_SHADER_STORAGE_WRITE_BIT,Compute,Touch);
      vk.vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,bounce);
      vk.vkCmdDispatch(cmd,divide(divide(view.w,2*view.step),8),divide(divide(view.h,2*view.step),8),1);
      vk.vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,fog);
      vk.vkCmdDispatch(cmd,divide(divide(view.w,2*view.step),8),divide(divide(view.h,2*view.step),8),1);
      vk.vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,dust);
      vk.vkCmdDispatch(cmd,maxSpecks/64,1,1);
      barrier(cmd,Compute,VK_ACCESS_2_SHADER_STORAGE_WRITE_BIT,Compute,VK_ACCESS_2_SHADER_READ_BIT);
    }
    vk.vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,trace);
    vk.vkCmdDispatch(cmd,divide(divide(view.w,view.step),8),divide(divide(view.h,view.step),8),1);
    barrier(cmd,Compute,VK_ACCESS_2_SHADER_STORAGE_WRITE_BIT,VK_PIPELINE_STAGE_2_HOST_BIT,VK_ACCESS_2_HOST_READ_BIT);
    stamp(2);
  }

  ~Living() {
    for (auto& turn : turns) {
      for (const auto& mesh : turn.gone) release(mesh);
      turn.places.release(vk);
      turn.eye.release(vk);
      turn.tally.release(vk);
      turn.bones.release(vk);
      turn.cuts.release(vk);
      turn.steps.release(vk);
    }
    for (const auto& mesh : meshes) release(mesh);
    for (auto* s : {&shelf,&resting,&cutting}) for (auto& block : s->blocks) block.buffer.release(vk);
    if (scene) vk.destroy(vk.dev,scene,nullptr);
    for (auto p : {trace,bounce,fog,shine,dust,settle,unroll,note,bend}) if (p) vk.vkDestroyPipeline(vk.dev,p,nullptr);
    for (auto l : {layout,stripLayout,skinLayout}) if (l) vk.vkDestroyPipelineLayout(vk.dev,l,nullptr);
    if (pool) vk.vkDestroyDescriptorPool(vk.dev,pool,nullptr);
    for (auto b : {bindings,stripBindings,skinBindings}) if (b) vk.vkDestroyDescriptorSetLayout(vk.dev,b,nullptr);
    for (auto* b : {&letters,&order,&scratch,&top,&bodies,&cuts,&glow,&haze,&spots,&cells}) b->release(vk);
  }
};
} // namespace opennv_light
