#pragma once
#include <algorithm>
#include <cmath>
#include <cstring>
#include <unordered_map>
#include <utility>
#include <vector>
#include <xmmintrin.h>

// Read-only view of the running game's own scene: which meshes stand where,
// the sun or moon, and the lamps. The class layouts and the three singletons
// are the ones published with JIP LN NVSE and xNVSE for 1.4.0.525. Nothing is
// written, hooked or allocated here. An unknown build or layout turns the
// pass off instead of guessing.
namespace dxvk::flat_light::game {
using namespace opennv_light;
using byte = uint8_t;

template<typename T> T at(const void* base, size_t offset) {
  T value;
  memcpy(&value,static_cast<const byte*>(base)+offset,sizeof(T));
  return value;
}

constexpr uintptr_t Player = 0x11DEA3C, Tes = 0x11DEA10, WorldScene = 0x11DEB7C, ShadowScene = 0x11F91C8;
constexpr uint32_t Hidden = 1, Blended = 1, Tested = 1 << 9;
constexpr float Crowd = 5000;                // how far off people and creatures still throw shadows
constexpr uint32_t Above = 4, AtLeast = 6;   // the two ways of testing that cut holes

enum Surface : uint32_t { Lit = 1, Glass = 2 };   // glass is there to be lit, and stops no light

struct Transform { float rotate[9], move[3], scale; };



// One mesh as the game handed it to Direct3D.
struct Mesh {
  const void* data;
  IDirect3DVertexBuffer9* vertices;
  IDirect3DIndexBuffer9* indices;
  IDirect3DVertexDeclaration9* layout;
  uint32_t vertexCount, stride, base, triangles, strips;
  const uint16_t* stripLengths;
  bool strip;
  uint64_t key;
  IDirect3DTexture9* cut;       // the picture whose clear parts are holes
  IDirect3DTexture9* paint;     // the picture that gives it its colour
  uint32_t limit;               // the least alpha that counts as solid
};

struct Item {
  Mesh mesh;
  Transform place;
  const void* self;             // the thing in the game, to know it again in the next picture
  uint32_t flags;
  uint32_t firstBone, bones;
  bool fresh;                   // read from the game in this very frame, so its pointers may be used
  void* known;                  // the mirror's own note, and the frame it was good in
  uint32_t knownAt;
};

struct Bone { float row[12]; };

struct Counts {
  uint32_t nodes, shapes, hidden, blended, tested, skinned, distant, cut, effects, unready, foreign;

  template<typename F> static Counts each(const Counts& a, const Counts& b, F f) {
    return {f(a.nodes,b.nodes),f(a.shapes,b.shapes),f(a.hidden,b.hidden),f(a.blended,b.blended),f(a.tested,b.tested),f(a.skinned,b.skinned),
            f(a.distant,b.distant),f(a.cut,b.cut),f(a.effects,b.effects),f(a.unready,b.unready),f(a.foreign,b.foreign)};
  }
  Counts operator-(const Counts& other) const { return each(*this,other,[](uint32_t a, uint32_t b) { return a-b; }); }
  void operator+=(const Counts& other) { *this = each(*this,other,[](uint32_t a, uint32_t b) { return a+b; }); }
};

// What the walk found in the last frame. A big town has ten thousand meshes,
// and nearly all of them stand still. So a house, a rock or a lamp post whose
// root has not moved is taken over whole, without opening it. Every frame opens
// an eighth of them anyway, and one with moving parts is opened every time.
struct Trail {
  struct Group {
    const void* root, *children;
    Transform place;
    uint32_t first, count;      // its items
    uint16_t size;
    uint16_t alive;             // for how many more looks it is opened every time
    Counts found;
  };
  static constexpr size_t Skip = 16, Turns = 8;
  static constexpr uint16_t Lively = 64;
  std::vector<Group> last, now;
  std::vector<Item> items;      // of the last frame
  size_t next = 0;
  uint32_t turn = 0, opened = 0;
  struct Class { const void* table; uint8_t kind; } classes[64] = {};

  // Takes the items of the last frame and leaves an empty list with its room kept.
  void begin(std::vector<Item>& found) {
    std::swap(items,found);
    found.clear();
    std::swap(last,now);
    now.clear();
    next = opened = 0;
    ++turn;
  }

