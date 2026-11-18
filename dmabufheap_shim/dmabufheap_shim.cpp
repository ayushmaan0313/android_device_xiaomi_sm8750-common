/*
 * SPDX-FileCopyrightText: The LineageOS Project
 * SPDX-License-Identifier: Apache-2.0
 */

#include <BufferAllocator/BufferAllocator.h>

/*
 * Android 17 moved BufferAllocator::~BufferAllocator() out of line, so blobs
 * built against it (lib-imsvt) import the complete-object destructor, while
 * Android 16 only has it inline. The data members are identical in both
 * versions; destroy them through a layout mirror so the class's own inline
 * destructor is never emitted here and cannot clash with the exported symbol.
 */
namespace {

struct IonHeapConfigMirror {
    unsigned int mask;
    unsigned int flags;
};

struct BufferAllocatorMirror {
    std::unordered_map<std::string, android::base::unique_fd> dmabuf_heap_fds_;
    std::shared_mutex dmabuf_heap_fd_mutex_;
    android::base::unique_fd ion_fd_;
    bool uses_legacy_ion_iface_;
    std::vector<struct ion_heap_data> ion_heap_info_;
    std::unordered_map<std::string, IonHeapConfigMirror> heap_name_to_config_;
    std::shared_mutex heap_name_to_config_mutex_;
};

static_assert(sizeof(BufferAllocatorMirror) == sizeof(BufferAllocator),
              "BufferAllocator layout changed; update the mirror");
static_assert(alignof(BufferAllocatorMirror) == alignof(BufferAllocator),
              "BufferAllocator alignment changed; update the mirror");

}  // namespace

extern "C" void _ZN15BufferAllocatorD1Ev(void* self) {
    static_cast<BufferAllocatorMirror*>(self)->~BufferAllocatorMirror();
}
