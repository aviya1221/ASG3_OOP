// The choice of the car, in C++ for speed: DCS of liftsim plus our load price (0 = DCS).
//
// A copy of `_plan` (external/liftsim/liftsim/sim.py) and `_alloc_dcs` (ours.py) for
// passengers who are all equal. Every quantity is a double and every sum keeps Python's
// order of operations, so the chosen car is the same one; test_fast.py checks it.
// Build with -ffp-contract=off (no fused multiply-add). The command is in fast.py.
// The ESP32 compiles this same file, with smaller tables (firmware/lib/choose/service.cpp).
#include <limits>

#ifndef CORE_LEVELS
#define CORE_LEVELS 128
#define CORE_CARS 32
#define CORE_ITEMS 8192
#endif

namespace {

enum Status { IDLE, MOVING, OPENING, TRANSFER, CLOSING };   // the numbers of sim.py
const int MAX_LEVELS = CORE_LEVELS, MAX_CARS = CORE_CARS, MAX_ITEMS = CORE_ITEMS;

struct Item {          // people who board together, or who leave together
  bool pickup;
  int floor, dir, people;
  int first, last;     // pickup only: the drop-offs of these people are items first .. last-1
};

struct Plan {
  int n;                      // number of visited items
  int order[MAX_ITEMS];       // the items in the order of the visits
  bool seen[MAX_ITEMS];
  double at[MAX_ITEMS];       // time of the visit
  int load_x;                 // load after the new passenger boards, -1 if never
};

struct Car {
  int status, floor, dir, serve, s, target, load, queue;
  double t0, door_t;
  int people;                 // on board or waiting for this car
  int start;                  // items 0 .. start-1 are known now; the others start at a pickup
  int n;                      // number of items; n and n+1 are kept for the new passenger
  Item item[MAX_ITEMS];
  bool planned;
  Plan plan;                  // without the new passenger
  double end;
};

struct Core {
  int nlev, ncars, cap;
  double t_open, t_close, t_p;
  double tf[MAX_LEVELS], ds[MAX_LEVELS];
  Car car[MAX_CARS];
  Plan with_new;
  int head[MAX_LEVELS], tail[MAX_LEVELS], next[MAX_ITEMS], keep[MAX_ITEMS];
};

int dist(int a, int b) { return a > b ? a - b : b - a; }

int advanced_floor(const Core& k, const Car& c, double now) {
  double elapsed = now - c.t0;
  for (int f = c.s + c.dir; f != c.target; f += c.dir)
    if (elapsed <= k.ds[dist(f, c.s)]) return f;
  return c.target;
}

// The time at which the car reaches each of its stops (`_plan`).
void make_plan(Core& k, const Car& c, double now, bool with_new, Plan& p) {
  const Item* item = c.item;
  const int x = c.n;                                // the pickup of the new passenger
  const int items = c.n + (with_new ? 2 : 0);
  p.n = 0;
  p.load_x = -1;
  for (int i = 0; i < items; i++) p.seen[i] = false;
  for (int f = 0; f < k.nlev; f++) k.head[f] = -1;

  int pending = 0;                                  // items that wait for a visit
  auto push = [&](int i) {
    int f = item[i].floor;
    k.next[i] = -1;
    if (k.head[f] < 0) k.head[f] = i; else k.next[k.tail[f]] = i;
    k.tail[f] = i;
    pending++;
  };
  int load = c.load;
  auto visit = [&](int i, double t) { p.seen[i] = true; p.at[i] = t; p.order[p.n++] = i; };
  auto board = [&](int i) {
    load += item[i].people;
    if (i == x) p.load_x = load;
    for (int j = item[i].first; j < item[i].last; j++) push(j);
  };
  auto any_beyond = [&](int from, int d) {
    for (int f = from + d; f >= 0 && f < k.nlev; f += d) if (k.head[f] >= 0) return true;
    return false;
  };

  for (int i = 0; i < c.start; i++) push(i);
  if (with_new) push(x);

  int pos, d;
  double time = now;
  bool flying = false, allow = true;
  if (c.status == MOVING) {
    pos = advanced_floor(k, c, now);
    d = c.dir;
    flying = true;
  } else if (c.status == IDLE) {
    pos = c.floor;
    d = c.dir;
  } else {
    pos = c.floor;
    d = c.serve;
    if (c.status == OPENING) {
      int est = c.queue;
      for (int i = 0; i < c.start; i++)
        if (!item[i].pickup && item[i].floor == pos) est += item[i].people;
      time = c.door_t + est * k.t_p + k.t_close;
    } else if (c.status == TRANSFER) {
      time = c.door_t + k.t_close;
    } else {
      time = c.door_t;
    }
#ifdef LEAVING_ONCE                                 // only for the check in opening.py
    if (c.status == OPENING) {                      // who gets out now is not a later stop as well
      int i = k.head[pos];
      k.head[pos] = -1;
      while (i >= 0) {
        int following = k.next[i];
        pending--;
        if (item[i].pickup) push(i); else load -= item[i].people;
        i = following;
      }
    }
#endif
    if (d != 0 && c.status != CLOSING) {            // who boards in the current stop
      int i = k.head[pos];
      k.head[pos] = -1;
      while (i >= 0) {
        int following = k.next[i];
        pending--;
        if (item[i].pickup && item[i].dir == d) { visit(i, now); board(i); } else push(i);
        i = following;
      }
    }
    allow = c.status == CLOSING;
  }

  int loops = 0;
  while (pending && loops < 8) {
    if (d == 0) {                                   // towards the nearest stop, the lower on ties
      int f0 = -1;
      for (int r = 0; f0 < 0; r++) {
        if (pos - r >= 0 && k.head[pos - r] >= 0) f0 = pos - r;
        else if (pos + r < k.nlev && k.head[pos + r] >= 0) f0 = pos + r;
      }
      if (f0 == pos) {
        d = 1;
        for (int i = k.head[pos]; i >= 0; i = k.next[i])
          if (item[i].pickup) { d = item[i].dir; break; }
      } else {
        d = f0 > pos ? 1 : -1;
      }
    }
    int nf = -1, far = -1;                          // the next stop in this direction
    for (int f = allow ? pos : pos + d; f >= 0 && f < k.nlev && nf < 0; f += d) {
      if (k.head[f] < 0) continue;
      far = f;
      for (int i = k.head[f]; i >= 0; i = k.next[i])
        if (!item[i].pickup || item[i].dir == d) { nf = f; break; }
    }
    if (far < 0) {
      if (flying) { time = c.t0 + k.tf[dist(pos, c.s)]; flying = false; }
      d = -d;
      allow = true;
      loops++;
      continue;
    }
    if (nf < 0) nf = far;
    if (flying) { time = c.t0 + k.tf[dist(nf, c.s)]; flying = false; }
    else if (nf != pos) time += k.tf[dist(nf, pos)];

    int first = k.head[nf], served = 0, nkeep = 0;
    k.head[nf] = -1;
    for (int i = first; i >= 0; i = k.next[i]) {
      pending--;
      if (item[i].pickup) continue;
      visit(i, time);
      served += item[i].people;
      load -= item[i].people;
    }
    for (int i = first; i >= 0; i = k.next[i]) {
      if (!item[i].pickup) continue;
      if (item[i].dir != d) { k.keep[nkeep++] = i; continue; }
      visit(i, time);
      served += item[i].people;
      board(i);
    }
    bool beyond = any_beyond(nf, d), reverse = false;
    if (nkeep && !beyond) {                         // the last stop: the car turns round here
      for (int j = 0; j < nkeep; j++) {
        visit(k.keep[j], time);
        served += item[k.keep[j]].people;
        board(k.keep[j]);
      }
      nkeep = 0;
      reverse = true;
    }
    for (int j = 0; j < nkeep; j++) push(k.keep[j]);
    time += k.t_open + k.t_close + k.t_p * served;
    pos = nf;
    allow = false;
    if (reverse || !beyond) {
      d = -d;
      allow = !reverse && k.head[nf] >= 0;
    }
  }
}

// When the doors close after the last planned stop (`_route_end`).
double route_end(const Core& k, const Car& c, const Plan& p, double now) {
  if (p.n == 0) return now;
  double last = p.at[p.order[0]];
  for (int j = 1; j < p.n; j++) if (p.at[p.order[j]] > last) last = p.at[p.order[j]];
  int moving = 0;
  for (int j = 0; j < p.n; j++) if (p.at[p.order[j]] == last) moving += c.item[p.order[j]].people;
  return last + k.t_open + k.t_p * moving + k.t_close;
}

}  // namespace