  // Something may have gone or come since. Then the same order goes on a little later.
  const Group* find(const void* root) {
    for (size_t i=next; i<std::min(next+Skip,last.size()); ++i)
      if (last[i].root == root) { next = i+1; return &last[i]; }
    return nullptr;
  }
  bool due(const Group* group) const { return (size_t(group-last.data())+turn)%Turns == 0; }
};

struct Snapshot {
  std::vector<Item> items;      // everything that is not a body
  std::vector<Item> bodies;
  std::vector<Lamp> lamps;
  std::vector<Bone> bones;
  Eye eye{};
  Counts counts{};
  bool indoors = false;

  // Empty, but with its room kept: a new megabyte every frame costs time.
  void begin(const Eye& from, Trail& trail) {
    trail.begin(items);
    bodies.clear();
    lamps.clear();
    bones.clear();
    eye = from;
    counts = {};
    indoors = false;
  }
};

inline bool supported() {
  // Image base, then the public identity of the 1.4.0.525 executable.
  auto* base = reinterpret_cast<const byte*>(GetModuleHandleW(nullptr));
  if (base != reinterpret_cast<const byte*>(0x400000)) return false;
  wchar_t path[MAX_PATH*4];
  const DWORD n = GetModuleFileNameW(nullptr,path,DWORD(std::size(path)));
  if (!n || n == std::size(path)) return false;
  HMODULE library = LoadLibraryExW(L"version.dll",nullptr,LOAD_LIBRARY_SEARCH_SYSTEM32);
  if (!library) return false;
  auto size = reinterpret_cast<DWORD (WINAPI*)(LPCWSTR,LPDWORD)>(GetProcAddress(library,"GetFileVersionInfoSizeW"));
  auto read = reinterpret_cast<BOOL (WINAPI*)(LPCWSTR,DWORD,DWORD,LPVOID)>(GetProcAddress(library,"GetFileVersionInfoW"));
  auto query = reinterpret_cast<BOOL (WINAPI*)(LPCVOID,LPCWSTR,LPVOID*,PUINT)>(GetProcAddress(library,"VerQueryValueW"));
  bool match = false;
  if (size && read && query) {
    std::vector<byte> data(size(path,nullptr));
    VS_FIXEDFILEINFO* info = nullptr;
    UINT length = 0;
    match = !data.empty() && read(path,0,DWORD(data.size()),data.data())
      && query(data.data(),L"\\",reinterpret_cast<void**>(&info),&length) && length >= sizeof(*info)
      && info->dwFileVersionMS == 0x00010004 && info->dwFileVersionLS == 525;
  }
  FreeLibrary(library);
  return match;
}

struct Reader {
  // The addresses of the vertex and index buffer classes in this very DLL.
  // A buffer that belongs to anybody else is never opened.
  void* vertexClass = nullptr;
  void* indexClass = nullptr;
  Snapshot& out;
  void* textureClass = nullptr;
  void* self[2] = {};           // the player's body and the hands in view
  bool head = false;            // the flashlight is on a strap around the head, not on the left glove
  Trail* trail = nullptr;       // what the last frame found, if anybody keeps it

  bool people = false;          // somebody was found since this was last cleared

  enum Kind : uint8_t { Other, Node, Root, Shape };

  // The game's own type questions answer with the object itself or null.
  static void* ask(void* object, size_t slot) {
    return at<void* (__thiscall*)(void*)>(at<void*>(object,0),slot)(object);
  }

  static uint64_t mix(uint64_t h, uint64_t v) { return (h ^ v)*0x9E3779B97F4A7C15ull ^ (h >> 29); }

