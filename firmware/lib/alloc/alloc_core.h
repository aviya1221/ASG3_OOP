// Allocation methods of doc 07, ported from app/elevator_sim/route.py, allocation.py
// and weighted.py (S11 decision: a C++ port, checked against the PC on every request).
//
// Rules that keep the answer equal to the PC's (ADR-5, NFR-03):
//  * every quantity is a double (64-bit) and every expression keeps Python's
//    order of operations; build with -ffp-contract=off (no fused multiply-add);
//  * cars are scored in the order of the alloc message; a car wins only if its
//    score is lower by more than COST_EPS, so ties go to the car listed first.
// No heap: every array has a fixed size (limits below); a message over a limit
// is answered with error "out_of_memory".
#pragma once
#include <stdint.h>

namespace alloc {

const int kMaxCars = 8;
const int kMaxFloors = 64;              // served floors per car
const int kMaxStops = 2 * kMaxFloors;   // a stop is (floor, direction)
const int kIdLen = 16;                  // car / request ID, NUL included
const int kTable = 32;                  // entries of the tables of PreparedSpec
const double kCostEps = 1e-6;           // seconds (ADR-5)

enum Method { NEAREST_CAR = 0, ETA = 1, BEST_INSERTION = 2, WEIGHTED = 3, METHOD_UNKNOWN = -1 };
Method methodFromName(const char* name);
const char* methodName(Method m);

struct Stop {        // [floor, dir, on, off] of the alloc message
  int16_t floor;
  int8_t dir;
  int16_t on;
  int16_t off;
};

struct CarSpec {     // from hello
  char id[kIdLen];
  int16_t floors[kMaxFloors];
  int nfloors;
  double v, a, t_open, t_close, t_board;
  long cap;
  bool serves(int floor) const;
  double travelTime(double from, double to) const;
};

// CarSpec with tables for `weighted`, which scores hundreds of routes per decision: the
// ESP32 computes doubles in software. Same expressions as without them, so same bits.
struct PreparedSpec : CarSpec {
  double travel_s[kTable];  // travelTime over d whole floors
  double dwell_s[kTable];   // door time of a stop where k passengers board or leave
  void prepare(const CarSpec& spec);
  double travelFloors(int from, int to) const;
  double dwell(int people) const;
};

struct CarState {    // from alloc
  char id[kIdLen];
  double pos;
  long next, dir, load;
  Stop stops[kMaxStops];
  int nstops;
};

struct Request {
  char id[kIdLen];
  double t;
  long src, dst;
};

struct WeightedSettings {  // from hello (WeightedConfig in config.py)
  double floor_weight, cabin_weight, load_price;
  bool allow_detour;
};

// Index of the chosen car in `cars`, or -1 if no car serves both floors.
// specOf[i] is the spec of cars[i]. `ws` is read only by WEIGHTED.
int allocate(Method m, const Request& r, const CarState* cars, const PreparedSpec* const* specOf,
             int ncars, const WeightedSettings& ws);

// Exposed for tests: the score of giving r to one car, and whether it fits.
double evaluate(Method m, const Request& r, const CarState& car, const CarSpec& spec,
                bool& feasible);
double evaluateWeighted(const Request& r, const CarState& car, const PreparedSpec& spec,
                        const WeightedSettings& ws, double mu, bool& feasible);
double loadPrice(const WeightedSettings& ws, const CarState* cars, int ncars);  // mu

}  // namespace alloc
