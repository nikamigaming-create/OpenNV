// A handful of made-up objects laid out like the game's, to check what the
// reader takes, what it leaves and where it puts it. No game files.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#define VK_NO_PROTOTYPES
#define VK_USE_PLATFORM_WIN32_KHR
#include <windows.h>
#include <d3d9.h>
#include <vulkan/vulkan.h>
#include <algorithm>
#include <cstdio>
#include <cstring>
#include <string>
#include "opennv_exchange.hpp"
#include "opennv_game.hpp"

using namespace dxvk::flat_light::game;

namespace {
int failed = 0;
void check(bool ok, const char* what) { if (!ok) { std::printf("failed: %s\n",what); ++failed; } }
bool close(float a, float b) { return std::fabs(a-b) < 1e-3f; }

void* __fastcall self(void* it, void*) { return it; }
void* __fastcall none(void*, void*) { return nullptr; }

struct Fake {
  alignas(8) byte bytes[0x200] = {};
  template<typename T> void put(size_t offset, T value) { memcpy(bytes+offset,&value,sizeof(T)); }
};
using Answer = void* (__fastcall*)(void*,void*);
Answer nodeClass[64], shapeClass[64];
void* vertexClass[1], * indexClass[1], * textureClass[1];

Fake object(Answer* kind, float x, float y, float z) {
  Fake f;
  f.put(0,kind);
  f.put(0x68,Transform{{1,0,0,0,1,0,0,0,1},{x,y,z},1});
  return f;
}
}