  bool describe(const void* data, byte* buffers, Mesh& mesh) {
    if (!buffers) { ++out.counts.unready; return false; }
    auto** chips = at<void**>(buffers,0x28);
    const auto* strides = at<const uint32_t*>(buffers,0x24);
    auto* indices = at<void*>(buffers,0x34);
    if (!chips || !chips[0] || !strides || !indices || !at<uint32_t>(buffers,0x20)) { ++out.counts.unready; return false; }
    auto* vertices = at<void*>(chips[0],0x08);
    if (!vertices || at<void*>(vertices,0) != vertexClass || at<void*>(indices,0) != indexClass) {
      ++out.counts.foreign;
      return false;
    }
    mesh.data = data;
    mesh.vertices = static_cast<IDirect3DVertexBuffer9*>(vertices);
    mesh.indices = static_cast<IDirect3DIndexBuffer9*>(indices);
    mesh.layout = at<IDirect3DVertexDeclaration9*>(buffers,0x10);
    mesh.vertexCount = at<uint32_t>(buffers,0x18);
    mesh.stride = strides[0];
    mesh.base = at<uint32_t>(buffers,0x38);
    mesh.triangles = at<uint32_t>(buffers,0x40);
    mesh.strip = at<uint32_t>(buffers,0x3C) == D3DPT_TRIANGLESTRIP;
    mesh.strips = mesh.strip ? at<uint32_t>(buffers,0x48) : 0;
    mesh.stripLengths = at<const uint16_t*>(buffers,0x4C);
    if (!mesh.vertexCount || mesh.vertexCount > 65535 || mesh.stride < 12 || mesh.stride > 256 || mesh.stride%4
        || !mesh.triangles || mesh.triangles > 131072 || (mesh.strip && mesh.strips > 1 && !mesh.stripLengths)) {
      ++out.counts.unready;
      return false;
    }
    // The bound and counts catch a new mesh at a reused address.
    uint64_t key = mix(reinterpret_cast<uintptr_t>(data),reinterpret_cast<uintptr_t>(vertices));
    key = mix(key,reinterpret_cast<uintptr_t>(indices));
    key = mix(key,(uint64_t(mesh.base) << 32) | mesh.vertexCount);
    key = mix(key,(uint64_t(mesh.triangles) << 32) | at<uint16_t>(data,0x0A));
    key = mix(key,at<uint64_t>(data,0x10));
    mesh.key = mix(key,at<uint64_t>(data,0x18));
    return true;
  }

  // The first picture of a lit surface, if it is one of ours.
  IDirect3DTexture9* picture(void* shader, uint32_t type) const {
    if (!textureClass || (type != 8 && type != 9 && type != 0xA && type != 0xC)) return nullptr;
    auto** list = at<void**>(shader,0xAC);
    void* first = list ? list[0] : nullptr;
    void* held = first ? at<void*>(first,0x24) : nullptr;
    void* texture = held ? at<void*>(held,0x64) : nullptr;
    return texture && at<void*>(texture,0) == textureClass ? static_cast<IDirect3DTexture9*>(texture) : nullptr;
  }

  // A cloaked creature bends the picture behind it. The game draws its body
  // as an effect, yet writes its depth, so the rays must look past it.
  void ghost(void* object) {
    people |= at<void*>(object,0xBC) != nullptr;
    const auto* bound = at<const float*>(object,0x20);
    if (!bound || !at<void*>(object,0xBC) || out.eye.ghosts == maxGhosts) return;
    float (&place)[4] = out.eye.ghost[out.eye.ghosts];
    for (int i=0; i<3; ++i) place[i] = bound[i]-out.eye.origin[i];
    place[3] = bound[3]*1.25f+4.f;
    const float away = place[0]*place[0]+place[1]*place[1]+place[2]*place[2];
    if (bound[3] > 0 && bound[3] < 2048 && away < 5000.f*5000.f) ++out.eye.ghosts;
  }

  // All objects of one class answer alike, so each class is asked once.
  Kind kind(void* object) const {
    const void* table = at<const void*>(object,0);
    auto* known = trail ? &trail->classes[(reinterpret_cast<uintptr_t>(table) >> 4)%std::size(trail->classes)] : nullptr;
    if (known && known->table == table) return Kind(known->kind);
    const Kind found = ask(object,0x0C) ? ask(object,0x10) ? Root : Node : ask(object,0x1C) && !ask(object,0x30) ? Shape : Other;
    if (known) *known = {table,found};
    return found;
  }

  void place(const Mesh& mesh, uint32_t surface, const void* object) {
    Item& item = out.items.emplace_back();
    item.fresh = true;
    item.mesh = mesh;
    item.self = object;
    item.place = at<Transform>(object,0x68);
    item.flags = surface;
  }

