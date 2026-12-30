#include "service.h"

#include <stdio.h>
#include <string.h>

#include "json_reader.h"

namespace alloc {

namespace {

// Field bits of one car object (hello and alloc cars share the parser).
enum : unsigned {
  F_ID = 1u << 0, F_FLOORS = 1u << 1, F_V = 1u << 2, F_A = 1u << 3, F_TOPEN = 1u << 4,
  F_TCLOSE = 1u << 5, F_TBOARD = 1u << 6, F_CAP = 1u << 7, F_POS = 1u << 8, F_NEXT = 1u << 9,
  F_DIR = 1u << 10, F_LOAD = 1u << 11, F_STOPS = 1u << 12,
};
const unsigned kHelloCar = F_ID | F_FLOORS | F_V | F_A | F_TOPEN | F_TCLOSE | F_TBOARD | F_CAP;
const unsigned kAllocCar = F_ID | F_POS | F_NEXT | F_DIR | F_LOAD | F_STOPS;
const long kFloorMax = 32767;
const long kCountMax = 32767;

// One car of the message: hello fills spec, alloc fills st.
struct CarMsg {
  CarSpec& spec;
  CarState& st;
  unsigned& seen;
};

// The parsed message. Static: about 10 KB, no heap (NFR-04).
struct Msg {
  char type[16];
  long n;
  bool has_n;
  long proto;
  bool has_proto;
  char method[32];
  bool has_method;
  long lobby;
  bool has_lobby;
  WeightedSettings weighted;  // hello: settings of the method `weighted`
  unsigned weighted_seen;
  Request req;
  unsigned req_seen;
  CarSpec specs[kMaxCars];
  CarState states[kMaxCars];  // contiguous: passed to allocate() as is
  unsigned seen[kMaxCars];
  int ncars;
  bool has_cars;
  bool oom;  // a limit was exceeded: answer out_of_memory
};

Msg g_msg;

// Reads a string; a string longer than the buffer is a limit (out_of_memory).
bool readId(JsonReader& r, char* out, size_t cap, Msg& m) {
  char buf[64];
  if (!r.readString(buf, sizeof buf)) return false;
  if (strlen(buf) >= cap) {
    m.oom = true;
    r.fail();
    return false;
  }
  strcpy(out, buf);
  return true;
}

bool readFloors(JsonReader& r, CarSpec& s, Msg& m) {
  s.nfloors = 0;
  if (!r.expect('[')) return false;
  if (r.consume(']')) return true;
  do {
    long f;
    if (!r.readInt(f, -kFloorMax, kFloorMax)) return false;
    if (s.nfloors >= kMaxFloors) {
      m.oom = true;
      r.fail();
      return false;
    }
    s.floors[s.nfloors++] = (int16_t)f;
  } while (r.consume(','));
  return r.expect(']');
}

bool readStops(JsonReader& r, CarState& c, Msg& m) {
  c.nstops = 0;
  if (!r.expect('[')) return false;
  if (r.consume(']')) return true;
  do {
    long f, d, on, off;
    if (!r.expect('[') || !r.readInt(f, -kFloorMax, kFloorMax) || !r.expect(',') ||
        !r.readInt(d, -1, 1) || !r.expect(',') || !r.readInt(on, 0, kCountMax) ||
        !r.expect(',') || !r.readInt(off, 0, kCountMax) || !r.expect(']'))
      return false;
    if (c.nstops >= kMaxStops) {
      m.oom = true;
      r.fail();
      return false;
    }
    c.stops[c.nstops++] = Stop{(int16_t)f, (int8_t)d, (int16_t)on, (int16_t)off};
  } while (r.consume(','));
  return r.expect(']');
}

bool readCar(JsonReader& r, CarMsg c, Msg& m) {
  c.seen = 0;
  if (!r.expect('{')) return false;
  if (r.consume('}')) return true;
  do {
    char key[32];
    if (!r.readString(key, sizeof key) || !r.expect(':')) return false;
    bool ok;
    long v;
    if (!strcmp(key, "id")) {
      ok = readId(r, c.spec.id, kIdLen, m);
      if (ok) memcpy(c.st.id, c.spec.id, kIdLen);
      c.seen |= F_ID;
    } else if (!strcmp(key, "floors")) {
      ok = readFloors(r, c.spec, m), c.seen |= F_FLOORS;
    } else if (!strcmp(key, "v")) {
      ok = r.readNumber(c.spec.v), c.seen |= F_V;
    } else if (!strcmp(key, "a")) {
      ok = r.readNumber(c.spec.a), c.seen |= F_A;
    } else if (!strcmp(key, "t_open")) {
      ok = r.readNumber(c.spec.t_open), c.seen |= F_TOPEN;
    } else if (!strcmp(key, "t_close")) {
      ok = r.readNumber(c.spec.t_close), c.seen |= F_TCLOSE;
    } else if (!strcmp(key, "t_board")) {
      ok = r.readNumber(c.spec.t_board), c.seen |= F_TBOARD;
    } else if (!strcmp(key, "cap")) {
      ok = r.readInt(c.spec.cap, 0, 1000000), c.seen |= F_CAP;
    } else if (!strcmp(key, "pos")) {
      ok = r.readNumber(c.st.pos), c.seen |= F_POS;
    } else if (!strcmp(key, "next")) {
      ok = r.readInt(c.st.next, -kFloorMax, kFloorMax), c.seen |= F_NEXT;
    } else if (!strcmp(key, "dir")) {
      ok = r.readInt(c.st.dir, -1, 1), c.seen |= F_DIR;
    } else if (!strcmp(key, "load")) {
      ok = r.readInt(v, 0, 1000000), c.st.load = v, c.seen |= F_LOAD;
    } else if (!strcmp(key, "stops")) {
      ok = readStops(r, c.st, m), c.seen |= F_STOPS;
    } else {
      ok = r.skipValue();
    }
    if (!ok) return false;
  } while (r.consume(','));
  return r.expect('}');
}

bool readReq(JsonReader& r, Msg& m) {
  m.req_seen = 0;
  if (!r.expect('{')) return false;
  if (r.consume('}')) return true;
  do {
    char key[32];
    if (!r.readString(key, sizeof key) || !r.expect(':')) return false;
    bool ok;
    if (!strcmp(key, "id")) ok = readId(r, m.req.id, kIdLen, m), m.req_seen |= 1;
    else if (!strcmp(key, "t")) ok = r.readNumber(m.req.t), m.req_seen |= 2;
    else if (!strcmp(key, "src")) ok = r.readInt(m.req.src, -kFloorMax, kFloorMax), m.req_seen |= 4;
    else if (!strcmp(key, "dst")) ok = r.readInt(m.req.dst, -kFloorMax, kFloorMax), m.req_seen |= 8;
    else ok = r.skipValue();
    if (!ok) return false;
  } while (r.consume(','));
  return r.expect('}');
}

bool readWeighted(JsonReader& r, Msg& m) {
  m.weighted_seen = 0;
  if (!r.expect('{')) return false;
  if (r.consume('}')) return true;
  WeightedSettings& w = m.weighted;
  do {
    char key[32];
    if (!r.readString(key, sizeof key) || !r.expect(':')) return false;
    bool ok;
    if (!strcmp(key, "floor_weight")) ok = r.readNumber(w.floor_weight), m.weighted_seen |= 1;
    else if (!strcmp(key, "cabin_weight")) ok = r.readNumber(w.cabin_weight), m.weighted_seen |= 2;
    else if (!strcmp(key, "allow_detour")) ok = r.readBool(w.allow_detour), m.weighted_seen |= 4;
    else if (!strcmp(key, "load_price")) ok = r.readNumber(w.load_price), m.weighted_seen |= 8;
    else ok = r.skipValue();
    if (!ok) return false;
  } while (r.consume(','));
  return r.expect('}');
}

bool readCars(JsonReader& r, Msg& m) {
  m.ncars = 0;
  if (!r.expect('[')) return false;
  if (r.consume(']')) return true;
  do {
    if (m.ncars >= kMaxCars) {
      m.oom = true;
      r.fail();
      return false;
    }
    if (!readCar(r, CarMsg{m.specs[m.ncars], m.states[m.ncars], m.seen[m.ncars]}, m)) return false;
    ++m.ncars;
  } while (r.consume(','));
  return r.expect(']');
}

bool readMsg(JsonReader& r, Msg& m) {
  m.has_n = m.has_proto = m.has_method = m.has_lobby = m.has_cars = m.oom = false;
  m.type[0] = '\0';
  m.req_seen = m.weighted_seen = 0;
  m.ncars = 0;
  if (!r.expect('{')) return false;
  if (r.consume('}')) return r.atEnd();
  do {
    char key[32];
    if (!r.readString(key, sizeof key) || !r.expect(':')) return false;
    bool ok;
    if (!strcmp(key, "type")) {
      ok = r.readString(m.type, sizeof m.type);
    } else if (!strcmp(key, "n")) {
      ok = r.readInt(m.n, 0, 2147483647L), m.has_n = ok;
    } else if (!strcmp(key, "proto")) {
      ok = r.readInt(m.proto, -2147483647L, 2147483647L), m.has_proto = true;
    } else if (!strcmp(key, "method")) {
      ok = r.readString(m.method, sizeof m.method), m.has_method = true;
    } else if (!strcmp(key, "lobby")) {
      ok = r.readInt(m.lobby, -kFloorMax, kFloorMax), m.has_lobby = true;
    } else if (!strcmp(key, "weighted")) {
      ok = readWeighted(r, m);
    } else if (!strcmp(key, "req")) {
      ok = readReq(r, m);
    } else if (!strcmp(key, "cars")) {
      ok = readCars(r, m), m.has_cars = true;
    } else {
      ok = r.skipValue();
    }
    if (!ok) return false;
  } while (r.consume(','));
  return r.expect('}') && r.atEnd();
}

// Writes a JSON string with quotes; IDs and names are ASCII.
size_t putString(char* out, size_t cap, size_t at, const char* s) {
  if (at < cap) out[at] = '"';
  ++at;
  for (; *s; ++s) {
    if (*s == '"' || *s == '\\') {
      if (at < cap) out[at] = '\\';
      ++at;
    }
    if (at < cap) out[at] = *s;
    ++at;
  }
  if (at < cap) out[at] = '"';
  return at + 1;
}

size_t finish(char* out, size_t cap, size_t len) {
  if (len >= cap) len = cap - 1;
  out[len] = '\0';
  return len;
}

size_t error(char* out, size_t cap, long n, const char* reason) {
  int len = snprintf(out, cap, "{\"type\":\"error\",\"n\":%ld,\"reason\":\"%s\"}", n, reason);
  return finish(out, cap, (size_t)len);
}

}  // namespace

size_t AllocationService::tooLong(char* out, size_t cap) { return error(out, cap, -1, "too_long"); }

size_t AllocationService::handleLine(const char* line, size_t len, char* out, size_t cap) {
  if (len + 1 > kMaxLine) return tooLong(out, cap);
  Msg& m = g_msg;
  JsonReader r(line, len);
  bool parsed = readMsg(r, m);
  long n = m.has_n ? m.n : -1;
  if (!parsed) return error(out, cap, m.oom ? n : -1, m.oom ? "out_of_memory" : "bad_message");
  if (!m.has_n) return error(out, cap, -1, "bad_message");

  if (!strcmp(m.type, "hello")) {
    if (!m.has_proto || !m.has_method || !m.has_lobby || !m.has_cars)
      return error(out, cap, n, "bad_message");
    if (m.proto != kProto) return error(out, cap, n, "bad_message");
    Method method = methodFromName(m.method);
    if (method == METHOD_UNKNOWN) {
      method_ = METHOD_UNKNOWN;
      return error(out, cap, n, "unknown_method");
    }
    for (int i = 0; i < m.ncars; ++i) {
      const CarSpec& s = m.specs[i];
      if ((m.seen[i] & kHelloCar) != kHelloCar || s.nfloors == 0 || !(s.v > 0.0) ||
          !(s.a > 0.0))
        return error(out, cap, n, "bad_message");
    }
    if (method == WEIGHTED) {
      const WeightedSettings& w = m.weighted;
      if (m.weighted_seen != 15 || !(w.floor_weight > 0.0) || !(w.cabin_weight > 0.0) ||
          !(w.load_price >= 0.0))
        return error(out, cap, n, "bad_message");
      settings_ = w;
    }
    for (int i = 0; i < m.ncars; ++i) {
      specs_[i] = m.specs[i];
      specs_[i].prepare();
    }
    nspecs_ = m.ncars;
    method_ = method;
    size_t at = (size_t)snprintf(out, cap, "{\"type\":\"ready\",\"n\":%ld,\"fw\":\"%s\",\"method\":",
                                 n, FW_VERSION);
    at = putString(out, cap, at, methodName(method_));
    if (at < cap) out[at] = '}';
    return finish(out, cap, at + 1);
  }

  if (!strcmp(m.type, "alloc")) {
    if (method_ == METHOD_UNKNOWN) return error(out, cap, n, "no_hello");
    if (m.req_seen != 15 || !m.has_cars) return error(out, cap, n, "bad_message");
    static const CarSpec* specOf[kMaxCars];
    const CarState* cars = m.states;
    for (int i = 0; i < m.ncars; ++i) {
      if ((m.seen[i] & kAllocCar) != kAllocCar) return error(out, cap, n, "bad_message");
      specOf[i] = nullptr;
      for (int j = 0; j < nspecs_; ++j)
        if (!strcmp(specs_[j].id, cars[i].id)) specOf[i] = &specs_[j];
      if (!specOf[i]) return error(out, cap, n, "bad_message");  // car not in hello
    }
    int chosen = allocate(method_, m.req, cars, specOf, m.ncars, settings_);
    if (chosen < 0) return error(out, cap, n, "bad_message");  // no car serves both floors
    ++allocations_;
    size_t at = (size_t)snprintf(out, cap, "{\"type\":\"result\",\"n\":%ld,\"elevator_id\":", n);
    at = putString(out, cap, at, cars[chosen].id);
    if (at < cap) out[at] = '}';
    return finish(out, cap, at + 1);
  }
  return error(out, cap, n, "bad_message");
}

}  // namespace alloc
