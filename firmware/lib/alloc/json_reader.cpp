#include "json_reader.h"

#include <math.h>
#include <stdlib.h>
#include <string.h>

namespace alloc {

static const int kMaxDepth = 8;

void JsonReader::skipWs() {
  while (p_ < end_ && (*p_ == ' ' || *p_ == '\t' || *p_ == '\r' || *p_ == '\n')) ++p_;
}

bool JsonReader::consume(char c) {
  if (!ok_) return false;
  skipWs();
  if (p_ < end_ && *p_ == c) {
    ++p_;
    return true;
  }
  return false;
}

bool JsonReader::expect(char c) {
  if (!consume(c)) ok_ = false;
  return ok_;
}

bool JsonReader::readString(char* out, size_t cap) {
  if (!expect('"')) return false;
  size_t n = 0;
  while (p_ < end_ && *p_ != '"') {
    char c = *p_++;
    if ((unsigned char)c < 0x20) return ok_ = false;
    if (c == '\\') {
      if (p_ >= end_) return ok_ = false;
      char e = *p_++;
      switch (e) {
        case '"': c = '"'; break;
        case '\\': c = '\\'; break;
        case '/': c = '/'; break;
        case 'b': c = '\b'; break;
        case 'f': c = '\f'; break;
        case 'n': c = '\n'; break;
        case 'r': c = '\r'; break;
        case 't': c = '\t'; break;
        case 'u': {  // only ASCII escapes; IDs and names are ASCII
          if (end_ - p_ < 4) return ok_ = false;
          unsigned v = 0;
          for (int i = 0; i < 4; ++i) {
            char h = *p_++;
            v <<= 4;
            if (h >= '0' && h <= '9') v |= (unsigned)(h - '0');
            else if (h >= 'a' && h <= 'f') v |= (unsigned)(h - 'a' + 10);
            else if (h >= 'A' && h <= 'F') v |= (unsigned)(h - 'A' + 10);
            else return ok_ = false;
          }
          if (v == 0 || v > 0x7f) return ok_ = false;
          c = (char)v;
          break;
        }
        default: return ok_ = false;
      }
    }
    if (out) {
      if (n + 1 >= cap) return ok_ = false;
      out[n] = c;
    }
    ++n;
  }
  if (p_ >= end_) return ok_ = false;
  ++p_;  // closing quote
  if (out) out[n] = '\0';
  return true;
}

bool JsonReader::readNumber(double& v) {
  if (!ok_) return false;
  skipWs();
  const char* s = p_;
  const char* q = p_;
  // JSON grammar: -?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][+-]?[0-9]+)?
  if (q < end_ && *q == '-') ++q;
  if (q < end_ && *q == '0') {
    ++q;
  } else if (q < end_ && *q >= '1' && *q <= '9') {
    while (q < end_ && *q >= '0' && *q <= '9') ++q;
  } else {
    return ok_ = false;
  }
  if (q < end_ && *q == '.') {
    ++q;
    if (q >= end_ || *q < '0' || *q > '9') return ok_ = false;
    while (q < end_ && *q >= '0' && *q <= '9') ++q;
  }
  if (q < end_ && (*q == 'e' || *q == 'E')) {
    ++q;
    if (q < end_ && (*q == '+' || *q == '-')) ++q;
    if (q >= end_ || *q < '0' || *q > '9') return ok_ = false;
    while (q < end_ && *q >= '0' && *q <= '9') ++q;
  }
  char buf[64];
  size_t len = (size_t)(q - s);
  if (len >= sizeof buf) return ok_ = false;
  memcpy(buf, s, len);
  buf[len] = '\0';
  v = strtod(buf, nullptr);
  if (!isfinite(v)) return ok_ = false;
  p_ = q;
  return true;
}

bool JsonReader::readInt(long& v, long lo, long hi) {
  double d;
  if (!readNumber(d)) return false;
  if (d != floor(d) || d < (double)lo || d > (double)hi) return ok_ = false;
  v = (long)d;
  return true;
}

bool JsonReader::readBool(bool& v) {
  if (!ok_) return false;
  skipWs();
  size_t left = (size_t)(end_ - p_);
  if (left >= 4 && strncmp(p_, "true", 4) == 0) {
    v = true;
    p_ += 4;
  } else if (left >= 5 && strncmp(p_, "false", 5) == 0) {
    v = false;
    p_ += 5;
  } else {
    ok_ = false;
  }
  return ok_;
}

bool JsonReader::skipValue() {
  if (!ok_) return false;
  skipWs();
  if (p_ >= end_) return ok_ = false;
  char c = *p_;
  if (c == '"') return readString(nullptr, 0);
  if (c == '{' || c == '[') {
    if (++depth_ > kMaxDepth) return ok_ = false;
    char close = c == '{' ? '}' : ']';
    ++p_;
    if (!consume(close)) {
      do {
        if (c == '{') {
          if (!readString(nullptr, 0) || !expect(':')) return false;
        }
        if (!skipValue()) return false;
      } while (consume(','));
      if (!expect(close)) return false;
    }
    --depth_;
    return true;
  }
  const char* words[] = {"true", "false", "null"};
  for (const char* w : words) {
    size_t n = strlen(w);
    if ((size_t)(end_ - p_) >= n && strncmp(p_, w, n) == 0) {
      p_ += n;
      return true;
    }
  }
  double d;
  return readNumber(d);
}

bool JsonReader::atEnd() {
  skipWs();
  return p_ == end_;
}

}  // namespace alloc