  void shape(void* object) {
    ++out.counts.shapes;
    void* const alpha = at<void*>(object,0x9C);
    void* const shader = at<void*>(object,0xA8);
    void* const data = at<void*>(object,0xB8);
    void* const skin = at<void*>(object,0xBC);
    uint32_t limit = 0, surface = Lit;
    if (alpha) {
      const auto flags = at<uint16_t>(alpha,0x18);
      const uint32_t way = (flags >> 10) & 7;
      if (flags & Tested) {
        if (way != Above && way != AtLeast) { ++out.counts.tested; return; }
        limit = at<uint8_t>(alpha,0x1A)+(way == Above ? 1u : 0u);
      }
      // Glass and smoke have no holes to look for.
      if (flags & Blended) {
        if (!limit) {
          ++out.counts.blended;
          if (skin) { ghost(object); return; }
          surface = Glass;
        } else {
          limit = std::max(limit,128u);
        }
      }
    }
    if (!shader || !data) { ++out.counts.effects; return; }
    const auto type = at<uint32_t>(shader,0x1C), first = at<uint32_t>(shader,0x20);
    // Ordinary lit surfaces only. Refraction and decals have no body.
    const bool solid = type == 1 || type == 8 || type == 9 || type == 0xA || type == 0xC;
    if (!solid || (first & (0x8000u | 0x10000u | 0x4000000u | 0x8000000u))) { ++out.counts.effects; ghost(object); return; }
    auto* paint = picture(shader,type);
    auto* cut = limit ? paint : nullptr;
    if (limit && !cut) { ++out.counts.tested; return; }
    out.counts.cut += cut != nullptr;
    if (skin) { body(object,data,skin,paint,limit); return; }
    if (out.items.size()+out.bodies.size() >= maxObjects) return;
    Mesh mesh{};
    if (!describe(data,at<byte*>(data,0x34),mesh)) return;
    dress(mesh,paint,limit);
    place(mesh,surface,object);
  }

  // The same mesh may wear another picture elsewhere, with holes or without.
  static void dress(Mesh& mesh, IDirect3DTexture9* paint, uint32_t limit) {
    mesh.paint = paint;
    mesh.cut = limit ? paint : nullptr;
    mesh.limit = limit;
    mesh.key = mix(mix(mesh.key,reinterpret_cast<uintptr_t>(paint)),limit);
  }

  // from: rest pose to bone. to: bone to world. The result is beside the camera.
  Bone joint(const Transform& to, const Transform& from) const {
    Bone made;
    for (int r=0; r<3; ++r) {
      for (int c=0; c<3; ++c) {
        float sum = 0;
        for (int k=0; k<3; ++k) sum += to.rotate[3*r+k]*from.rotate[3*k+c];
        made.row[4*r+c] = sum*to.scale*from.scale;
      }
      float move = to.move[r]-out.eye.origin[r];
      for (int k=0; k<3; ++k) move += to.rotate[3*r+k]*to.scale*from.move[k];
      made.row[4*r+3] = move;
    }
    return made;
  }

