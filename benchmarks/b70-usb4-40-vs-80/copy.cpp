// Build: icpx -fsycl -O2 copy.cpp -o copy
#include <sycl/sycl.hpp>
#include <chrono>
#include <cstdio>
#include <cstdint>
#include <stdexcept>
int main() {
    sycl::queue q{sycl::gpu_selector_v, sycl::property::queue::in_order{}};
    constexpr size_t n = 1ULL << 30;
    auto host = sycl::malloc_host<uint32_t>(n/4, q);
    auto dev = sycl::malloc_device<uint32_t>(n/4, q);
    if (!host || !dev) throw std::bad_alloc();
    uint32_t v = 42;
    for (size_t i=0; i<n/4; ++i) host[i] = v = v*1664525u+1013904223u;
    auto timed = [&](void *dst, const void *src) {
        q.memcpy(dst, src, n).wait_and_throw();
        auto t = std::chrono::steady_clock::now();
        for(int i=0; i<10; ++i) q.memcpy(dst, src, n).wait_and_throw();
        auto s = std::chrono::duration<double>(std::chrono::steady_clock::now()-t).count();
        return 10.0*n/s/1e9;
    };
    double up = timed(dev,host);
    std::fill_n(host,n/4,0u);
    double down = timed(host,dev);
    v=42;
    for (size_t i=0; i<n/4; ++i) if (host[i] != (v=v*1664525u+1013904223u))
        throw std::runtime_error("Copy mismatch");
    std::printf("%.6f %.6f\n",up,down);
    sycl::free(dev,q);
    sycl::free(host,q);
}
