#pragma once
#include <cstdint>
#include <new>

// Called by the terrain manager on the game thread. Keys are identities only.
// Never dereference them or serialize them. A load starts with an empty table.
namespace terrain {
enum class Look { Begun, Waiting, Over, Unwatched };

template<class Heap> class Swaps {
    struct Entry { const void* key; uint32_t picture; };
    Entry* entries_ = nullptr;
    uint32_t count_ = 0, capacity_ = 0, failures_ = 0, peak_ = 0;
    bool active_ = false;

    bool grow() {
        constexpr uint32_t limit = UINT32_MAX / sizeof(Entry);
        if (capacity_ > limit / 2) return false;
        const uint32_t next = capacity_ ? capacity_ * 2 : 32;
        auto* buffer = static_cast<Entry*>(Heap::allocate(next * sizeof(Entry)));
        if (!buffer) return false;
        for (uint32_t i = 0; i < count_; ++i) new (buffer + i) Entry(entries_[i]);
        if (entries_) Heap::release(entries_);
        entries_ = buffer;
        capacity_ = next;
        return true;
    }

    void remove(uint32_t i) {
        entries_[i] = entries_[--count_];
    }

    uint32_t find(const void* key, uint32_t picture) {
        // Unsigned differences are intentional. The picture counter can wrap.
        for (uint32_t i = 0; i < count_;) {
            if (picture - entries_[i].picture > 600) remove(i);
            else if (entries_[i].key == key) return i;
            else ++i;
        }
        return count_;
    }

public:
    Swaps() = default;
    Swaps(const Swaps&) = delete;
    Swaps& operator=(const Swaps&) = delete;

    // The game owns the allocator lifetime. Do not free through a C++ static
    // destructor when the engine or another plugin may already be gone.
    bool begin() {
        count_ = peak_ = 0;
        active_ = entries_ || grow();
        if (!active_) ++failures_;
        return active_;
    }
    void end() {
        active_ = false;
        count_ = capacity_ = peak_ = 0;
        if (entries_) Heap::release(entries_);
        entries_ = nullptr;
    }
    bool watched(const void* key, uint32_t picture) {
        return find(key, picture) < count_;
    }
    Look look(const void* key, uint32_t picture) {
        if (!active_ || !key) return Look::Unwatched;
        const uint32_t i = find(key, picture);
        if (i < count_) {
            if (picture - entries_[i].picture < 2) return Look::Waiting;
            remove(i);
            return Look::Over;
        }
        if (count_ == capacity_ && !grow()) {
            ++failures_;
            return Look::Unwatched;  // Keep the engine's ordinary handoff on allocation failure.
        }
        new (entries_ + count_) Entry{key, picture};
        ++count_;
        if (count_ > peak_) peak_ = count_;
        return Look::Begun;
    }
    uint32_t failures() const { return failures_; }
    uint32_t peak() const { return peak_; }
};
} // namespace terrain