  // People and creatures come in partitions, each with its own few bones.
  void body(void* object, void* data, void* skin, IDirect3DTexture9* paint, uint32_t limit) {
    ++out.counts.skinned;
    people = true;
    // Most people of a big town are far off. Their bones are not worth a look.
    if (const auto* bound = at<const float*>(object,0x20); bound && bound[3] > 0) {
      float away = 0;
      for (int i=0; i<3; ++i) away += (bound[i]-out.eye.origin[i])*(bound[i]-out.eye.origin[i]);
      if (away > (Crowd+bound[3])*(Crowd+bound[3])) { ++out.counts.distant; return; }
    }
    const auto* rest = at<byte*>(skin,0x08);
    const auto* parts = at<byte*>(skin,0x0C);
    auto** nodes = at<byte**>(skin,0x14);
    if (!rest || !parts || !nodes) { ++out.counts.unready; return; }
    const auto* bones = at<const byte*>(rest,0x40);
    const auto total = at<uint32_t>(rest,0x44);
    const auto count = at<uint32_t>(parts,0x08);
    const auto* part = at<const byte*>(parts,0x0C);
    if (!bones || !total || total > 512 || !count || count > 64 || !part) { ++out.counts.unready; return; }
    for (uint32_t p=0; p<count; ++p, part += 0x2C) {
      const auto* chosen = at<const uint16_t*>(part,0x04);
      const auto used = at<uint16_t>(part,0x20);
      if (!chosen || !used || used > 256 || out.items.size()+out.bodies.size() >= maxObjects || out.bones.size()+used > maxBones) {
        ++out.counts.unready;
        continue;
      }
      Item item{};
      if (!describe(data,at<byte*>(part,0x28),item.mesh)) continue;
      item.mesh.key = mix(item.mesh.key,reinterpret_cast<uintptr_t>(object));     // each person bends alone
      dress(item.mesh,paint,limit);
      item.flags = Lit;
      item.fresh = true;
      item.firstBone = uint32_t(out.bones.size());
      item.bones = used;
      bool whole = true;
      for (uint32_t b=0; b<used && whole; ++b) {
        whole = chosen[b] < total && nodes[chosen[b]];
        if (whole) out.bones.push_back(joint(at<Transform>(nodes[chosen[b]],0x68),at<Transform>(bones+0x4C*chosen[b],0)));
      }
      const auto& first = out.bones.size() > item.firstBone ? out.bones[item.firstBone] : Bone{};
      const float away = first.row[3]*first.row[3]+first.row[7]*first.row[7]+first.row[11]*first.row[11];
      if (!whole || away > Crowd*Crowd) {
        out.bones.resize(item.firstBone);
        ++(whole ? out.counts.distant : out.counts.unready);
        continue;
      }
      out.bodies.push_back(item);
    }
  }

  // Take over what the last frame found under this root, or open it.
  void root(void* object, int depth) {
    const auto* before = trail->find(object);
    const auto* children = at<const void*>(object,0xA0);
    const auto size = at<uint16_t>(object,0xA6);
    const auto place = at<Transform>(object,0x68);
    const bool same = before && before->children == children && before->size == size;
    const bool still = same && !memcmp(&before->place,&place,sizeof(place));
    // Whoever is too far off to throw a shadow may walk. What they carry then stands up to eight frames behind them.
    const bool farOff = same && before->found.skinned && before->found.distant == before->found.skinned;
    const uint32_t first = uint32_t(out.items.size());
    if ((farOff || (still && !before->alive)) && !trail->due(before) && first+before->count+out.bodies.size() <= maxObjects) {
      const auto from = trail->items.begin()+before->first;
      out.items.insert(out.items.end(),from,from+before->count);
      for (uint32_t i=first; i<out.items.size(); ++i) out.items[i].fresh = false;
      out.counts += before->found;
      trail->now.push_back(*before);
      trail->now.back().first = first;
      return;
    }
    ++trail->opened;
    const Counts sofar = out.counts;
    const bool someone = std::exchange(people,false);
    branch(object,depth);
    const uint32_t count = uint32_t(out.items.size())-first;
    bool moved = people;
    if (still && !moved) {
      moved = count != before->count;
      for (uint32_t i=0; !moved && i<count; ++i) {
        const auto& was = trail->items[before->first+i], & is = out.items[first+i];
        moved = was.mesh.data != is.mesh.data || memcmp(&was.place,&is.place,sizeof(is.place));
      }
      // The mirror need not search again for what is the same mesh.
      if (!moved) for (uint32_t i=0; i<count; ++i) {
        const auto& was = trail->items[before->first+i];
        auto& is = out.items[first+i];
        if (was.mesh.key == is.mesh.key) { is.known = was.known; is.knownAt = was.knownAt; }
      }
    }
    const uint16_t alive = moved ? Trail::Lively : before && before->alive ? uint16_t(before->alive-1) : uint16_t(0);
    people |= someone;
    trail->now.push_back({object,children,place,first,count,size,alive,out.counts-sofar});
  }

  static constexpr uint32_t Ahead = 4;
  void branch(void* object, int depth) {
    ++out.counts.nodes;
    auto** children = at<void**>(object,0xA0);
    const auto count = at<uint16_t>(object,0xA6);
    if (children) for (uint32_t i=0; i<count; ++i) {
      // Objects lie all over the memory. Call for the next ones before they are needed.
      if (i+Ahead < count) if (const auto* soon = static_cast<const char*>(children[i+Ahead]))
        for (size_t line : {0x00,0x40,0x80}) _mm_prefetch(soon+line,_MM_HINT_T0);
      walk(children[i],depth+1);
    }
  }

