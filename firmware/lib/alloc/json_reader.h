// Minimal pull reader for one JSON line (EDD-Firmware). No heap: it walks the
// caller's buffer. Numbers go through strtod, which rounds correctly, so a double
// sent by Python's json (shortest repr) arrives bit-for-bit (ADR-5, NFR-03).
#pragma once
#include <stddef.h>

namespace alloc {

class JsonReader {
 public:
  JsonReader(const char* text, size_t len) : p_(text), end_(text + len) {}

  bool ok() const { return ok_; }
  void fail() { ok_ = false; }

  // Skips white space; if the next character is c, consumes it.
  bool consume(char c);
  // Like consume, but a missing c is a failure.
  bool expect(char c);
  // A string into out (NUL-terminated); fails if it does not fit in cap bytes.
  bool readString(char* out, size_t cap);
  // Any JSON number.
  bool readNumber(double& v);
  // A JSON number with an integral value in [lo, hi] (1, 1.0 and 1e0 all accepted).
  bool readInt(long& v, long lo, long hi);
  // true or false.
  bool readBool(bool& v);
  // Skips any value (used for unknown keys).
  bool skipValue();
  // True if only white space is left.
  bool atEnd();

 private:
  void skipWs();
  const char* p_;
  const char* end_;
  bool ok_ = true;
  int depth_ = 0;
};

}  // namespace alloc
