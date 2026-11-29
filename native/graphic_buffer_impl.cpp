// SPDX-License-Identifier: GPL-3.0-only
#include "graphic_buffer_impl.h"
#include <errno.h>
#include <new>

struct ANativeWindowBuffer;
namespace android {
// Declared/implemented by frameworks/native/libs/nativewindow/AHardwareBuffer.
ANativeWindowBuffer* AHardwareBuffer_to_ANativeWindowBuffer(AHardwareBuffer*);

long GraphicBufferImpl::Create(int w, int h) {
  if (w <= 0 || h <= 0) return 0;
  auto* self = new (std::nothrow) GraphicBufferImpl;
  if (!self) return 0;
  AHardwareBuffer_Desc desc{};
  desc.width = static_cast<uint32_t>(w);
  desc.height = static_cast<uint32_t>(h);
  desc.layers = 1;
  desc.format = AHARDWAREBUFFER_FORMAT_R8G8B8A8_UNORM;
  desc.usage = AHARDWAREBUFFER_USAGE_GPU_SAMPLED_IMAGE |
      AHARDWAREBUFFER_USAGE_CPU_READ_OFTEN | AHARDWAREBUFFER_USAGE_CPU_WRITE_OFTEN;
  if (AHardwareBuffer_allocate(&desc, &self->buffer_) != 0) {
    delete self;
    return 0;
  }
  return reinterpret_cast<intptr_t>(self);
}
void GraphicBufferImpl::Release(long id) {
  auto* self = reinterpret_cast<GraphicBufferImpl*>(id);
  if (!self) return;
  AHardwareBuffer_release(self->buffer_);
  delete self;
}
int GraphicBufferImpl::MapStatic(long id, AwMapMode mode, void** out) {
  auto* self = reinterpret_cast<GraphicBufferImpl*>(id);
  if (!self || !out) return -EINVAL;
  uint64_t usage;
  switch (mode) {
    case MAP_READ_ONLY: usage = AHARDWAREBUFFER_USAGE_CPU_READ_OFTEN; break;
    case MAP_WRITE_ONLY: usage = AHARDWAREBUFFER_USAGE_CPU_WRITE_OFTEN; break;
    case MAP_READ_WRITE: usage = AHARDWAREBUFFER_USAGE_CPU_READ_OFTEN |
        AHARDWAREBUFFER_USAGE_CPU_WRITE_OFTEN; break;
    default: return -EINVAL;
  }
  return AHardwareBuffer_lock(self->buffer_, usage, -1, nullptr, out);
}
int GraphicBufferImpl::UnmapStatic(long id) {
  auto* self = reinterpret_cast<GraphicBufferImpl*>(id);
  return self ? AHardwareBuffer_unlock(self->buffer_, nullptr) : -EINVAL;
}
void* GraphicBufferImpl::GetNativeBufferStatic(long id) {
  auto* self = reinterpret_cast<GraphicBufferImpl*>(id);
  return self ? AHardwareBuffer_to_ANativeWindowBuffer(self->buffer_) : nullptr;
}
uint32_t GraphicBufferImpl::GetStrideStatic(long id) {
  auto* self = reinterpret_cast<GraphicBufferImpl*>(id);
  if (!self) return 0;
  AHardwareBuffer_Desc desc{};
  AHardwareBuffer_describe(self->buffer_, &desc);
  return desc.stride * 4;  // AwDrawGL contract uses bytes, not pixels.
}
}