  bool inside = false;          // a root that is being opened. Roots within it belong to it
  void walk(void* object, int depth) {
    if (!object || depth > 64) return;
    if (at<uint32_t>(object,0x30) & Hidden) { ++out.counts.hidden; return; }
    const Kind what = kind(object);
    if (what == Shape) shape(object);
    else if (what == Root && trail && !inside) {
      inside = true;
      root(object,depth);
      inside = false;
    } else if (what != Other) branch(object,depth);
  }

  static void colour(float (&target)[3], const void* light, size_t offset, float scale) {
    for (int i=0; i<3; ++i) target[i] = std::max(0.f,at<float>(light,offset+4*i))*scale;
  }

  // Does this light hang on the player? Then it is the Pip-Boy's.
  bool worn(void* source) const {
    void* node = source;
    for (int i=0; node && i<32; ++i, node = at<void*>(node,0x18))
      if (node == self[0] || node == self[1]) return true;
    return false;
  }

  void light(void* scene, void* tes) {
    auto& eye = out.eye;
    if (void* sun = at<void*>(tes,0x1C)) {
      const float level = at<float>(sun,0xC4);
      colour(eye.ambient,sun,0xC8,level);
      colour(eye.sunColour,sun,0xD4,level);
      for (int i=0; i<3; ++i) eye.sun[i] = -at<float>(sun,0xF0+4*i);
    }
    struct Node { Node* next; Node* prev; byte* data; };
    for (auto* n = at<Node*>(scene,0xB4); n && out.lamps.size() < 2048; n = n->next) {
      if (!n->data || !at<bool>(n->data,0xF4)) continue;
      auto* source = at<void*>(n->data,0xF8);
      if (!source || (at<uint32_t>(source,0x30) & Hidden)) continue;
      Lamp lamp{};
      const auto place = at<Transform>(source,0x68);
      for (int i=0; i<3; ++i) lamp.place[i] = place.move[i]-eye.origin[i];
      lamp.radius = at<float>(source,0xE0);
      colour(lamp.colour,source,0xD4,at<float>(source,0xC4));
      const float away = std::sqrt(lamp.place[0]*lamp.place[0]+lamp.place[1]*lamp.place[1]+lamp.place[2]*lamp.place[2]);
      if (lamp.radius < 8 || lamp.radius > 8192 || away > lamp.radius+6000
          || lamp.colour[0]+lamp.colour[1]+lamp.colour[2] < .02f) continue;
      if (worn(source)) lamp.own = out.eye.flashlight = 1;
      out.lamps.push_back(lamp);
    }
    // A big cave has more lamps than there is room for. Keep those whose light comes closest.
    if (out.lamps.size() > maxLamps) {
      auto gap = [](const Lamp& l) {
        return std::sqrt(l.place[0]*l.place[0]+l.place[1]*l.place[1]+l.place[2]*l.place[2])-l.radius;
      };
      std::nth_element(out.lamps.begin(),out.lamps.begin()+maxLamps,out.lamps.end(),
                       [&](const Lamp& a, const Lamp& b) { return gap(a) < gap(b); });
      out.lamps.resize(maxLamps);
    }
    findBeds(out.lamps);
  }

  // Glowing plants stand in beds, each with small, deep green or blue lamps of
  // one kind. A jukebox shines just as cold, but alone, and the cold lamps of a
  // bunker are larger and paler.
  static void findBeds(std::vector<Lamp>& lamps) {
    auto cold = [](const Lamp& l) {
      return l.radius < 150 && std::max(l.colour[1],l.colour[2]) > 1.6f*l.colour[0];
    };
    for (Lamp& lamp : lamps) {
      if (lamp.own > 0 || !cold(lamp)) continue;
      int alike = 0;
      for (const Lamp& other : lamps) {
        if (&other == &lamp || other.own > 0 || std::abs(other.radius-lamp.radius) > .25f*lamp.radius) continue;
        float gap = 0, tint = 0;
        for (int i=0; i<3; ++i) {
          gap += (other.place[i]-lamp.place[i])*(other.place[i]-lamp.place[i]);
          tint += std::abs(other.colour[i]-lamp.colour[i]);
        }
        alike += gap < 700.f*700.f && tint < .4f*(lamp.colour[0]+lamp.colour[1]+lamp.colour[2]);
      }
      if (alike >= 2) lamp.own = -1;
    }
  }

