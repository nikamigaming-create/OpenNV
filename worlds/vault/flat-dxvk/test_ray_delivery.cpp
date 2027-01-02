#define OPENNV_MIRROR_TEST
#include "rays/mirror.hpp"
#define OPENNV_TURNS_ONLY
#include "rays/request.hpp"
#include <cassert>
#include <vector>

using namespace dxvk::flat_light;
using namespace opennv_light;

int main() {
  assert(drained(0,[](uint64_t) { return false; }));
  assert(drained(12,[](uint64_t value) { return value == 12; }));
  assert(!drained(12,[](uint64_t) { return false; }));
  assert(!drained(12,[](uint64_t) -> bool { throw 1; }));

  // The child died with three waits queued. Each game signal must
  // arrive before we can release the corresponding wait.
  assert(!rescue(0,3));
  for (uint64_t turn=1; turn<=3; ++turn) {
    const auto posted = postedValue(turn);
    const auto fallback = rescue(posted,3);
    assert(!rescue(posted,turn-1));
    assert(fallback == resumeValue(turn));
    assert(posted > complete(turn-1) && posted < fallback && fallback < complete(turn));
    assert(!rescue(fallback,3));
    assert(!rescue(complete(turn),3));
  }
  Deadline deadline;
  assert(!deadline.expired(1,3,0));
  assert(!deadline.expired(1,3,2999));
  assert(deadline.expired(1,3,3000));
  assert(!deadline.expired(4,3,3001)); // finished while stopping
  assert(!rescue(4,3));
  assert(!deadline.expired(9,3,3100));
  assert(!deadline.expired(9,3,6099)); // slow is not dead
  assert(deadline.expired(9,3,6100));
  assert(!deadline.expired(12,4,9000)); // waiting for the game
  assert(!deadline.expired(13,4,9500));

  uint16_t copy[3]{};
  uint16_t source[] = {3,5,7};
  assert(!copyStrips(copy,nullptr,2));
  assert(!copyStrips(copy,source,4));
  assert(!copyStrips(copy,source,UINT32_MAX));
  assert(copy[0] == 0);
  assert(copyStrips(copy,source,3));
  source[2] = 99;
  assert(copy[0] == 3 && copy[2] == 7);
#ifdef _MSC_VER
  assert(!copyStrips(copy,reinterpret_cast<const uint16_t*>(uintptr_t(1)),2));
#endif

  struct Card { uint32_t slot, bytes; };
  PendingPictures<Card,int> pictures;
  std::vector<Card> newer;
  pictures.failed({2,16},42);
  int attempts = 0;
  auto send = [&](Card card, int image) {
    assert(card.slot == 2 && card.bytes == 16 && image == 42);
    return ++attempts == 2;
  };
  pictures.retry(newer,send);
  assert(attempts == 1 && pictures.waiting.size() == 1);
  pictures.retry(newer,send);
  pictures.retry(newer,send);
  assert(attempts == 2 && pictures.waiting.empty());

  pictures.failed({2,16},42);
  newer.push_back({2,8});
  pictures.retry(newer,send);
  assert(attempts == 2 && pictures.waiting.empty());
  pictures.failed(newer.front(),73);
  newer.clear();
  pictures.retry(newer,[](Card card, int image) { return card.bytes == 8 && image == 73; });
  assert(pictures.waiting.empty());
}
