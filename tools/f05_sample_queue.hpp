#pragma once
#include <array>
#include <atomic>
#include <cstdint>
#include <cstddef>

// Single graphics-thread producer, single file-writer consumer. Never blocks.
struct F05Sample {
    unsigned kind = 0; // 1=tick, 2=filter, 3=display
    uint64_t sequence = 0, frame_ns = 0;
    double wall_ms = 0, value = 0, latency_ms = 0;
};
template <size_t N> class F05Queue {
    static_assert(N > 1, "queue needs at least two slots");
    std::array<F05Sample, N> slots{};
    std::atomic<size_t> head{0}, tail{0};
public:
    bool push(const F05Sample &sample) {
        auto h = head.load(std::memory_order_relaxed);
        auto next = (h + 1) % N;
        if (next == tail.load(std::memory_order_acquire)) return false;
        slots[h] = sample;
        head.store(next, std::memory_order_release);
        return true;
    }
    bool pop(F05Sample &sample) {
        auto t = tail.load(std::memory_order_relaxed);
        if (t == head.load(std::memory_order_acquire)) return false;
        sample = slots[t];
        tail.store((t + 1) % N, std::memory_order_release);
        return true;
    }
};
