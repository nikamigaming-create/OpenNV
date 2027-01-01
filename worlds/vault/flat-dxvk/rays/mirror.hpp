#pragma once
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <unordered_map>

namespace dxvk::flat_light {
// The game's array may have gone away since the scene was read.
template<std::size_t N>
bool copyStrips(uint16_t (&copy)[N], const uint16_t* lengths, uint32_t count) {
  if (count > N || !lengths) return false;
#ifdef _MSC_VER
  __try {
#endif
    std::memcpy(copy,lengths,count*sizeof(*lengths));
    return true;
#ifdef _MSC_VER
  } __except (1) { return false; }
#endif
}

// Only the command stream touches this list. A new owner of a slot
// always wins, even if its own picture is not ready yet.
template<typename CardInfo, typename Image>
struct PendingPictures {
  struct Pending { CardInfo card; Image image; };
  std::unordered_map<uint32_t,Pending> waiting;

  template<typename Cards, typename Send>
  void retry(const Cards& newer, Send send) {
    if (waiting.empty()) return;
    for (const auto& card : newer) waiting.erase(card.slot);
    for (auto it = waiting.begin(); it != waiting.end();) {
      if (send(it->second.card,it->second.image)) it = waiting.erase(it);
      else ++it;
    }
  }

  void failed(const CardInfo& card, const Image& image) {
    waiting.insert_or_assign(card.slot,Pending{card,image});
  }
};
}

#ifndef OPENNV_MIRROR_TEST
#include <memory>
#include "opennv_steady.hpp"
#include "opennv_game.hpp"

// Keeps the worker's copy of the scene in step with the game's. A mesh is sent
// once, when the game first holds it, and retired after it has been gone for a
// while. Only its place is sent again each frame.
namespace dxvk::flat_light {
struct Copy {
  DxvkBufferSlice source;
  VkDeviceSize target;
};

struct Picture {
  Rc<DxvkImage> image;
  uint32_t level;
};

struct WorldFrame {
  uint32_t epoch = 0;
  Eye eye{};
  std::vector<Lamp> lamps;
  std::vector<Upload> uploads;
  std::vector<Copy> vertices, indices;   // one of each per upload
  std::vector<Card> cards;
  std::vector<Picture> pictures;         // one for each card
  std::vector<uint32_t> forgotten;       // stop retrying unused pictures
  std::vector<Piece> pieces;
  std::vector<uint32_t> retired;
  std::vector<Object> objects;
  std::vector<game::Bone> bones;
  VkDeviceSize mail = 0;
  bool steady = false;
  Nudge aside;                           // how far this picture was drawn aside, in pixels
  float left = 0, top = 0;               // the lens without that

  // The light must fall where the picture was drawn.
  void lean(Nudge by, float wide) {
    aside = by;
    left = eye.left;
    top = eye.top;
    const float pixel = eye.width/wide;
    eye.left -= by.x*pixel;
    eye.top += by.y*pixel;
    eye.aside[0] = by.x;
    eye.aside[1] = by.y;
  }
  Eye straight() const {
    Eye plain = eye;
    if (aside.x != 0 || aside.y != 0) { plain.left = left; plain.top = top; }
    return plain;
  }

  void write(World& w) const {
    w.eye = eye;
    std::copy(lamps.begin(),lamps.end(),w.lamp);
    std::copy(uploads.begin(),uploads.end(),w.upload);
    std::copy(pieces.begin(),pieces.end(),w.piece);
    std::copy(retired.begin(),retired.end(),w.retire);
    std::copy(objects.begin(),objects.end(),w.object);
    if (!bones.empty()) memcpy(w.bone,bones.data(),bones.size()*sizeof(game::Bone));
    std::copy(cards.begin(),cards.end(),w.card);
    w.cards = uint32_t(cards.size());
    w.bones = uint32_t(bones.size());
    w.uploads = uint32_t(uploads.size());
    w.pieces = uint32_t(pieces.size());
    w.retired = uint32_t(retired.size());
    w.objects = uint32_t(objects.size());
    w.mail = uint32_t(mail);
  }
};

class Mirror {
  static constexpr uint32_t Patience = 120;        // frames
  static constexpr uint32_t TrianglesAFrame = 200000;
  static constexpr auto SendingAFrame = std::chrono::milliseconds(3);   // nobody may feel a new street arrive
  static constexpr uint32_t Unknown = UINT32_MAX;
  static constexpr uint32_t CardSize = 512;        // the holes need no finer picture
  struct Known { uint32_t slot, seen; bool refused; uint64_t picture, colour; uint32_t tone; };
  struct Held { uint32_t slot, uses, seen; };
  std::unordered_map<uint64_t,Held> cards;         // by the number DXVK gives each picture
  std::vector<uint32_t> spareCards;
  uint32_t cardSlots = 0;
  std::unordered_map<uint64_t,Known> meshes;
  std::vector<uint32_t> spare;
  uint32_t slots = 0, epoch = 0, frame = 0;
  uint16_t lengths[maxPieces];

