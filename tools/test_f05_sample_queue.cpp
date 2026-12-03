#include "f05_sample_queue.hpp"
#include <cassert>
#include <thread>

int main() {
    F05Queue<4> tiny;
    F05Sample out;
    for (uint64_t i=1;i<=3;++i) assert(tiny.push({1,i,i*16666667,0,0,0}));
    assert(!tiny.push({1,4,66666668,0,0,0}));
    for (uint64_t i=1;i<=3;++i) { assert(tiny.pop(out)); assert(out.sequence==i); }
    assert(!tiny.pop(out));
    // Delayed consumer and wrap-around exercise the exact production queue.
    F05Queue<64> queue;
    std::thread producer([&] {
        for (uint64_t i=1;i<=100000;++i) {
            F05Sample sample{1,i,i*16666667,0,0,0};
            while (!queue.push(sample)) std::this_thread::yield();
        }
    });
    for (uint64_t i=1;i<=100000;++i) {
        while (!queue.pop(out)) std::this_thread::yield();
        assert(out.sequence==i && out.frame_ns==i*16666667);
    }
    producer.join();
}
