#pragma once
#include <memory>
#include "opennv_game.hpp"

// Keeps the worker's copy of the scene in step with the game's. A mesh is sent
// once, when the game first holds it, and retired after it has been gone for a
// while. Only its place is sent again each frame.
namespace dxvk::flat_light {
struct Copy {
  DxvkBufferSlice source;
  VkDeviceSize target;
};

// What the game says about a mesh, to compare with what arrives.
struct Claim {
  float bound[4];
  uint32_t base, strips, layout;
  int start;
};

struct WorldFrame {
  uint32_t epoch = 0;
  Eye eye{};
  std::vector<Lamp> lamps;
  std::vector<Upload> uploads;
  std::vector<Copy> vertices, indices;   // one of each per upload
  std::vector<Claim> claims;
  std::vector<Piece> pieces;
  std::vector<uint32_t> retired;
  std::vector<Object> objects;
  std::vector<game::Bone> bones;
  VkDeviceSize mail = 0;

  void write(World& w) const {
    w.eye = eye;
    std::copy(lamps.begin(),lamps.end(),w.lamp);
    std::copy(uploads.begin(),uploads.end(),w.upload);
    std::copy(pieces.begin(),pieces.end(),w.piece);
    std::copy(retired.begin(),retired.end(),w.retire);
    std::copy(objects.begin(),objects.end(),w.object);
    if (!bones.empty()) memcpy(w.bone,bones.data(),bones.size()*sizeof(game::Bone));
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
  struct Known { uint32_t slot, seen; bool refused; };
  std::unordered_map<uint64_t,Known> meshes;
  std::vector<uint32_t> spare;
  uint32_t slots = 0, epoch = 0, frame = 0;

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

  bool send(const game::Mesh& mesh, bool body, uint32_t slot, WorldFrame& out, uint32_t& budget, bool& full) {
    const int start = position(mesh);
    auto* vertices = static_cast<D3D9VertexBuffer*>(mesh.vertices)->GetCommonBuffer();
    auto* indices = static_cast<D3D9IndexBuffer*>(mesh.indices)->GetCommonBuffer();
    if (start < 0 || indices->Desc()->Format != D3D9Format::INDEX16
        || vertices->GetMapMode() == D3D9_COMMON_BUFFER_MAP_MODE_DIRECT
        || indices->GetMapMode() == D3D9_COMMON_BUFFER_MAP_MODE_DIRECT) return false;
    const uint32_t strips = mesh.strip ? std::max(1u,mesh.strips) : 0;
    uint32_t count = mesh.triangles*3;
    if (mesh.strip) {
      count = 0;
      if (mesh.strips > 1) for (uint32_t i=0; i<strips; ++i) count += mesh.stripLengths[i];
      else count = mesh.triangles+2;
    }
    const VkDeviceSize from = VkDeviceSize(mesh.base)*mesh.stride;
    const VkDeviceSize bytes = VkDeviceSize(mesh.vertexCount)*mesh.stride, order = count*2ull;
    if (from+bytes > vertices->Desc()->Size || order > indices->Desc()->Size || strips > maxPieces
        || bytes+order+8 > mailBytes) return false;
    const VkDeviceSize first = (out.mail+3)&~3ull, second = (first+bytes+3)&~3ull;
    full = out.uploads.size() == maxUploads || second+order > mailBytes || out.pieces.size()+strips > maxPieces
      || (mesh.triangles > budget && budget != TrianglesAFrame);
    if (full) return true;
    Upload item{slot,mesh.vertexCount,uint32_t(first)+start,mesh.stride,uint32_t(second),mesh.triangles,
                uint32_t(out.pieces.size()),strips};
    // A body's vertices are read again every frame, so its place in one is kept from the start.
    if (body && (start || !bends(mesh,item))) return false;
    if (strips) {
      uint32_t at = 0;
      item.triangles = 0;
      for (uint32_t i=0; i<strips; ++i) {
        const uint32_t n = mesh.strips > 1 ? mesh.stripLengths[i] : count;
        out.pieces.push_back({at,n});
        item.triangles += n > 2 ? n-2 : 0;
        at += n;
      }
      if (!item.triangles) { out.pieces.resize(item.firstPiece); return false; }
    }
    out.uploads.push_back(item);
    Claim claim{{},mesh.base,strips,mesh.layout ? uint32_t(static_cast<D3D9VertexDecl*>(mesh.layout)->GetElements().size()) : 0,start};
    memcpy(claim.bound,mesh.bound,sizeof(claim.bound));
    out.claims.push_back(claim);
    out.vertices.push_back({vertices->GetBufferSlice<D3D9_COMMON_BUFFER_TYPE_MAPPING>(from,bytes),first});
    out.indices.push_back({indices->GetBufferSlice<D3D9_COMMON_BUFFER_TYPE_MAPPING>(0,order),second});
    out.mail = second+order;
    budget -= std::min(budget,item.triangles);
    return true;
  }

public:
  uint32_t waiting = 0, refused = 0;

  void update(const game::Snapshot& scene, uint32_t now, WorldFrame& out) {
    if (epoch != now) {
      meshes.clear();
      spare.clear();
      slots = 0;
      epoch = now;
    }
    ++frame;
    waiting = refused = 0;
    out.epoch = now;
    out.eye = scene.eye;
    out.lamps = scene.lamps;
    out.bones = scene.bones;
    out.objects.reserve(scene.items.size());
    uint32_t budget = TrianglesAFrame;
    bool full = false;
    for (const auto& item : scene.items) {
      auto found = meshes.find(item.mesh.key);
      if (found == meshes.end()) {
        if (full) { ++waiting; continue; }
        const uint32_t slot = spare.empty() ? slots : spare.back();
        const bool ok = send(item.mesh,item.bones != 0,slot,out,budget,full);
        if (full) { ++waiting; continue; }
        if (ok) {
          if (spare.empty()) ++slots;
          else spare.pop_back();
        }
        found = meshes.emplace(item.mesh.key,Known{slot,frame,!ok}).first;
      }
      found->second.seen = frame;
      if (found->second.refused) { ++refused; continue; }
      Object object{found->second.slot,item.flags,item.firstBone,item.bones,{}};
      if (item.bones) for (int r=0; r<3; ++r) object.place[5*r] = 1;
      else for (int r=0; r<3; ++r) {
        for (int c=0; c<3; ++c) object.place[4*r+c] = item.place.rotate[3*r+c]*item.place.scale;
        object.place[4*r+3] = item.place.move[r]-scene.eye.origin[r];
      }
      out.objects.push_back(object);
    }
    out.eye.objects = uint32_t(out.objects.size());
    if (frame%16) return;
    for (auto it = meshes.begin(); it != meshes.end() && out.retired.size() < maxRetired;) {
      if (frame-it->second.seen < Patience) { ++it; continue; }
      if (!it->second.refused) {
        out.retired.push_back(it->second.slot);
        spare.push_back(it->second.slot);
      }
      it = meshes.erase(it);
    }
  }

  size_t size() const { return meshes.size(); }
};
} // namespace dxvk::flat_light
