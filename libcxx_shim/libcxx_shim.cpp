/*
 * SPDX-FileCopyrightText: The LineageOS Project
 * SPDX-License-Identifier: Apache-2.0
 */

#include <cstddef>
#include <functional>

/*
 * The libc++ in Android 17 exports std::__hash_memory() for std::hash of
 * strings, which Android 16's libc++ still inlines. Upstream defines it as
 * the same murmur2/cityhash used inline here, so hashes stay identical.
 */
namespace std {
inline namespace __1 {

__attribute__((visibility("default"))) size_t __hash_memory(const void* ptr, size_t size) noexcept {
    return __murmur2_or_cityhash<size_t>()(ptr, size);
}

}  // namespace __1
}  // namespace std
