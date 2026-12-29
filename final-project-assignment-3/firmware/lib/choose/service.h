// One JSON line in, one JSON line out: the board's side of the choice of the car.
//
//   {"type":"hello","n":0,"proto":1,"nlev":11,"cars":3,"cap":13,"t_open":..,"t_close":..,"t_p":..,
//    "price":0.15,"tf":[..],"ds":[..]}
//        -> {"type":"ready","n":0,"fw":"1.0.0"}
//   {"type":"choose","n":7,"now":..,"src":0,"dst":6,"not":-1,"cars":[[t0,door_t,v..],..]}
//        -> {"type":"result","n":7,"car":2}
//   anything else -> {"type":"error","n":7,"reason":".."}
//
// "price" selects the method: 0 is DCS of the paper, above 0 is our method. "not" is a car
// that may not be chosen, or -1. The numbers of a car are those of `read_car` in core.cpp
// (counted form), but the riders are pairs too: status, floor, dir, serve, s, target, load,
// queue, pickups, number of rider floors, (floor, people).., then for every pickup: floor,
// dir, people, groups, (floor, people)..
// Every message holds the whole state, so a repeated message gives the same answer.
#pragma once
#include <stddef.h>

namespace choose {

#define CHOOSE_FW_VERSION "1.0.0"
const int kProto = 1;
const size_t kMaxLine = 4096;        // bytes per line, "\n" included
const size_t kMaxReply = 128;

class Service {
 public:
  // Handles one line (without its "\n"). Writes the reply, without "\n", into out (at least
  // kMaxReply bytes) and returns its length.
  size_t handleLine(const char* line, size_t len, char* out);
  // The reply to a line that did not fit in the line buffer.
  static size_t tooLong(char* out);
  unsigned long choices() const { return choices_; }
  static size_t tableBytes();        // static memory of the calculation

 private:
  bool ready_ = false;
  double price_ = 0.0;
  unsigned long choices_ = 0;
};

}  // namespace choose