#ifdef _WIN32
#define API extern "C" __declspec(dllexport)
#else
#define API extern "C" __attribute__((visibility("default")))
#endif

// The building. False if it does not fit in the tables.
static bool core_init(Core* k, int nlev, int ncars, int cap, double t_open, double t_close, double t_p,
                      const double* tf, const double* ds) {
  if (nlev > MAX_LEVELS || ncars > MAX_CARS) return false;
  k->nlev = nlev; k->ncars = ncars; k->cap = cap;
  k->t_open = t_open; k->t_close = t_close; k->t_p = t_p;
  for (int i = 0; i < nlev; i++) { k->tf[i] = tf[i]; k->ds[i] = ds[i]; }
  return true;
}

API void* core_new(int nlev, int ncars, int cap, double t_open, double t_close, double t_p,
                   const double* tf, const double* ds) {
  Core* k = new Core();
  if (core_init(k, nlev, ncars, cap, t_open, t_close, t_p, tf, ds)) return k;
  delete k;
  return nullptr;
}

API void core_free(void* core) { delete static_cast<Core*>(core); }

// The state of one car. v = status, floor, dir, serve, s, target, load, queue, pickups;
// then the riders per target floor; then for each pickup: floor, dir, people and the target
// floor of each of them. With counted = true (the ESP32) the people of a pickup are given as
// groups instead: the number of groups, then target floor and people of each group, in the
// order in which the floors first appear. Returns 0, or 1 if the car has too many stops.
static int read_car(void* core, int index, const int* v, double t0, double door_t, bool counted) {
  Core& k = *static_cast<Core*>(core);
  Car& c = k.car[index];
  c.status = v[0]; c.floor = v[1]; c.dir = v[2]; c.serve = v[3]; c.s = v[4]; c.target = v[5];
  c.load = v[6]; c.queue = v[7];
  int pickups = v[8];
  c.t0 = t0;
  c.door_t = door_t;
  c.planned = false;
  c.people = c.load;
  v += 9;
  int n = 0, riders = 0;
  for (int f = 0; f < k.nlev; f++) riders += v[f] != 0;
  if (riders + pickups + 2 > MAX_ITEMS) return 1;   // two items are kept for the new passenger
  for (int f = 0; f < k.nlev; f++) if (v[f]) c.item[n++] = {false, f, 0, v[f], 0, 0};
  v += k.nlev;
  c.start = n + pickups;
  int drop = c.start;
  for (int j = 0; j < pickups; j++) {
    int floor = v[0], dir = v[1], people = v[2];
    v += 3;
    int where[MAX_LEVELS];
    for (int f = 0; f < k.nlev; f++) where[f] = -1;
    int first = drop;
    int groups = counted ? *v++ : people;
    for (int p = 0; p < groups; p++) {              // one item per target floor, in order
      int g = *v++;
      if (where[g] < 0) {
        if (drop + 3 > MAX_ITEMS) return 1;
        where[g] = drop;
        c.item[drop++] = {false, g, 0, 0, 0, 0};
      }
      c.item[where[g]].people += counted ? *v++ : 1;
    }
    c.item[n++] = {true, floor, dir, people, first, drop};
    c.people += people;
  }
  c.n = drop;
  return 0;
}

