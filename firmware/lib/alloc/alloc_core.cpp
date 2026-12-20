// Port of app/elevator_sim/route.py (plan_insertion, apply_insertion) and
// allocation.py (stop_times, the three scores, the decision loop). Function names
// and comments follow the Python so the two can be read side by side.
#include "alloc_core.h"

#include <math.h>
#include <string.h>

namespace alloc {

static const char* const kMethodNames[] = {"nearest_car", "eta", "best_insertion"};

Method methodFromName(const char* name) {
  for (int i = 0; i < 3; ++i)
    if (strcmp(name, kMethodNames[i]) == 0) return (Method)i;
  return METHOD_UNKNOWN;
}

const char* methodName(Method m) { return m >= 0 && m < 3 ? kMethodNames[m] : ""; }

bool CarSpec::serves(int floor) const {
  for (int i = 0; i < nfloors; ++i)
    if (floors[i] == floor) return true;
  return false;
}

// ElevatorSpec.travel_time: trapezoidal profile from rest to rest (doc 05).
double CarSpec::travelTime(double from, double to) const {
  double d = fabs(to - from);
  if (d <= 0.0) return 0.0;
  if (d >= v * v / a) return d / v + v / a;  // reaches full speed
  return 2.0 * sqrt(d / a);                  // triangular profile
}

// ---- route.py ------------------------------------------------------------------
struct Insertion {
  int i_on;
  bool join_on;
  int i_off;
  bool join_off;
};

// split_sweeps: stops[:a] is sweep 1, stops[a:b] sweep 2.
static void splitSweeps(const Stop* s, int n, int d, int& a, int& b) {
  a = 0;
  while (a < n && s[a].dir == d) {
    if (a > 0 && (s[a].floor - s[a - 1].floor) * d < 0) {
      b = a;
      return;
    }
    ++a;
  }
  b = a;
  while (b < n && s[b].dir == -d) ++b;
}

// The route as _place sees it: plain, or (_Shifted) after the pickup step.
struct View {
  const Stop* s;
  int i_on;
  bool join_on;
  bool shifted;
  int floorAt(int i) const {
    if (!shifted || join_on || i < i_on) return s[i].floor;
    return s[i - 1].floor;  // i == i_on is never searched (start = i_on + 1)
  }
};

// _place: position of floor in view[lo:hi], sorted in travel order of direction.
static void place(const View& v, int lo, int hi, int floor, int direction, int& idx, bool& join) {
  for (int i = lo; i < hi; ++i) {
    int f = v.floorAt(i);
    if (f == floor) {
      idx = i;
      join = true;
      return;
    }
    if ((f - floor) * direction > 0) {
      idx = i;
      join = false;
      return;
    }
  }
  idx = hi;
  join = false;
}

static Insertion planInsertion(const Stop* s, int n, int d, int g, int src, int dst) {
  int delta = dst > src ? 1 : -1;
  if (n == 0 || d == 0) return Insertion{n, false, n + 1, false};
  int a, b, lo, hi;
  splitSweeps(s, n, d, a, b);
  if (delta == d) {
    if ((src - g) * d >= 0) {
      lo = 0;  // sweep 1
      hi = a;
    } else {
      lo = b;  // sweep 3
      hi = n;
    }
  } else {
    lo = a;  // sweep 2
    hi = b;
  }
  Insertion ins;
  place(View{s, 0, true, false}, lo, hi, src, delta, ins.i_on, ins.join_on);
  int hi_after = hi + (ins.join_on ? 0 : 1);
  place(View{s, ins.i_on, ins.join_on, true}, ins.i_on + 1, hi_after, dst, delta, ins.i_off,
        ins.join_off);
  return ins;
}

static void insertAt(Stop* s, int* origin, int& m, int at, Stop q) {
  for (int i = m; i > at; --i) {
    s[i] = s[i - 1];
    origin[i] = origin[i - 1];
  }
  s[at] = q;
  origin[at] = -1;
  ++m;
}

// apply_insertion: new route (out, m stops) and pos_in_new for the old stops.
static void applyInsertion(const Stop* s, int n, const Insertion& ins, int src, int dst, Stop* out,
                           int& m, int* pos_in_new) {
  int origin[kMaxStops + 2];
  int8_t delta = dst > src ? 1 : -1;
  for (int i = 0; i < n; ++i) {
    out[i] = s[i];
    origin[i] = i;
  }
  m = n;
  if (ins.join_on) out[ins.i_on].on += 1;
  else insertAt(out, origin, m, ins.i_on, Stop{(int16_t)src, delta, 1, 0});
  if (ins.join_off) out[ins.i_off].off += 1;
  else insertAt(out, origin, m, ins.i_off, Stop{(int16_t)dst, delta, 0, 1});
  for (int i = 0; i < m; ++i)
    if (origin[i] >= 0) pos_in_new[origin[i]] = i;
}

// ---- allocation.py -------------------------------------------------------------
// stop_times: estimated arrival time at every stop (doc 07).
static void stopTimes(const CarSpec& spec, double position, const Stop* stops, int n, double t,
                      double* times) {
  double prev = position, dwell = 0.0, clock = t;
  for (int k = 0; k < n; ++k) {
    const Stop& q = stops[k];
    clock += dwell + spec.travelTime(prev, (double)q.floor);
    times[k] = clock;
    dwell = spec.t_open + spec.t_board * (double)(q.on + q.off) + spec.t_close;
    prev = (double)q.floor;
  }
}

static Stop g_new[kMaxStops + 2];
static int g_pos[kMaxStops];
static double g_told[kMaxStops];
static double g_tnew[kMaxStops + 2];

double evaluate(Method m, const Request& r, const CarState& car, const CarSpec& spec,
                bool& feasible) {
  int src = (int)r.src, dst = (int)r.dst;
  Insertion ins = planInsertion(car.stops, car.nstops, (int)car.dir, (int)car.next, src, dst);
  int mnew = 0;
  applyInsertion(car.stops, car.nstops, ins, src, dst, g_new, mnew, g_pos);
  int k_on = ins.i_on, k_off = ins.i_off;

  long load = car.load;
  for (int k = 0; k <= k_on; ++k) load += g_new[k].on - g_new[k].off;
  feasible = load <= spec.cap;

  if (m == NEAREST_CAR) {  // floors driven until the car stops at src
    double dist = 0.0, prev = car.pos;
    for (int k = 0; k <= k_on; ++k) {
      dist += fabs((double)g_new[k].floor - prev);
      prev = (double)g_new[k].floor;
    }
    return dist;
  }
  stopTimes(spec, car.pos, g_new, mnew, r.t, g_tnew);
  if (m == ETA) return g_tnew[k_on] + spec.t_open - r.t;  // doors open at src
  // BEST_INSERTION, ETD cost: new passenger's call -> arrival + delay to others
  stopTimes(spec, car.pos, car.stops, car.nstops, r.t, g_told);
  double cost = g_tnew[k_off] - r.t;
  for (int k = 0; k < car.nstops; ++k)
    cost += (double)car.stops[k].off * (g_tnew[g_pos[k]] - g_told[k]);
  return cost;
}

int allocate(Method m, const Request& r, const CarState* cars, const CarSpec* const* specOf,
             int ncars) {
  int best = -1, fallback = -1;
  double best_cost = INFINITY, fallback_cost = INFINITY;
  for (int i = 0; i < ncars; ++i) {  // message (= building) order
    const CarSpec& spec = *specOf[i];
    if (!(spec.serves((int)r.src) && spec.serves((int)r.dst))) continue;
    bool feasible;
    double cost = evaluate(m, r, cars[i], spec, feasible);
    if (feasible) {
      if (cost < best_cost - kCostEps) {
        best = i;
        best_cost = cost;
      }
    } else if (cost < fallback_cost - kCostEps) {
      fallback = i;
      fallback_cost = cost;
    }
  }
  return best >= 0 ? best : fallback;
}

}  // namespace alloc