int main() {
  for (int i=0; i<64; ++i) nodeClass[i] = shapeClass[i] = none;
  nodeClass[0x0C/4] = self;
  shapeClass[0x1C/4] = self;

  Snapshot out;
  Reader reader{vertexClass,indexClass,out,textureClass};

  // A camera looking along +X of its own axes, standing at 100, 200, 300.
  Fake world, view = object(nodeClass,100,200,300);
  world.put(0xAC,&view);
  const float lens[] = {-1.2f,1.2f,.7f,-.7f,5.f,350000.f};
  memcpy(view.bytes+0xDC,lens,sizeof(lens));
  check(reader.camera(&world),"camera");
  check(out.eye.origin[1] == 200 && out.eye.forward[0] == 1 && out.eye.up[1] == 1 && out.eye.right[2] == 1,"camera axes");
  check(close(out.eye.width,2.4f) && close(out.eye.height,1.4f) && out.eye.nearest == 5,"camera lens");

  // One mesh: a vertex buffer and an index buffer of the right classes.
  void* vertices = vertexClass, * indices = indexClass;
  Fake chip, buffers, data;
  void* chips[] = {&chip};
  uint32_t strides[] = {32};
  chip.put(0x08,&vertices);
  buffers.put(0x18,uint32_t(24));
  buffers.put(0x20,uint32_t(1));
  buffers.put(0x24,strides);
  buffers.put(0x28,chips);
  buffers.put(0x34,&indices);
  buffers.put(0x3C,uint32_t(D3DPT_TRIANGLELIST));
  buffers.put(0x40,uint32_t(12));
  data.put(0x34,&buffers);
  Fake shader, blended, tested;
  shader.put(0x1C,uint32_t(8));
  blended.put(0x18,uint16_t(Blended));
  // Solid where the picture is more than 99 parts of 255 covered.
  tested.put(0x18,uint16_t(Tested | Above << 10));
  tested.put(0x1A,uint8_t(99));
  void* texture = textureClass;
  Fake held, picture, plainShader;
  held.put(0x64,&texture);
  picture.put(0x24,&held);
  void* list[] = {&picture};
  shader.put(0xAC,list);
  plainShader.put(0x1C,uint32_t(8));

  Fake wall = object(shapeClass,110,220,330);
  wall.put(0xA8,&shader);
  wall.put(0xB8,&data);
  Fake glass = wall, fence = wall, bare = wall, gone = wall, strange = wall;
  glass.put(0x9C,&blended);
  fence.put(0x9C,&tested);
  bare.put(0x9C,&tested);
  bare.put(0xA8,&plainShader);
  gone.put(0x30,uint32_t(Hidden));
  Fake otherBuffers = buffers, otherData;
  void* foreign[1] = {}, * alien = foreign;
  otherBuffers.put(0x34,&alien);
  otherData.put(0x34,&otherBuffers);
  strange.put(0xB8,&otherData);

  // A body of one partition with two bones. The second one turns a quarter
  // about Z and stands ten units up.
  Fake skin, rest, parts, part, hip = object(nodeClass,100,200,300), arm = object(nodeClass,100,200,310), body = wall;
  arm.put(0x68,Transform{{0,-1,0,1,0,0,0,0,1},{100,200,310},1});
  byte still[2*0x4C] = {};
  const Transform plain{{1,0,0,0,1,0,0,0,1},{0,0,0},1};
  memcpy(still,&plain,sizeof(plain));
  memcpy(still+0x4C,&plain,sizeof(plain));
  void* nodes[] = {&hip,&arm};
  const uint16_t chosen[] = {1,0};
  rest.put(0x40,static_cast<void*>(still));
  rest.put(0x44,uint32_t(2));
  part.put(0x04,chosen);
  part.put(0x20,uint16_t(2));
  part.put(0x28,&buffers);
  parts.put(0x08,uint32_t(1));
  parts.put(0x0C,&part);
  skin.put(0x08,&rest);
  skin.put(0x0C,&parts);
  skin.put(0x14,nodes);
  body.put(0xBC,&skin);

  void* children[] = {&wall,&glass,nullptr,&fence,&gone,&strange,&body,&bare};
  Fake root = object(nodeClass,0,0,0);
  root.put(0xA0,children);
  root.put(0xA6,uint16_t(8));
  reader.walk(&root,0);
  const auto& c = out.counts;
  check(c.nodes == 1 && c.shapes == 6 && c.blended == 1 && c.tested == 1 && c.cut == 1 && c.hidden == 1 && c.foreign == 1 && c.skinned == 1,"what is counted");

  // A cloaked creature stays out of the copy, and the shader learns where it is. Plain glass is nobody, and light goes through it.
  Fake cloaked = body, bound;
  const float ball[] = {110,200,300,40};
  memcpy(bound.bytes,ball,sizeof(ball));
  cloaked.put(0x9C,&blended);
  cloaked.put(0x20,&bound);
  const auto bodies = out.items.size();
  reader.shape(&cloaked);
  check(out.eye.ghosts == 1 && out.items.size() == bodies && close(out.eye.ghost[0][0],10)
        && close(out.eye.ghost[0][3],54),"a cloaked creature");
  check(out.items.size() == 4 && out.items[0].place.move[2] == 330 && !out.items[0].bones && !out.items[0].mesh.cut && out.items[0].flags == Lit,"the wall");
  check(out.items.size() == 4 && out.items[1].flags == Glass && !out.items[1].mesh.cut,"the glass");
  check(out.items.size() == 4 && out.items[2].mesh.limit == 100 && static_cast<void*>(out.items[2].mesh.cut) == &texture
        && out.items[2].mesh.key != out.items[0].mesh.key,"the fence");
  check(out.items.size() == 4 && out.items[3].bones == 2 && out.bones.size() == 2 && out.items[3].mesh.key != out.items[0].mesh.key,"the body");
  if (out.bones.size() == 2) {
    const auto& b = out.bones[0].row;         // the arm comes first in this partition
    check(close(b[0],0) && close(b[1],-1) && close(b[4],1) && close(b[11],10) && close(b[3],0),"the arm beside the camera");
  }

  // A new mesh at an old address must not pass for the old one.
  Mesh before{}, after{};
  check(reader.describe(&data,buffers.bytes,before),"describe");
  data.put(0x10,1.5f);
  check(reader.describe(&data,buffers.bytes,after) && before.key != after.key,"a reused address");

  Fake tes, sun, scene, lampNode, entry, lamp = object(shapeClass,110,200,300), remote = object(shapeClass,90000,0,0), farEntry, farNode;
  tes.put(0x1C,&sun);
  const float sunlight[] = {2.f, .1f,.2f,.3f, .5f,.6f,.7f}, down[] = {0.f,0.f,-1.f};
  memcpy(sun.bytes+0xC4,sunlight,sizeof(sunlight));
  memcpy(sun.bytes+0xF0,down,sizeof(down));
  for (auto* l : {&lamp,&remote}) { l->put(0xC4,1.f); l->put(0xD4,.8f); l->put(0xE0,512.f); }
  entry.put(0xF4,true);
  entry.put(0xF8,&lamp);
  farEntry.put(0xF4,true);
  farEntry.put(0xF8,&remote);
  lampNode.put(0,&farNode);
  lampNode.put(8,&entry);
  farNode.put(8,&farEntry);
  scene.put(0xB4,&lampNode);
  reader.light(&scene,&tes);
  check(!out.eye.flashlight,"a lamp of the room is not the player's");
  Fake hand = object(nodeClass,0,0,0);
  lamp.put(0x18,&hand);
  Snapshot lit;
  Reader again{vertexClass,indexClass,lit,textureClass,{nullptr,&hand}};
  again.light(&scene,&tes);
  check(lit.eye.flashlight == 1 && lit.lamps.size() == 1 && lit.lamps[0].own == 1,"the Pip-Boy light");
  // The flashlight sits on the left hand where there is one, and else on the brow or about where a hand is.
  lit.eye = out.eye;
  again.torch();
  check(close(lit.eye.torch[0],10) && close(lit.eye.torch[1],-12),"no hand to hold it");
  Fake glove = object(nodeClass,110,190,280);
  void* limbs[] = {nullptr,&glove};
  hand.put(0xA0,&limbs[0]);
  hand.put<uint16_t>(0xA6,2);
  glove.put(0x08,"Bip01 L Hand");
  again.torch();
  check(close(lit.eye.torch[0],14) && close(lit.eye.torch[1],-5.9f) && close(lit.eye.torch[2],-20),"the hand that holds it");
  again.head = true;
  again.torch();
  check(close(lit.eye.torch[0],3) && close(lit.eye.torch[1],5),"the head strap");
  check(close(out.eye.sun[2],1) && close(out.eye.ambient[1],.4f) && close(out.eye.sunColour[2],1.4f),"the sun");
  check(out.lamps.size() == 1 && out.lamps[0].place[0] == 10 && out.lamps[0].radius == 512 && close(out.lamps[0].colour[0],.8f),"the lamps");

  // A cave with more lamps than there is room for keeps the closest, wherever they stand in the list.
  std::vector<Fake> many(maxLamps+100), links(many.size()), entries(many.size());
  for (size_t i=0; i<many.size(); ++i) {
    many[i] = object(shapeClass,100.f+float(many.size()-i)*20,0,0);
    many[i].put(0xC4,1.f); many[i].put(0xD4,.8f); many[i].put(0xE0,64.f);
    entries[i].put(0xF4,true);
    entries[i].put(0xF8,&many[i]);
    links[i].put(8,&entries[i]);
    if (i+1 < many.size()) links[i].put(0,&links[i+1]);
  }
  scene.put(0xB4,&links[0]);
  Snapshot cave;
  cave.eye = out.eye;
  Reader crowd{vertexClass,indexClass,cave,textureClass};
  crowd.light(&scene,&tes);
  bool closest = cave.lamps.size() == maxLamps;
  for (const auto& l : cave.lamps) closest &= l.place[0] <= float(maxLamps)*20+1;
  check(closest,"the closest lamps");

  std::puts(failed ? "scene reader failed" : "scene reader passed");
  return failed != 0;
}
