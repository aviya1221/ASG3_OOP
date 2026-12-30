// Port of app/elevator_sim/route.py (plan_insertion, apply_insertion, the free
// positions), allocation.py (stop_times, the three scores, the decision loop) and
// weighted.py. Function names and comments follow the Python so the two can be read
// side by side.
#include "alloc_core.h"

#include <math.h>
#include <string.h>

namespace alloc {

static const char* const kMethodNames[] = {"nearest_car", "eta", "best_insertion", "weighted"};
static const int kMethods = 4;

Method methodFromName(const char* name) {
  for (int i = 0; i < kMethods; ++i)
    if (strcmp(name, kMethodNames[i]) == 0) return (Method)i;
  return METHOD_UNKNOWN;
}

const char* methodName(Method m) { return m >= 0 && (int)m < kMethods ? kMethodNames[m] : ""; }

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

void PreparedSpec::prepare(const CarSpec& spec) {
  static_cast<CarSpec&>(*this) = spec;
  for (int d = 0; d < kTable; ++d) travel_s[d] = travelTime(0.0, (double)d);
  for (int k = 0; k < kTable; ++k) dwell_s[k] = t_open + t_board * (double)k + t_close;
}

// Between whole floors the time depends only on the distance, which is exact.
double PreparedSpec::travelFloors(int from, int to) const {
  int d = to > from ? to - from : from - to;
  return d < kTable ? travel_s[d] : travelTime((double)from, (double)to);
}

double PreparedSpec::dwell(int people) const {
  return people < kTable ? dwell_s[people] : t_open + t_board * (double)people + t_close;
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

// ---- weighted.py ---------------------------------------------------------------
// Python scores every route from its first stop. All routes of one car share their
// beginning with the planned route, and the sums run from the first stop to the last,
// so a Walk (the sums after some stops) can be kept and continued: the same additions
// in the same order, without repeating the shared ones.
struct Weights {  // normalize() and the gap of route_score
  double p_cabin, gap;
};

struct Walk {
  double clock, score;  // route_score: arrival at the last stop; score so far
  int floor, people;    // the last stop: its floor, on + off
  bool started;         // false: still at the car's position
  int load, peak;       // _peak: persons on board; highest since the pickup
  double wrong;         // wrong_way_floors so far (direction rule only)
  int aboard[3];        // passengers on board by direction, index dir + 1
};

struct Scorer {
  const CarState& car;
  const PreparedSpec& spec;
  Weights w;
  bool rule;  // allow_detour is off: wrong_way_floors is needed

  double coef(const Stop& q) const { return w.gap * (double)q.on + w.p_cabin * (double)q.off; }
  double legTo(const Walk& s, int floor) const {  // dwell + travel_time(prev, floor)
    return s.started ? spec.dwell(s.people) + spec.travelFloors(s.floor, floor)
                     : 0.0 + spec.travelTime(car.pos, (double)floor);
  }
  // Appends stop q; leg = legTo(s, q.floor), c = coef(q).
  void append(Walk& s, const Stop& q, double leg, double c) const {
    if (rule) {
      double move = (double)q.floor - (s.started ? (double)s.floor : car.pos);
      int against = s.aboard[move > 0 ? 0 : 2];
      if (against) s.wrong += fabs(move) * (double)against;
      s.aboard[q.dir + 1] += q.on - q.off;
    }
    s.clock += leg;
    s.score += s.clock * c;
    s.load += q.on - q.off;
    if (s.load > s.peak) s.peak = s.load;
    s.floor = q.floor;
    s.people = q.on + q.off;
    s.started = true;
  }
  void append(Walk& s, const Stop& q) const { append(s, q, legTo(s, q.floor), coef(q)); }
  // route_score of the walked route.
  double total(const Walk& s, double mu) const {
    if (!s.started) return 0.0;
    double end = s.clock + spec.t_open + spec.t_board * (double)s.people + spec.t_close;
    return s.score + mu * end;
  }
};

static double g_leg[kMaxStops];   // legTo of every planned stop
static double g_coef[kMaxStops];  // coef of every planned stop

static int sign(double x) { return (x > 1e-9) - (x < -1e-9); }  // EPS of route.py

// route_ok(mode "free"): it depends only on the pickup position.
static bool routeOk(const CarState& car, int i_on, bool join_on, int src) {
  if (car.nstops == 0) return true;
  bool new_first = i_on == 0 && !join_on;
  int head = car.stops[0].floor;
  if (new_first && fabs(car.pos - (double)head) <= 1e-9) return false;  // keep the open stop first
  double at = rint(car.pos);
  bool at_rest = fabs(car.pos - at) <= 1e-9 && (double)car.next == at;
  int first = new_first ? src : head;
  // moving: the first stop must still be ahead of the braking point
  return at_rest || sign((double)(first - car.next)) * car.dir >= 0;
}

double loadPrice(const WeightedSettings& ws, const CarState* cars, int ncars) {  // price
  long people = 0;
  for (int i = 0; i < ncars; ++i) {
    people += cars[i].load;
    for (int k = 0; k < cars[i].nstops; ++k) people += cars[i].stops[k].on;
  }
  return ws.load_price * (double)people / (double)ncars;
}

// best: the score of the cheapest insertion into this car, and whether it has room.
double evaluateWeighted(const Request& r, const CarState& car, const PreparedSpec& spec,
                        const WeightedSettings& ws, double mu, bool& feasible) {
  const double scale = 2.0 / (ws.floor_weight + ws.cabin_weight);  // normalize
  const double p_floor = ws.floor_weight * scale, p_cabin = ws.cabin_weight * scale;
  const Scorer sc{car, spec, Weights{p_cabin, p_floor - p_cabin}, !ws.allow_detour};
  const Stop* old = car.stops;
  const int n = car.nstops, src = (int)r.src, dst = (int)r.dst;
  const int8_t delta = dst > src ? 1 : -1;

  Walk start{0.0, 0.0, 0, 0, false, (int)car.load, 0, 0.0, {0, 0, 0}};
  for (int i = 0; i < n; ++i) start.aboard[old[i].dir + 1] += old[i].off - old[i].on;
  Walk planned = start;
  for (int i = 0; i < n; ++i) {
    g_leg[i] = sc.legTo(planned, old[i].floor);
    g_coef[i] = sc.coef(old[i]);
    sc.append(planned, old[i], g_leg[i], g_coef[i]);
  }
  const double base = sc.total(planned, mu);
  const double limit = planned.wrong;

  bool found = false, best_feasible = false;
  double best = 0.0;

  // s: the planned stops before the pickup; adds the pickup stop. `next`: the next old stop.
  auto pickup = [&](Walk s, int i_on, bool join_on, int& next) {
    Stop q{(int16_t)src, delta, 1, 0};
    if (join_on) {
      q = old[i_on];
      q.on += 1;
    }
    s.peak = 0;
    sc.append(s, q);
    next = i_on + (join_on ? 1 : 0);
    return s;
  };
  // One candidate: s is the route up to the drop-off, which goes before (or into) old[next].
  auto consider = [&](Walk s, int next, bool join_off) {
    bool fits = s.peak <= spec.cap;
    if (found && best_feasible && !fits) return;
    Stop q{(int16_t)dst, delta, 0, 1};
    if (join_off) {
      q = old[next++];
      q.off += 1;
    }
    sc.append(s, q);
    if (next < n) {
      sc.append(s, old[next], sc.legTo(s, old[next].floor), g_coef[next]);
      for (int k = next + 1; k < n; ++k) sc.append(s, old[k], g_leg[k], g_coef[k]);
    }
    if (sc.rule && s.wrong > limit + kCostEps) return;  // direction rule
    double score = sc.total(s, mu) - base;
    if (!found || fits != best_feasible || score < best - kCostEps) {
      found = true;
      best = score;
      best_feasible = fits;
    }
  };
  auto same = [&](int i, int floor) { return old[i].floor == floor && old[i].dir == delta; };

  // The position of the direction rule first, so a tie keeps it.
  Insertion ins = planInsertion(old, n, (int)car.dir, (int)car.next, src, dst);
  if (routeOk(car, ins.i_on, ins.join_on, src)) {
    int next;
    Walk s = start;
    for (int i = 0; i < ins.i_on; ++i) sc.append(s, old[i], g_leg[i], g_coef[i]);
    s = pickup(s, ins.i_on, ins.join_on, next);
    for (int at = ins.i_on + 1; at < ins.i_off; ++at, ++next)
      sc.append(s, old[next]);
    consider(s, next, ins.join_off);
  }
  // candidate_insertions: every pair of positions, joining a stop with the same floor
  // and direction instead of adding a twin next to it.
  Walk before = start;  // after the planned stops 0 .. i_on - 1
  for (int i_on = 0; i_on <= n; ++i_on) {
    if (i_on > 0) sc.append(before, old[i_on - 1], g_leg[i_on - 1], g_coef[i_on - 1]);
    bool join_on = i_on < n && same(i_on, src);
    if (!join_on && i_on > 0 && same(i_on - 1, src)) continue;
    if (!routeOk(car, i_on, join_on, src)) continue;
    int first;
    Walk s = pickup(before, i_on, join_on, first);
    for (int next = first;; ++next) {
      if (next < n && same(next, dst)) consider(s, next, true);
      else if (!(next > first && same(next - 1, dst))) consider(s, next, false);
      if (next == n) break;
      sc.append(s, old[next], next == first ? sc.legTo(s, old[next].floor) : g_leg[next],
                g_coef[next]);
    }
  }
  feasible = best_feasible;
  return best;
}

int allocate(Method m, const Request& r, const CarState* cars, const PreparedSpec* const* specOf,
             int ncars, const WeightedSettings& ws) {
  const double mu = m == WEIGHTED ? loadPrice(ws, cars, ncars) : 0.0;
  int best = -1, fallback = -1;
  double best_cost = INFINITY, fallback_cost = INFINITY;
  for (int i = 0; i < ncars; ++i) {  // message (= building) order
    const PreparedSpec& spec = *specOf[i];
    if (!(spec.serves((int)r.src) && spec.serves((int)r.dst))) continue;
    bool feasible;
    double cost = m == WEIGHTED ? evaluateWeighted(r, cars[i], spec, ws, mu, feasible)
                                : evaluate(m, r, cars[i], spec, feasible);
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