  // Position is the only thing a shadow needs. It must be three floats.
  static int position(const game::Mesh& mesh) {
    if (!mesh.layout) return 0;
    for (const auto& e : static_cast<D3D9VertexDecl*>(mesh.layout)->GetElements())
      if (e.Usage == D3DDECLUSAGE_POSITION && !e.UsageIndex)
        return !e.Stream && (e.Type == D3DDECLTYPE_FLOAT3 || e.Type == D3DDECLTYPE_FLOAT4) ? e.Offset : -1;
    return -1;
  }

  // Up to four bones a vertex: float shares and one byte for each bone.
  static bool bends(const game::Mesh& mesh, Upload& item) {
    if (!mesh.layout) return false;
    bool shares = false, palette = false;
    for (const auto& e : static_cast<D3D9VertexDecl*>(mesh.layout)->GetElements()) {
      if (e.Stream || e.UsageIndex || e.Offset%4) continue;
      if (e.Usage == D3DDECLUSAGE_BLENDWEIGHT && e.Type <= D3DDECLTYPE_FLOAT4) {
        item.weights = e.Offset;
        item.shares = uint32_t(e.Type)+1;
        shares = true;
      }
      if (e.Usage == D3DDECLUSAGE_BLENDINDICES && (e.Type == D3DDECLTYPE_UBYTE4 || e.Type == D3DDECLTYPE_D3DCOLOR)) {
        item.palette = e.Offset;
        palette = true;
      }
    }
    return shares && palette;
  }

  static int corner(const game::Mesh& mesh) {
    if (!mesh.layout) return -1;
    for (const auto& e : static_cast<D3D9VertexDecl*>(mesh.layout)->GetElements())
      if (e.Usage == D3DDECLUSAGE_TEXCOORD && !e.UsageIndex && !e.Stream)
        return e.Type == D3DDECLTYPE_FLOAT2 && e.Offset%4 == 0 ? e.Offset : -1;
    return -1;
  }

  static uint32_t compression(VkFormat format) {
    switch (format) {
      case VK_FORMAT_BC1_RGB_UNORM_BLOCK: case VK_FORMAT_BC1_RGB_SRGB_BLOCK:
      case VK_FORMAT_BC1_RGBA_UNORM_BLOCK: case VK_FORMAT_BC1_RGBA_SRGB_BLOCK: return 1;
      case VK_FORMAT_BC2_UNORM_BLOCK: case VK_FORMAT_BC2_SRGB_BLOCK: return 2;
      case VK_FORMAT_BC3_UNORM_BLOCK: case VK_FORMAT_BC3_SRGB_BLOCK: return 3;
      default: return 0;
    }
  }

  // Send a picture once, whole for its holes or the smallest size of it for
  // its colour. Every mesh that wears it shares it.
  bool show(IDirect3DTexture9* worn, bool whole, WorldFrame& out, bool& full, uint64_t& picture) {
    auto* texture = static_cast<D3D9Texture2D*>(worn)->GetCommonTexture();
    const auto& image = texture->GetImage();
    if (image == nullptr) return false;
    picture = image->cookie()*2+(whole ? 1 : 0);
    if (cards.count(picture)) return true;
    const auto& info = image->info();
    const uint32_t kind = compression(info.format);
    if (!kind) return false;
    uint32_t level = 0, wide = info.extent.width, tall = info.extent.height;
    for (; std::max(wide,tall) > (whole ? CardSize : 1u) && level+1 < info.mipLevels; ++level) {
      wide = std::max(1u,wide/2);
      tall = std::max(1u,tall/2);
    }
    const uint32_t bytes = divide(wide,4)*divide(tall,4)*(kind == 1 ? 8 : 16);
    const VkDeviceSize first = (out.mail+15)&~15ull;
    if (bytes+16 > mailBytes) return false;
    full = out.cards.size() == maxCards || first+bytes > mailBytes;
    if (full) return true;
    // The game may not have drawn it yet, and then it is not on the card. The
    // holes are worth asking for. A colour can wait.
    if (texture->NeedsAnyUpload()) {
      if (!whole) { picture = 0; return true; }
      texture->PreLoadAll();
    }
    const uint32_t slot = spareCards.empty() ? cardSlots++ : spareCards.back();
    if (!spareCards.empty()) spareCards.pop_back();
    out.cards.push_back({slot,uint32_t(first),bytes,wide,tall,kind});
    out.pictures.push_back({image,level});
    out.mail = first+bytes;
    cards.emplace(picture,Held{slot,0,frame});
    return true;
  }

