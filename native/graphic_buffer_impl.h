// SPDX-License-Identifier: GPL-3.0-only
#pragma once
#include <android/hardware_buffer.h>
#include <stdint.h>
#include "draw_gl.h"

namespace android {
// Keep the AOSP AwDrawGL callback contract using public AHardwareBuffer APIs.
// The only private operation is the upstream native-window conversion, checked
// by the device linker preflight. No private C++ object is allocated here.
class GraphicBufferImpl {
 public:
  static long Create(int, int);
  static void Release(long);
  static int MapStatic(long, AwMapMode, void**);
  static int UnmapStatic(long);
  static void* GetNativeBufferStatic(long);
  static uint32_t GetStrideStatic(long);
 private:
  AHardwareBuffer* buffer_ = nullptr;
};
}
