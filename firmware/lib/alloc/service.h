// AllocationService (EDD-Firmware): one JSON line in, one JSON line out.
// Same contract as the PC copy in app/elevator_sim/link.py. Keeps only the hello
// parameters between messages; all memory is static.
#pragma once
#include <stddef.h>

#include "alloc_core.h"

namespace alloc {

#define FW_VERSION "0.2.0"           // same as FW_VERSION in app/elevator_sim/link.py
const int kProto = 3;
const size_t kMaxLine = 4096;        // bytes per line, "\n" included

class AllocationService {
 public:
  // Handles one line (without its "\n"). Writes the reply, without "\n", into out
  // and returns its length. out needs at least 128 bytes.
  size_t handleLine(const char* line, size_t len, char* out, size_t cap);

  // The reply to a line that did not fit in the line buffer.
  static size_t tooLong(char* out, size_t cap);

  bool ready() const { return method_ != METHOD_UNKNOWN; }
  unsigned long allocations() const { return allocations_; }

 private:
  Method method_ = METHOD_UNKNOWN;
  PreparedSpec specs_[kMaxCars];
  int nspecs_ = 0;
  WeightedSettings settings_ = {};
  unsigned long allocations_ = 0;
};

}  // namespace alloc