  // The game's loader may still be writing. Ask again in the next frame.
  static bool busy(const game::Mesh& mesh) {
    return static_cast<D3D9VertexBuffer*>(mesh.vertices)->GetCommonBuffer()->GetLockCount()
        || static_cast<D3D9IndexBuffer*>(mesh.indices)->GetCommonBuffer()->GetLockCount();
  }

  // What the card can read: the game's own copy, or the card's if the game's lives in a file.
  static DxvkBufferSlice readable(D3D9CommonBuffer* buffer, VkDeviceSize from, VkDeviceSize bytes) {
    if (!buffer->OpenNvInFile()) return buffer->GetBufferSlice<D3D9_COMMON_BUFFER_TYPE_MAPPING>(from,bytes);
    buffer->PreLoad();
    return buffer->GetBufferSlice<D3D9_COMMON_BUFFER_TYPE_REAL>(from,bytes);
  }

  // The worker must never read past a mesh.
  static bool inside(D3D9CommonBuffer* indices, uint32_t count, uint32_t vertices) {
    const auto* corner = reinterpret_cast<const uint16_t*>(indices->OpenNvMap());
    uint16_t most = 0;
    for (uint32_t k=0; corner && k<count; ++k) most = std::max(most,corner[k]);
    const bool sound = corner && most < vertices;
    indices->OpenNvRelease();
    return sound;
  }

  bool send(const game::Mesh& mesh, bool body, uint32_t slot, WorldFrame& out, uint32_t& budget, bool& full, uint64_t& picture) {
    const uint32_t strips = mesh.strip ? std::max(1u,mesh.strips) : 0;
    if (strips > 1 && !copyStrips(lengths,mesh.stripLengths,strips)) return false;
    const int start = position(mesh);
    auto* vertices = static_cast<D3D9VertexBuffer*>(mesh.vertices)->GetCommonBuffer();
    auto* indices = static_cast<D3D9IndexBuffer*>(mesh.indices)->GetCommonBuffer();
    if (start < 0 || indices->Desc()->Format != D3D9Format::INDEX16
        || vertices->GetMapMode() == D3D9_COMMON_BUFFER_MAP_MODE_DIRECT
        || indices->GetMapMode() == D3D9_COMMON_BUFFER_MAP_MODE_DIRECT) return false;
    if (mesh.cut) {
      if (corner(mesh) < 0 || !show(mesh.cut,true,out,full,picture)) return false;
      if (full) return true;
    }
    uint32_t count = mesh.triangles*3;
    if (mesh.strip) {
      count = 0;
      if (strips > 1) for (uint32_t i=0; i<strips; ++i) count += lengths[i];
      else count = mesh.triangles+2;
    }
    const VkDeviceSize from = VkDeviceSize(mesh.base)*mesh.stride;
    const VkDeviceSize bytes = VkDeviceSize(mesh.vertexCount)*mesh.stride, order = count*2ull;
    if (from+bytes > vertices->Desc()->Size || order > indices->Desc()->Size
        || bytes+order+8 > mailBytes) return false;
    const VkDeviceSize first = (out.mail+3)&~3ull, second = (first+bytes+3)&~3ull;
    full = out.uploads.size() == maxUploads || second+order > mailBytes || out.pieces.size()+strips > maxPieces
      || (mesh.triangles > budget && budget != TrianglesAFrame);
    if (full) return true;
    Upload item{slot,mesh.vertexCount,uint32_t(first),mesh.stride,uint32_t(second),mesh.triangles,
                uint32_t(out.pieces.size()),strips};
    if (mesh.cut) {
      item.card = cards.at(picture).slot;
      item.corner = corner(mesh);
      item.limit = mesh.limit;
    }
    // A body's vertices are read again every frame, so its place in one is kept from the start.
    if (start || (body && !bends(mesh,item))) return false;
    if (!inside(indices,count,mesh.vertexCount)) { ++crooked; return false; }
    if (strips) {
      uint32_t at = 0;
      item.triangles = 0;
      for (uint32_t i=0; i<strips; ++i) {
        const uint32_t n = strips > 1 ? lengths[i] : count;
        out.pieces.push_back({at,n});
        item.triangles += n > 2 ? n-2 : 0;
        at += n;
      }
      if (!item.triangles) { out.pieces.resize(item.firstPiece); return false; }
    }
    out.uploads.push_back(item);
    out.vertices.push_back({readable(vertices,from,bytes),first});
    out.indices.push_back({readable(indices,0,order),second});
    out.mail = second+order;
    budget -= std::min(budget,item.triangles);
    return true;
  }

public:
  uint32_t waiting = 0, refused = 0, crooked = 0;