  static void* named(void* object, const char* name, int depth) {
    if (!object || depth > 32) return nullptr;
    const char* own = at<const char*>(object,0x08);
    if (own && !std::strcmp(own,name)) return object;
    if (!ask(object,0x0C)) return nullptr;
    auto** children = at<void**>(object,0xA0);
    const auto count = at<uint16_t>(object,0xA6);
    if (children) for (uint32_t i=0; i<count; ++i) if (void* found = named(children[i],name,depth+1)) return found;
    return nullptr;
  }

  // The flashlight has the two places of our headset version: the left hand's
  // knuckles, or the brow. In flat both point where the player looks.
  void torch() {
    auto& eye = out.eye;
    float ahead = 3, above = 5, aside = -2.5f;
    if (!head) {
      ahead = 10; above = -12; aside = -14;               // about where a hand is, while none can be found
      for (void* skeleton : {self[1],self[0]}) if (void* hand = named(skeleton,"Bip01 L Hand",0)) {
        const auto place = at<Transform>(hand,0x68);
        float way[3] = {}, apart = 0;
        for (int i=0; i<3; ++i) {
          const float d = place.move[i]-eye.origin[i];
          way[0] += d*eye.forward[i]; way[1] += d*eye.up[i]; way[2] += d*eye.right[i];
          apart += d*d;
        }
        if (apart > 80*80) continue;
        ahead = way[0]+4; above = way[1]+4.1f; aside = way[2];
        break;
      }
    }
    for (int i=0; i<3; ++i) eye.torch[i] = eye.forward[i]*ahead+eye.up[i]*above+eye.right[i]*aside;
  }

  bool camera(void* world) {
    void* view = at<void*>(world,0xAC);
    if (!view) return false;
    const auto place = at<Transform>(view,0x68);
    struct Frustum { float l,r,t,b,n,f; bool flat; } lens = at<Frustum>(view,0xDC);
    if (lens.flat || !(lens.n > 0) || !(lens.f > lens.n*2) || !(lens.r > lens.l) || !(lens.t > lens.b)) return false;
    auto& eye = out.eye;
    for (int i=0; i<3; ++i) {
      eye.origin[i] = place.move[i];
      eye.forward[i] = place.rotate[3*i];
      eye.up[i] = place.rotate[3*i+1];
      eye.right[i] = place.rotate[3*i+2];
    }
    eye.left = lens.l; eye.width = lens.r-lens.l;
    eye.top = lens.t; eye.height = lens.t-lens.b;
    eye.nearest = lens.n; eye.farthest = lens.f;
    return true;
  }

  bool glimpse() {
    void* world = *reinterpret_cast<void**>(WorldScene);
    return world && camera(world);
  }

  // The camera must have been noted already, in out.eye.
  bool run() {
    void* tes = *reinterpret_cast<void**>(Tes);
    void* scene = *reinterpret_cast<void**>(ShadowScene);
    if (!tes || !scene || !vertexClass || !indexClass) return false;
    out.indoors = at<void*>(tes,0x34) != nullptr;
    out.eye.indoors = out.indoors;
    out.eye.where = uint32_t(reinterpret_cast<uintptr_t>(at<void*>(tes,0x34)));
    if (void* player = *reinterpret_cast<void**>(Player)) {
      void* drawn = at<void*>(player,0x64);
      self[0] = drawn ? at<void*>(drawn,0x14) : nullptr;
      self[1] = at<void*>(player,0x694);
    }
    light(scene,tes);
    if (out.eye.flashlight > 0) torch();
    walk(at<void*>(tes,0x0C),0);
    out.eye.lamps = uint32_t(out.lamps.size());
    return true;
  }
};

// Anything unexpected in the game's memory ends here, not in a crash.
inline int guarded(Reader* reader, bool (Reader::*work)()) {
  __try { return (reader->*work)() ? 1 : 0; }
  __except (EXCEPTION_EXECUTE_HANDLER) { return -1; }
}
} // namespace dxvk::flat_light::game