API int core_car(void* core, int index, const int* v, double t0, double door_t) {
  return read_car(core, index, v, t0, door_t, false);
}

// The car for a passenger from src to dst (`_alloc_dcs`). core_car must have been called for
// every car that changed, and for all of them when the time has changed.
API int core_choose(void* core, double now, int src, int dst, int exclude, double load_price) {
  Core& k = *static_cast<Core*>(core);
  int people = 0;
  for (int i = 0; i < k.ncars; i++) people += k.car[i].people;
  double mu = load_price * people / k.ncars;
  int best = -1;
  double best_cost = std::numeric_limits<double>::infinity();
  for (int i = 0; i < k.ncars; i++) {
    if (i == exclude && k.ncars > 1) continue;
    Car& c = k.car[i];
    if (!c.planned) {
      make_plan(k, c, now, false, c.plan);
      c.end = route_end(k, c, c.plan, now);
      c.planned = true;
    }
    const int x = c.n;
    c.item[x] = {true, src, dst > src ? 1 : -1, 1, x + 1, x + 2};
    c.item[x + 1] = {false, dst, 0, 1, 0, 0};
    const Plan& before = c.plan;
    Plan& after = k.with_new;
    make_plan(k, c, now, true, after);

    double pickup = after.seen[x] ? after.at[x] : now + 1e4;
    double cost = (after.seen[x + 1] ? after.at[x + 1] : pickup + 1e4) - now;
    for (int j = 0; j < before.n; j++) {
      int s = before.order[j];
      double t_old = before.at[s], t_new = after.seen[s] ? after.at[s] : t_old;
      if (t_new > t_old) cost += c.item[s].people * (t_new - t_old);
    }
    cost += mu * (route_end(k, c, after, now) - c.end);
    if (after.load_x < 0 || after.load_x > k.cap) cost += 600.0;
    cost += 1e-6 * i;
    if (cost < best_cost) { best = i; best_cost = cost; }
  }
  return best;
}