  void update(game::Snapshot& scene, uint32_t now, WorldFrame& out) {
    const bool started = epoch != now;
    if (started) {
      meshes.clear();
      spare.clear();
      cards.clear();
      spareCards.clear();
      cardSlots = 0;
      slots = 0;
      epoch = now;
    }
    ++frame;
    waiting = refused = 0;
    out.epoch = now;
    out.eye = scene.eye;
    out.lamps = scene.lamps;
    out.bones = scene.bones;
    out.objects.reserve(scene.items.size()+scene.bodies.size());
    uint32_t budget = TrianglesAFrame;
    const auto enough = high_resolution_clock::now()+SendingAFrame;
    bool full = false;
    // A note stays where it is for as long as its mesh is seen in every frame.
    auto note = [&](const game::Item& item) -> Known* {
      if (item.known && !started && item.knownAt+1 == frame) return static_cast<Known*>(item.known);
      const auto found = meshes.find(item.mesh.key);
      return found == meshes.end() ? nullptr : &found->second;
    };
    auto add = [&](game::Item& item) {
      Known* found = note(item);
      item.known = nullptr;
      if (!found) {
        // What was not read just now may be gone already. Its turn comes within eight frames.
        if (!item.fresh) { ++waiting; return; }
        full |= !out.uploads.empty() && high_resolution_clock::now() > enough;
        if (full || busy(item.mesh)) { ++waiting; return; }
        const uint32_t slot = spare.empty() ? slots : spare.back();
        uint64_t picture = 0;
        const bool ok = send(item.mesh,item.bones != 0,slot,out,budget,full,picture);
        if (full) { ++waiting; return; }
        if (ok) {
          if (spare.empty()) ++slots;
          else spare.pop_back();
        }
        if (ok && picture) ++cards.at(picture).uses;
        found = &meshes.emplace(item.mesh.key,Known{slot,frame,!ok,ok ? picture : 0,0,item.mesh.paint ? Unknown : NoTone}).first->second;
      }
      auto& known = *found;
      item.known = found;
      item.knownAt = frame;
      known.seen = frame;
      if (known.refused) { ++refused; return; }
      if (known.tone == Unknown && !full && item.fresh) {
        uint64_t colour = 0;
        bool later = false;
        if (!show(item.mesh.paint,false,out,later,colour)) known.tone = NoTone;
        else if (!later && colour) {
          auto& held = cards.at(colour);
          ++held.uses;
          known.colour = colour;
          known.tone = held.slot;
        }
      }
      Object object{known.slot,item.flags | std::min(known.tone,NoTone) << 8,
        item.bones ? item.firstBone : uint32_t(reinterpret_cast<uintptr_t>(item.self)),item.bones,{}};
      if (item.bones) for (int r=0; r<3; ++r) object.place[5*r] = 1;
      else for (int r=0; r<3; ++r) {
        for (int c=0; c<3; ++c) object.place[4*r+c] = item.place.rotate[3*r+c]*item.place.scale;
        object.place[4*r+3] = item.place.move[r]-scene.eye.origin[r];
      }
      out.objects.push_back(object);
    };
    for (auto& item : scene.items) add(item);
    for (auto& item : scene.bodies) add(item);
    out.eye.objects = uint32_t(out.objects.size());
    if (frame%16) return;
    for (auto it = meshes.begin(); it != meshes.end() && out.retired.size() < maxRetired;) {
      if (frame-it->second.seen < Patience) { ++it; continue; }
      if (!it->second.refused) {
        out.retired.push_back(it->second.slot);
        spare.push_back(it->second.slot);
        for (const auto worn : {it->second.picture,it->second.colour}) if (auto card = cards.find(worn); card != cards.end()) {
          --card->second.uses;
          card->second.seen = frame;
        }
      }
      it = meshes.erase(it);
    }
    for (auto it = cards.begin(); it != cards.end();) {
      if (it->second.uses || frame-it->second.seen < Patience) { ++it; continue; }
      out.forgotten.push_back(it->second.slot);
      spareCards.push_back(it->second.slot);
      it = cards.erase(it);
    }
  }

  size_t size() const { return meshes.size(); }
  size_t pictures() const { return cards.size(); }
};
} // namespace dxvk::flat_light
#endif
