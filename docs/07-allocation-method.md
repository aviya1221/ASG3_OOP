<!--
LECTURER GUIDELINES: ALLOCATION METHOD DESIGN (assignment brief, To Do 5; lecture 02a, slide 21 ADRs)
(Hidden on GitHub, visible when editing.)

Assignment To Do 5: "Design the allocation method."
It must solve the problem defined in docs/05-optimization-problem.md: online
allocation that minimizes the overall waiting time (call until destination).
Background (brief, feature 3, "AI and Traffic Algorithms"): software analyzes
passenger patterns, rush hours and peak traffic to assign the best car per request.
The method must also run on an ESP32 (To Do 11), so its time and memory must fit.

Required sections:
1. Baseline methods: at least one simple reference (e.g. nearest car, round robin)
   to compare against
2. Proposed method: the idea, in words
3. Cost function: how a candidate assignment is scored, in the notation of doc 05
4. Pseudocode: the decision procedure for one incoming request
5. Complexity and real-time budget: time and memory per decision, as a function
   of floors, elevators and pending requests
6. Microcontroller constraints: what changes (if anything) on the ESP32
7. Decisions: Architecture Decision Records, "### ADR-n: <title>" with context,
   decision, alternatives, consequences (lecture 02a, slide 21)
8. Evaluation plan: scenarios (morning up-peak, lunch, down-peak, uniform),
   metrics from doc 05, and how results are compared

FOR OUR PROJECT
The class repo (Q&A 1): https://github.com/aviya1221/ASG_3OOP_Algortihms collects
everyone's algorithms in a FirstName_LastName folder (code, short README with the
main idea and its time/space complexity, results).
-->

# Allocation Method — Ex3: Smart Elevator Allocation System

This document gives the method that solves the problem of [05-optimization-problem.md](05-optimization-problem.md) and uses its notation. It fixes the method names used in the run file (`allocator.method`) and behind `Allocator.allocate(request, state) → ElevatorId` ([06-design.md](06-design.md), EDD-Allocator). It realizes REQ-20..25.

**Official method.** `weighted` with the Balanced preset is the official method since 2026-12-23 (team decision, ADR-7). It extends Best Insertion, so `best_insertion` is described first. The ESP32 firmware has all four methods, and `config/run-hil.json` runs `weighted` on the board.

## Baseline Methods

All three methods (two baselines, one proposed) answer one request at a time, read only the request $r = (t_r, s_r, d_r)$ and the state $S(t_r)$, and are deterministic: the same input gives the same car, ties go to the car listed first in `building.elevators` (REQ-23). They consider only cars with $s_r, d_r \in F_e$ (doc 05 constraint 9). All three use the same **route model** (next section), so a difference in results comes from the scoring rule alone.

| Run-file name | Method | Score of car $e$ (lowest wins) | Why it is a baseline |
|---------------|--------|--------------------------------|----------------------|
| `nearest_car` | Nearest car, direction-aware | Floors the car must drive along its route until it stops at $s_r$ leaving in direction $\delta_r$ | The classic rule of conventional group control (Barney's "nearest car"; "NearestNeighbor" in [GHT07]); the simple reference the brief and REQ-24 ask for |
| `eta` | Estimated time of arrival at the caller | $\hat b_r - t_r$: estimated time until the car's doors open at $s_r$, including the door and boarding time of the stops before it | Uses the full time model, but only for the new passenger's floor wait. Comparing it with `best_insertion` shows what counting the ride and the delay to other passengers is worth |

`nearest_car` ignores stops and door times; `eta` ignores the ride to $d_r$ and the passengers already assigned. Both are cheaper than the proposed method, but neither scores the objective $W$.

## Proposed Method

**Best Insertion with an estimated-time-to-destination cost** (run-file name `best_insertion`, class `BestInsertionAllocator`).

**The method in one rule.** For each request $r = (t_r, s_r, d_r)$, when it arrives:

1. For every car $e$ that serves $s_r$ and $d_r$, insert a pickup stop at $s_r$ and a drop-off stop at $d_r$ into the car's route, at the one place the direction rule allows (Route model below).
2. Score the car with $\Delta W_e(r)$: the new passenger's estimated time from call to arrival, plus, for every passenger already assigned to $e$, how much later they now arrive.
3. Give $r$ to the car with the lowest score among the cars that are not full at $s_r$. The choice is final.

**What it is and what it is not.** It is a greedy heuristic: each decision is the best one for $W$ given what is known at $t_r$. It does not guarantee the minimum of $W$ over the whole run, and no online method can: the later requests are unknown when $r$ is allocated, and allocations are never revised (REQ-21). How far it is from the best possible $W$ is measured, not assumed (Evaluation Plan, item 5).

This is the greedy online form of the objective: each decision adds as little as possible to $W$, given what is known at $t_r$, and is never revised (REQ-21). The idea comes from two published methods built for exactly this setting:

- **Best Insertion (BI / CBI)** by Hiller and Tuchscherer [HT08], a destination-call group control designed to run on embedded elevator controllers (≤ 200 ms, ≤ 200 kB). It assigns every call immediately and finally, and a passenger who finds the car full re-enters the call, the same rules as our doc 05. A variant with restricted insertion positions (CBI) runs in commercial systems.
- **ETD (Estimated Time to Destination)** [Smi02], whose cost is the new passenger's time to destination plus the delay imposed on passengers already served by the car; it is still used in commercial systems and was the strongest of six classic baselines in [VF25].

**Insertion positions.** In [HT08] a call can be inserted at many positions of a free-form tour. In our model the direction rule of doc 05 (constraint 7) and the two-direction `StopList` of doc 06 fix the order of a car's stops, so each car has exactly one feasible position for $s_r$ and then one for $d_r$ (see Route model below). The search is therefore over cars, not over positions, which is also the restriction CBI uses to stay real-time.

**How grouping is rewarded (brief feature 1, REQ-15).** If car $e$ already stops at $s_r$ (or $d_r$) in the passenger's direction, inserting the request adds only one boarding time $\bar\beta_e$ there. A new stop instead costs the door times $\tau^{open}_e + \tau^{close}_e$, the boarding time and the braking and acceleration of an extra leg, and every passenger behind that stop pays that delay. Passengers going to the same floor therefore cost little in the same car, and passengers going to adjacent floors cost less than scattered ones, because the extra leg is short.

**Capacity.** A car whose predicted load would exceed its capacity at the new pickup is skipped (constraint 5), unless every car would; then the method still picks the lowest cost and the simulator handles a full car as a retry (doc 05 assumption 2). This is a feasibility filter, not a term in the cost.

## Cost Function

**Route model.** For car $e$ at time $t_r$ the state gives the position $f_e$, the direction $\mathit{dir}_e$, the nearest floor $g_e$ at which the car can still stop (taking braking distance into account) and the planned stops. Each stop is $q = (\text{floor}, \text{direction}, n^{on}_q, n^{off}_q)$: the passengers who board and leave there. Following the `StopList`, the stops are visited in three sweeps:

1. stops in the current direction at or beyond $g_e$, in travel order;
2. stops of the opposite direction, in travel order;
3. stops in the current direction behind $g_e$, in travel order.

An idle car has only sweep 1 and 2, built from the direction of its first stop. The pickup of $r$ goes into the first sweep whose direction is $\delta_r$ and that still reaches $s_r$; the drop-off goes into the same sweep, after $s_r$ (a passenger never rides the wrong way). If a stop with the same floor and direction exists there, the request joins it ($n^{on}$ or $n^{off}$ grows by one); otherwise a new stop is created.

**Route as a list.** The simulator keeps each car's stops as one list in visiting order, and the `alloc` message sends them in that order, so both sides recover the sweeps from the list instead of storing them: sweep 1 is the leading run of stops with direction $\mathit{dir}_e$, sweep 2 the following run with the opposite direction, sweep 3 the rest. When sweep 2 is empty, sweeps 1 and 3 have the same direction; sweep 1 then ends where the travel order breaks (the first stop of sweep 3 lies behind the last of sweep 1). $\mathit{dir}_e$ is the direction toward the first stop, or that stop's direction while the car stands at its floor (S8).

**Estimated stop times.** With $q_0 = f_e$ and stops $q_1, \dots, q_K$ of the route, the estimated arrival time at stop $k$ is

$$\hat T_k = \hat T_{k-1} + \delta^{dwell}_{k-1} + \tau_e(q_{k-1}, q_k), \qquad \hat T_0 = t_r, \quad \delta^{dwell}_0 = 0,$$

$$\delta^{dwell}_k = \tau^{open}_e + \bar\beta_e\,(n^{on}_k + n^{off}_k) + \tau^{close}_e,$$

where $\tau_e$ is the trapezoidal travel time of doc 05 (constraint 8) and $\bar\beta_e$ is the mean boarding time (`boarding_time_s.mean`); the allocator does not know the drawn boarding times (doc 05 assumption 4). The predicted load after stop $k$ is $\hat\ell_k = \ell_e + \sum_{j \le k} (n^{on}_j - n^{off}_j)$.

**Why only drop-off times matter.** Every term of $W$ is $a_p - t_p$, and $t_p$ is fixed. So the change of $W$ caused by inserting $r$ depends only on when passengers *arrive*: delaying a pickup matters only through the drop-off it delays. Let $\hat T_k$ be the stop times of car $e$ before the insertion and $\hat T'_k$ after it, and let $k^{off}_r$ be the stop where $r$ leaves. The cost of giving $r$ to $e$ is

$$\Delta W_e(r) = \underbrace{\big(\hat T'_{k^{off}_r} - t_r\big)}_{\text{new passenger: call to arrival}} \;+\; \underbrace{\sum_{k=1}^{K} n^{off}_k \,\big(\hat T'_{\pi(k)} - \hat T_k\big)}_{\text{delay to passengers already assigned to } e}$$

where $\pi(k)$ is the position of old stop $k$ in the new route. The first term is the estimate of $a_r - t_r$ (the objective term of $r$); the second is the estimated growth of the other terms of $W$ that belong to car $e$. Passengers of other cars are not affected, because cars are independent once allocations are fixed.

**Decision.**

$$e(r) = \operatorname*{arg\,min}_{e \in E_r} \Delta W_e(r), \qquad E_r = \{e : s_r, d_r \in F_e,\ \hat\ell^{\,\prime}_{k^{on}_r} \le C^{eff}_e\}$$

with $C^{eff}_e = \min\big(C_e, \lfloor W_e / w \rfloor\big)$ the capacity in persons and $\hat\ell'_{k^{on}_r}$ the predicted load after $r$ boards. If $E_r$ is empty, the minimum is taken over all cars that serve $s_r$ and $d_r$. Waiting and riding time have weight 1 each, as in doc 05; there is no fairness term (ADR-3). Different weights and routes with detours are decided in ADR-7; `best_insertion` as described here does not use them.

### Score of the `weighted` method

`weighted` (ADR-7) uses the same estimated stop times, but scores every insertion position instead of one, with the weights of doc 05. Let $\tilde P_{floor}$ and $\tilde P_{cabin}$ be the weights normalized to sum to 2. A passenger who is picked up at time $b$ and arrives at time $a$ adds $\tilde P_{floor}\,(b - t) + \tilde P_{cabin}\,(a - b)$. Summed over a route, the call times are constants, and what is left depends only on the boarding and leaving counts of each stop:

$$J(\sigma) = \sum_{k} (\hat T_k - t_r)\,\Big[(\tilde P_{floor} - \tilde P_{cabin})\, n^{on}_k + \tilde P_{cabin}\, n^{off}_k\Big]$$

The score of putting $r$ into car $e$ at position $i$ is

$$\Delta J_{e,i}(r) = J(\sigma'_{e,i}) - J(\sigma_e) + \mu\,\big(R'_{e,i} - R_e\big), \qquad \mu = \kappa \cdot \frac{1}{M} \sum_{e' \in E} \Big(\ell_{e'} + \sum_{k} n^{on}_{e',k}\Big)$$

- **$R$** is the car's remaining route time, until the doors close after its last stop (ADR-6, fourth experiment).
- **$\mu$ grows with the traffic.** The sum counts everyone on board or waiting, and $M$ is the number of cars. A longer route delays later callers. In an almost empty building there are few of them, so the price is near 0; in a busy one it is high. $\kappa$ is the run-file field `load_price`, 0.25 by default.
- **With equal weights** $\tilde P_{floor} = \tilde P_{cabin} = 1$, and for the same position $J(\sigma') - J(\sigma)$ is exactly $\Delta W_e(r)$ (TC-049).
- **Allowed positions.** The pickup comes before the drop-off, planned stops keep their order, a moving car can still stop at its first floor, and a car standing at its first stop serves it first. With the detour switch off, the insertion may also not add any floor of riding away from a target floor. A detour planned before the switch was turned off stays (UC-07, 3a).
- **Capacity.** The load must fit on every leg the new passenger rides. The end of the route always has room, so `weighted` does not send a passenger to a car that will be full.

## Pseudocode

The same procedure runs in `BestInsertionAllocator.allocate` on the PC and in `AllocationService` on the ESP32. `route`, `insert` and `stop_times` are shared by the first three methods; the baselines replace only the score. `weighted` runs on both sides too, with its own search over the positions.

```text
allocate(r, S):                               # r = (t, src, dst), S = state of all cars
    best, best_cost, fallback, fallback_cost = none, +inf, none, +inf
    for e in cars, in building order:
        if src not in F_e or dst not in F_e: continue
        old   = route(S_e)                    # stops in sweep order (Route model)
        new, k_on, k_off = insert(old, r)     # join or create pickup, then drop-off stop
        T_old = stop_times(e, S_e, old, t)
        T_new = stop_times(e, S_e, new, t)
        cost  = T_new[k_off] - t              # new passenger: call to arrival
        for k in 1..len(old):
            cost += old[k].off * (T_new[pos_in_new(k)] - T_old[k])   # delay to others
        if load_after(S_e, new, k_on) <= cap_e:
            if cost < best_cost - EPS:  best, best_cost = e, cost
        else:
            if cost < fallback_cost - EPS:  fallback, fallback_cost = e, cost
    return best if best is not none else fallback

stop_times(e, S_e, stops, t):                 # estimated arrival time at every stop
    T, prev, dwell = [], S_e.pos, 0
    clock = t
    for q in stops:
        clock += dwell + travel_time(e, prev, q.floor)        # trapezoid of doc 05
        T.append(clock)
        dwell = t_open_e + mean_boarding_e * (q.on + q.off) + t_close_e
        prev  = q.floor
    return T
```

`EPS` is $10^{-6}$ s and the strict `<` keeps the first car on ties (ADR-5). `insert` never removes or reorders existing stops (doc 05, insert-only $\sigma_e$). `pos_in_new(k)` is known from `insert`, because it shifts the old indexes by at most 2.

`weighted` keeps the loop over the cars and the tie rule, and replaces the cost of one car by a search over positions:

```text
price(S):  return load_price * sum(load + sum(q.on for q in stops) for each car) / number of cars

best_position(e, S_e, r, mu):
    old, base = route(S_e), J(old) + mu * route_time(old)
    best = none
    for ins in [direction-rule position] + all pairs (i_on < i_off):
        new = apply(old, ins)
        if the car cannot drive new from where it is: continue
        if not allow_detour and wrong_way_floors(new) > wrong_way_floors(old): continue
        fits  = highest load while r is on board <= cap_e
        score = J(new) + mu * route_time(new) - base
        if best is none or (fits and not best.fits)
           or (fits == best.fits and score < best.score - EPS):  best = (ins, score, fits)
    return best                               # the car then drives exactly this order
```

## Complexity and Real-Time Budget

Let $N$ = floors, $M$ = cars and $K_e$ = planned stops of car $e$. A car has at most one stop per floor per direction, so $K_e \le 2N$.

| Step, per request | Time | Memory |
|-------------------|------|--------|
| Build the route and insert $s_r, d_r$ for one car | $O(K_e)$ | $O(K_e)$ |
| Stop times before and after, cost sum | $O(K_e)$ | $O(K_e)$ |
| All cars | $O(\sum_e K_e) = O(M N)$ | $O(N)$ reused per car, plus the input state $O(M N)$ |

The work does not grow with the length of the request list or with the time of day: the method keeps nothing between requests (EDD-Allocator). This satisfies the bound stated in doc 05 (work grows only with $M$ and the assigned stops).

**`weighted`** tries every pair of positions: $O(K_e^2)$ candidates of $O(K_e)$ work, so $O(\sum_e K_e^3)$ time per request and $O(K_e)$ memory. The bound $K_e \le 2N$ does not hold for it, because with free positions a car can visit the same floor and direction twice; $K_e$ is then at most two stops per passenger of the car. In the evaluation runs the longest route had 22 stops (17 for `best_insertion`). A decision took about 2 ms on average in Python on the laptop with 7 runs in parallel, against 0.2 ms for `best_insertion`, and 88 ms at most. The C++ port shares the sums of routes that begin with the same stops, which lowers the work but not the bound. Measured on the ESP32 (S25): the slowest of 14,372 decisions took 5.31 ms, parsing included.

**Default building** (20 floors, 4 cars; the numbers below are for `best_insertion`): at most $4 \cdot 40 = 160$ stops, so about 320 stop-time evaluations, each one square root and a few additions. That is a few thousand floating-point operations per request.

- **PC:** microseconds per request. 1,000 requests add well under 1 s to a run, so the allocator does not threaten NFR-06; the simulation steps dominate.
- **ESP32** (240 MHz; 64-bit floats are computed in software, roughly 1 µs per operation as an estimate): about 1–3 ms per request in the worst case, inside the < 10 ms decision estimate of the doc 06 performance budget. Parsing the JSON line takes the same order of time. These numbers are estimates, not requirements. Measured on the board (S11b): the slowest of 43,956 decisions took 2.95 ms, parsing included.
- **Message size:** a stop is at most 14 characters (`[19,-1,12,12],`), so a car is at most about 600 characters and the default building's `alloc` message about 2.5 kB in the worst case, below the 4,096-byte line limit. In the scenarios a car has far fewer stops. The limit holds while $14 \cdot 2 N M + 200 \le 4096$, roughly $N M \le 135$; a larger building gets the `too_long` error and must raise the limit.
- **ESP32 memory:** two routes of at most $2N$ stops of about 16 bytes (floor, direction, two counts, one time) is about 1.3 kB, plus the parsed message (≤ 8 kB with a typical JSON library). This is within the 16 kB per request of the doc 06 budget.

## Microcontroller Constraints

The method is the same on the ESP32; nothing is simplified, so the board can return the same car as the PC (NFR-03). What the board needs:

- **Building parameters once, in `hello`:** per car the floors $F_e$, $v_e$, $\alpha_e$, $\tau^{open}_e$, $\tau^{close}_e$, the mean boarding time $\bar\beta_e$ and the capacity in persons $C^{eff}_e$ (computed by the PC from `max_persons`, `max_weight_kg` and the run file's passenger weight). For `weighted` also its four settings (ADR-7); $\mu$ is not sent, because the board computes it from every `alloc` message. These are kept between messages; nothing else is.
- **State per request, in `alloc`:** per car `pos`, `next`, `dir`, `load` and the stops as `[floor, dir, on, off]` (ADR-4). The PC builds this from its `StopList`, so the two sides plan with identical routes.
- **64-bit floats** and the same order of operations as the PC code (ADR-5).
- **No dynamic growth:** routes use fixed arrays, sized for 128 stops per car, so a long run cannot fragment memory. A message that does not fit gets `out_of_memory` or `too_long` (doc 06 error reasons).
- **What is estimated, not known:** boarding times (mean instead of the drawn values), the remaining dwell of a car whose doors are already open, and the speed of a moving car (the travel time from `pos` is computed as if from rest). These are the same on PC and ESP32, so they make the estimate less accurate but never make the two sides disagree.

## Decisions

### ADR-1: Best Insertion with an ETD cost as the proposed method

- **Context.** The method must minimize the total waiting time $W$ online, with final allocations (REQ-13, REQ-21, REQ-25), be deterministic (REQ-23), and run on an ESP32 with the same result as the PC (NFR-03). Of the brief's references, only two describe an algorithm: a standby-floor rule for idle cars [Tsa25] (it optimizes the wait until pickup, not until arrival, and is not destination dispatch) and a Deep Q-Learning controller [Cao22] that did not beat its hand-written baseline. The other links are overviews or product pages without an algorithm, or could not be opened.
- **Decision.** Best Insertion over cars with the ETD cost $\Delta W_e(r)$ (team decision, S7).
- **Alternatives.** (a) ETA only: cheaper, but ignores the ride and the delay to others, so it does not score $W$; kept as a baseline. (b) Genetic algorithms or other metaheuristics: they search over many assignments, need random choices or many iterations, and are hard to make identical on PC and ESP32. (c) Reinforcement learning: needs offline training and a model on the board; [VF25] gained about 10 % over ETD after 10 million training steps, and [Cao22] failed to beat its baseline. (d) Exact reoptimization (integer programming, [GHT07]): better schedules, but it moves earlier passengers to other cars, which REQ-21 forbids, and it does not fit a microcontroller.
- **Consequences.** The method is greedy: it may take a choice that a later request makes look bad, and it cannot repair it. It needs the per-stop passenger counts (ADR-4). It is close to methods used in practice [HT08, Smi02], which makes its results credible.

### ADR-2: Two baselines, nearest car and ETA

- **Context.** REQ-24 asks for at least one baseline; the evaluation must show both that the proposed method beats a simple rule and why.
- **Decision.** `nearest_car` (the usual reference) and `eta` (same time model as the proposed method, but scoring only the new passenger's floor wait) (team decision, S7).
- **Alternatives.** Round robin: trivial and easy to beat, so it adds little information. Collective control without destination input: needs hall calls without a target floor, which the request list does not have.
- **Consequences.** `eta` versus `best_insertion` isolates the value of counting the ride and the delay to others; `nearest_car` versus `best_insertion` shows the whole gain. All three share the route model, so they share code and tests.

### ADR-3: The cost is $\Delta W$ only, without a fairness term

- **Context.** Pure total-time methods can leave some passengers waiting long; [HT08] restricted insertion positions partly to keep maximum times down.
- **Decision.** The cost is exactly the estimated growth of $W$, with waiting and riding time weighted equally, as defined in doc 05 (team decision, S7).
- **Alternatives.** Add a penalty for long waits (for example the square of the waiting time, or a penalty above a threshold): lowers the maximum waiting time, but optimizes something other than the brief's objective and adds a weight that needs tuning.
- **Consequences.** The maximum and 95th-percentile waiting times are reported (doc 05 metrics) and discussed in the conclusion if they are poor; a fairness term can be added later as a new method name without changing the interface.

### ADR-4: Each stop carries its boarding and leaving counts (protocol version 2)

- **Context.** $\Delta W$ weights the delay at a stop by the number of passengers who leave there, and the dwell time by the number who board and leave. Protocol version 1 sends a stop only as a floor (doc 06).
- **Decision.** The state of a car lists its stops as `[floor, dir, on, off]` and adds `next` (the nearest floor where it can still stop); `hello` adds the mean boarding time and the capacity in persons. The protocol version becomes 2 (team decision, S7). The class contract is not changed: these are fields of our own PC ↔ ESP32 message and of the in-memory state.
- **Alternatives.** Assume one passenger per stop: no protocol change, but the cost undercounts grouped stops, which is exactly what destination grouping produces.
- **Consequences.** `alloc` messages grow (bound in the budget below). The simulator already knows these counts, because it keeps the passengers of every stop.

### ADR-5: Deterministic arithmetic on PC and ESP32

- **Context.** NFR-03 requires the ESP32 to choose the same car as the PC for every request. Two costs that differ only by rounding could pick different cars.
- **Decision.** Both sides compute in IEEE-754 64-bit floats with the same order of operations, and two costs closer than $10^{-6}$ s count as equal; the tie goes to the car listed first. No randomness is used.
- **Alternatives.** 32-bit floats (faster on the ESP32's float unit, but rounding differs from Python); integer milliseconds (exact, but the square root in $\tau_e$ needs care).
- **Consequences.** The firmware language chosen in S11 must offer 64-bit floats (C or C++ `double`; MicroPython's default 32-bit float is not enough). The HIL test compares every choice with the PC run and would show any remaining mismatch.

### ADR-6: Keep the direction rule instead of reordering a car's stops

- **Status.** The decision to forbid detours is superseded by ADR-7 (2026-12-23), after the client's clarification. The text below is kept as written at the time, because its experiments are the evidence ADR-7 builds on. `best_insertion` still follows the direction rule.
- **Context.** The brief fixes the objective but not how a car orders its stops. There are two ways to lower $W$ through the stop order $\sigma_e$ (doc 05):
  - **Keep the direction rule** (doc 05, constraint 7) and only insert new stops.
  - **Reorder the stops** so that waiting passengers are picked up sooner, even if a passenger on board is carried away from the target floor first.

  We compared our simulator with a classmate's that reorders, on their building and request list ([classmate-comparison.md](../results/evaluation/classmate-comparison.md)). Both chose the same elevator for all 251 requests. Their $W$ was 11 % lower, and the difference came only from the stop order. 64 of their 251 passengers were carried away from their target floor, and their longest trip took 392 s against our 290 s.
- **Decision.** Keep the direction rule and the insert-only $\sigma_e$: a passenger is never carried away from the target floor (team decision, after the comparison).
- **Alternatives.**
  - **Free reordering:** lower $W$ in that run, but passengers ride the wrong way, a few wait much longer, and every new call can postpone a passenger again. On the ESP32 it also means a search over positions, not only over cars.
  - **Reordering with a limit:** never against the direction of a passenger on board, but waiting passengers in any order and an empty car may turn around. This is the middle way, tested as an experiment (below).
- **Consequences.**
  - **Lost $W$:** part of the possible gain in $W$ is given up, and the conclusion says so.
  - **Simpler method:** each car keeps one insertion position, which keeps the method within the ESP32 budget, and stops already promised do not move.
  - **Fairness:** the cost is still $\Delta W$ only (ADR-3). The direction rule is what keeps the worst rides short.
- **Experiment.** `app/elevator_sim/reorder.py` (PC only, not in the registry) gives Best Insertion every insertion position, instead of the one the direction rule allows, and keeps the cheapest by the same $\Delta W$. It has two variants, run on the evaluation plan below and on the classmate building ([reorder.md](../results/evaluation/reorder.md)):
  - **`reorder_bounded`:** never against a rider's direction.
  - **`reorder_free`:** no direction limit at all.

  Neither is better than the direction rule:
  - **At 10 calls/min:** `reorder_free` lowers $W$ by 1 to 2.5 %, but carries 8 to 32 passengers per run the wrong way, and `reorder_bounded` changes $W$ by at most 1.2 %.
  - **At 20 calls/min:** they raise $W$ in 7 of the 8 cases, by up to 7.5 % (`reorder_bounded`) and 4.6 % (`reorder_free`), and the maximum time by up to 74 %.
  - **On the classmate building:** both are worse than `best_insertion`, with a maximum time of 536 s against 290 s.

  The choice is greedy: it inserts the new request where it costs least now and cannot move the stops already planned, so an early pickup out of travel order shapes the route that later requests must fit into. The classmate's gain therefore does not come from freer insertion positions alone. It probably comes from re-planning the whole route, which this experiment does not test.
- **Second experiment: whole-route re-planning.** `app/elevator_sim/replan.py` (PC only, not in the registry) re-orders every stop not yet served each time a request is offered to a car. It keeps the stop whose doors are open first, never moves a car against a rider's direction, takes out every waiting passenger and puts them back one by one at their cheapest position (three insertion orders), then makes one improvement pass. Routes are scored with the doc 05 objective, the sum of the estimated drop-off times, and the dispatch cost is the change of that sum. Results on the same 80 runs and the classmate building ([replan.md](../results/evaluation/replan.md)):
  - **At 10 calls/min:** $W$ changes by -1.0 % to +0.1 %, but the maximum time grows by up to 32 %.
  - **At 20 calls/min:** $W$ is higher in all 4 scenarios, by 0.3 to 3.0 %, and the maximum time roughly doubles (+83 % to +121 %).
  - **On the classmate building:** $W$ +3.7 % and a maximum of 795 s against 290 s.

  No passenger rides the wrong way, and the ride time goes down, but the floor wait goes up. Every new call can move a waiting passenger back again, and the cost $\Delta W$ has no term for how long a passenger has already waited, so a few passengers wait very long, and the cars then fall behind in the real runs. The estimate improves at each request, but the result does not. Neither whole-route re-planning nor free insertion positions under the rider rule recover the classmate's 11 %: their gain comes from carrying riders the wrong way, which we do not accept. The decision stands.
- **Third experiment: reassignment and a long-wait penalty.** `app/elevator_sim/reassign.py` (PC only, not in the registry) tests two ideas from the literature, alone and together, on the same 80 runs and the classmate building ([reassign.md](../results/evaluation/reassign.md)). No passenger rides the wrong way in any run.
  - **`reassign`:** Best Insertion as today, then every waiting passenger is offered again to all cars, still with the direction rule. A passenger moves only if the estimated $W$ goes down, and no longer once the car brakes for their floor ([KONE, "The Elevator Dispatching Problem"](https://sal.aalto.fi/publications/pdf-files/ejor2016_public.pdf)).
  - **`replan_l<λ>`:** whole-route re-planning, with $\lambda \cdot \sum (\text{floor wait})^2$ added to the score of a route (as in patent US 7,475,757), so a passenger who has waited long is expensive to move back.
  - **`both_l<λ>`:** the two together.

  The table gives the change against `best_insertion`. $W$ is summed over the 40 runs of each load, and never includes the penalty. The maximum time is the range over the 4 scenarios.

  | Method | $W$, 10 calls/min | $W$, 20 calls/min | Maximum time, 20 calls/min | $W$, classmate building |
  |--------|------:|------:|------:|------:|
  | `reassign` | -3.5 % | -7.1 % | +12 % to +52 % | -2.1 % |
  | `replan`, $\lambda$ = 0.005 / s | -1.2 % | -2.2 % | -5 % to +18 % | +1.6 % |
  | `replan`, $\lambda$ = 0.02 / s | -2.0 % | -0.8 % | -7 % to +4 % | +1.8 % |
  | both, $\lambda$ = 0.005 / s | -4.0 % | -8.9 % | -21 % to -4 % | +4.2 % |
  | both, $\lambda$ = 0.02 / s | -4.1 % | -7.2 % | -17 % to -9 % | +5.5 % |

  - **Reassignment is what lowers $W$:** at 20 calls/min `reassign` is better than `best_insertion` in all 40 runs. Alone, it makes the longest trips longer, because a passenger can be moved more than once.
  - **The penalty is what shortens the longest trips:** it removes most of the very long waits of `replan`, and together with reassignment both $W$ and the maximum time go down in all 4 scenarios at both loads ($\lambda$ = 0.005 / s).
  - **The gain depends on the building:** on the classmate building (one run, 2 elevators) at most 2 passengers changed car in these runs, and every method with re-planning is worse than `best_insertion`.
  - **Choice of $\lambda$:** the values were chosen in a pilot on two of the scenarios (seeds 1 and 2, which are also part of the 80 runs). There, 0.1 / s gave a higher $W$ than 0.005 / s in all 8 runs of the combined method, so it was left out.

  The direction rule stands: this gain does not need passengers riding the wrong way. Reassignment is rejected (team decision): once a passenger has been given a car, it does not change. Every allocation is final (doc 05, constraint 2), because in a destination-dispatch system the passenger has already been shown the car and may be walking to it. The `reassign` and `both` rows therefore only show what this promise costs in $W$. The penalty alone keeps the promise, but it gains only 1 to 2 % and is worse on the classmate building, so `best_insertion` stays the method.

- **Fourth experiment: a price for the work left to the car.** `app/elevator_sim/load_aware.py` (PC only, not in the registry) keeps every allocation final and the direction rule. $\Delta W$ counts only the passengers already known, but a longer route also delays later calls. The cost becomes $\Delta W_e(r) + \mu \cdot (R'_e - R_e)$, where $R_e$ and $R'_e$ are the car's remaining route time without and with $r$, until the doors close after its last stop ([load-aware.md](../results/evaluation/load-aware.md)).
  - **`load_m<μ>`:** Best Insertion with this cost.
  - **`replan_l0.005_m<μ>`:** the same price together with the whole-route re-planning and penalty of the third experiment, without reassignment.

  The values of $\mu$ come from pilots on seeds 11 to 15, not on the evaluation seeds 1 to 10: 0.5 was the best at 10 calls/min and 1 at 20 calls/min, and from 4 upwards $W$ was no longer clearly lower at any load. The table gives the change against `best_insertion` on the 80 runs, with $W$ summed over the 40 runs of each load and the maximum time as the range over the 4 scenarios.

  | Method | $W$, 10 calls/min | $W$, 20 calls/min | Maximum time, 10 calls/min | Maximum time, 20 calls/min |
  |--------|------:|------:|------:|------:|
  | `load`, $\mu$ = 0.5 | -3.6 % | -3.9 % | -13 % to -2 % | -13 % to -5 % |
  | `load`, $\mu$ = 1 | -1.1 % | -6.1 % | -10 % to +3 % | -16 % to -7 % |
  | `replan`, no price | -1.2 % | -2.2 % | -2 % to +6 % | -5 % to +18 % |
  | `replan`, $\mu$ = 0.5 | -3.7 % | -5.2 % | -11 % to -3 % | -12 % to +7 % |
  | `replan`, $\mu$ = 1 | -1.6 % | -6.3 % | -13 % to +5 % | -10 % to -7 % |

  - **The price lowers $W$ at call time:** with $\mu$ = 1 at 20 calls/min, `load` is better than `best_insertion` in all 40 runs. That is most of the 7.1 % that `reassign` gained, without moving a passenger to another car.
  - **One scenario gets worse:** in up-peak at 10 calls/min $W$ rises by 3.6 % ($\mu$ = 0.5) and 13.5 % ($\mu$ = 1), in all 10 runs. The floor wait gets shorter (13.7 s to 11.8 s with $\mu$ = 0.5), but the ride grows by more (23.9 s to 27.2 s).
  - **Re-planning adds little:** with the same $\mu$ it lowers $W$ by at most 1.3 percentage points more, and it needs the target floor of every passenger, which the `alloc` message does not carry. The price alone needs only data that the message already has.
  - **Floor ranges:** the building file sets which floors a car serves, not the method. On the classmate building 139 of the 251 requests can only use E1, so the price has almost nothing to choose ($W$ 0.0 % and +0.3 %). As a what-if, with both cars serving every floor, `best_insertion` goes from 25,473 s to 21,020 s (-17.5 %) and `load` with $\mu$ = 1 to 19,362 s. These what-if values cannot be compared with the classmate's result, which was made with the ranges.

  `best_insertion` stays the method. The price is the first change that lowers $W$ and the maximum times at the heavy load while keeping both promises (final allocation, no ride the wrong way), but it needs a tuned weight, makes light up-peak worse, and would have to be added to the firmware too. Adopting it would be a separate decision.

### ADR-7: Weights for the floor wait and the ride, and detours allowed as an option

- **Status.** Accepted; built on the PC, measured (S20) and adopted as the official method (team decision, 2026-12-23). It supersedes the decision of ADR-6 that a passenger is never carried away from the target floor. The ESP32 firmware has it since S25.
- **Context.** ADR-6 kept the direction rule as a comfort promise and accepted a higher $W$ for it. The client has since made clear that the official goal is the smallest $W$, also at the expense of the passenger in the car. The rule is our own addition, not part of the brief, so it can no longer be a fixed constraint. Buildings still differ in what they prefer: an office lobby in the morning needs short queues, a hospital needs calm rides.
- **Decision.**
  - **Two weights,** $P_{floor}$ and $P_{cabin}$, each from 0.1 to 1, score the floor wait and the time in the car (doc 05, "Weights as an operating preference"). The default is 0.5 / 0.5, which is exactly the official goal $W$. They are normalized to sum to 2.
  - **The direction rule becomes a switch** (`allow_detour`, doc 05 constraint 7). The default is on: a car may carry a passenger away from the target floor for a while if this lowers the score.
  - **A price for the car's remaining route time** ($\mu$, fourth experiment of ADR-6) is part of the score, because dropping the rule alone raised $W$ in most scenarios at the heavy load.
  - **Allocations stay final** (REQ-21): a passenger never changes car.
  - **$W$ is always reported without weights,** so runs with different settings can be compared.
- **Presets.** Four named settings cover the usual cases. The two unequal presets started at 1 / 0.4 and 0.4 / 1. In the tuning runs both raised $W$ above `best_insertion` in total over the scenarios at 10 calls/min, and 0.4 / 1 also at 20. With 0.6 instead of 0.4, $W$ stays below `best_insertion` at both loads.

  | Preset | $P_{floor}$ | $P_{cabin}$ | Detours | In practice |
  |--------|---:|---:|---------|-------------|
  | Balanced (official, default) | 0.5 | 0.5 | allowed | Every second counts the same; aims at the lowest total for everyone |
  | Clear the lobby | 1 | 0.6 | allowed | Morning in an office building: passengers are picked up sooner, rides get longer |
  | Smooth ride | 0.6 | 1 | not allowed | Hotel or hospital: whoever is in the car travels straight toward the target floor |
  | Classic | 0.5 | 0.5 | not allowed | The familiar behaviour of an elevator, close to `best_insertion` |

- **Alternatives.**
  - **Keep ADR-6:** no passenger rides the wrong way, but the design then forbids routes that the official goal prefers.
  - **Always allow detours, without a switch:** simpler, but a building where comfort matters more could not use the system.
  - **One slider for the ratio:** mathematically enough, since only the ratio matters. Two sliders were chosen because each one has a direct meaning for the user.
  - **Reassign waiting passengers:** the largest measured gain in ADR-6, but it breaks the promise that an allocation is final, so it stays rejected.
- **Consequences.**
  - **Comfort:** with detours on, some passengers ride the wrong way for a while. Their number and the maximum waiting time are reported next to $W$.
  - **Detours need the price:** in the first experiment of ADR-6, free insertion positions raised $W$ in most scenarios at 20 calls/min. The measurements below confirm this without a price and show a gain with it.
  - **Data:** the weighted score needs only the numbers of passengers who board and leave at each stop, which the `alloc` message already carries (ADR-4).
  - **More work per request:** the search covers insertion positions, not only cars. The bound is in Complexity and Real-Time Budget; it was measured on the ESP32 when the method was added to the firmware (S25).
- **Tuning of the load price** (seeds 11 to 15 only, Balanced weights, 40 runs per row; change of $W$ against `best_insertion`).

  | Price $\mu$ | 10 calls/min | 20 calls/min | Up-peak, 10 calls/min |
  |---|---:|---:|---:|
  | 0 (no price) | -2.0 % | +2.8 % | -1.5 % |
  | fixed 0.5 | -4.8 % | -3.8 % | +1.7 % |
  | fixed 1 | -2.5 % | -7.0 % | +10.8 % |
  | 0.2 × people per car | -5.3 % | -6.4 % | -1.6 % |
  | **0.25 × people per car** | **-5.4 %** | **-7.5 %** | **-1.0 %** |
  | 0.3 × people per car | -5.1 % | -7.9 % | +0.9 % |

  No fixed price is good at both loads. A price that grows with the number of people per car in the building is, with one parameter. 0.25 was chosen because it lowered $W$ in all 8 scenario × load cells of the tuning seeds.
- **Results** on the 80 evaluation runs (seeds 1 to 10) and the classmate building ([weighted.md](../results/evaluation/weighted.md)). $W$ is without weights, summed over the 40 runs of each load. Floor wait, ride and passengers carried away are means per run at 20 calls/min (about 1,211 passengers).

  | Method | $W$, 10/min | $W$, 20/min | Better runs of 80 | Floor wait | Ride | Carried away | Classmate building |
  |---|---:|---:|---:|---:|---:|---:|---:|
  | `best_insertion` | 0 | 0 | — | 39.0 s | 33.1 s | 0 | 25,473 s |
  | `load_m0.5` (ADR-6) | -3.6 % | -3.9 % | 68 | 35.8 s | 33.4 s | 0 | 0.0 % |
  | Balanced | -5.3 % | -7.2 % | 75 | 31.0 s | 35.9 s | 127 | -0.6 % |
  | Clear the lobby | -3.5 % | -5.5 % | 65 | 24.3 s | 43.8 s | 288 | +11.2 % |
  | Smooth ride | -2.1 % | -1.2 % | 63 | 39.6 s | 31.6 s | 0 | +9.1 % |
  | Classic | -4.0 % | -6.2 % | 72 | 32.8 s | 34.8 s | 0 | +1.8 % |

  - **Balanced lowers $W$ at both loads,** in all 40 runs at 20 calls/min and 35 of 40 at 10 calls/min. The mean of the maximum waiting time goes down in all 8 scenario × load cells, by 5 to 14 %.
  - **Most of the gain does not come from detours.** Classic, the same method without detours, already gives -4.0 % and -6.2 %. Detours add 1.3 and 1.0 percentage points, and carry 4 % (10 calls/min) and 11 % (20 calls/min) of the passengers away from their target floor for a while.
  - **Light up-peak stays the weak spot:** Balanced is 1.3 % above `best_insertion` there and better in only 5 of 10 runs. The 1.0 % gain of the tuning seeds did not repeat.
  - **The presets do what they promise, at a price in $W$ against Balanced:** Clear the lobby cuts the floor wait by 38 % against `best_insertion` at 20 calls/min, and Smooth ride has the shortest rides. Both are above `best_insertion` in some scenarios: Clear the lobby in up-peak (+7.5 % and +0.2 %), Smooth ride in light up-peak (+0.8 %) and in heavy inter-floor traffic (+1.8 %).
  - **On the classmate building** (one run, 2 cars, 139 of 251 requests can use only one car) Balanced gains 0.6 % and its maximum time is 6.4 % higher. The two unequal presets are worse there, with maximum times of 593 s and 542 s against 290 s.
- **Adoption.** `weighted` with the Balanced preset becomes the official method only if its $W$ is below that of `best_insertion` at both loads of the evaluation plan, with $\mu$ tuned on seeds other than 1 to 10. If detours do not help, the result is reported, whole-route re-planning without the direction rule is tried, and the team decides again. **Measured: the condition is met** (-5.3 % and -7.2 %), so the re-planning fallback was not needed. **Decision (team, 2026-12-23):** Balanced is adopted, because it has the lowest $W$ at both loads of the methods that keep an allocation final. Classic was the alternative without detours, with a higher $W$. The combination of reassignment and penalty of ADR-6 reached -8.9 % at 20 calls/min (-4.0 % at 10), but it moves passengers to another car and stays rejected.

## Evaluation Plan

**Scenarios.** The request generator of [08-data-formats.md](08-data-formats.md) produces one hour of one profile per run on the default building (20 floors, 4 cars):

| Scenario | `profile` | Why |
|----------|-----------|-----|
| Morning up-peak | `up_peak` | Most calls start at the lobby: tests grouping by destination (D-3, REQ-44) |
| Lunch | `mixed` | Two-way lobby traffic (ISO lunchtime mix) |
| Evening down-peak | `down_peak` | Most calls end at the lobby: many pickups, one shared drop-off (D-3, REQ-45) |
| Uniform | `inter_floor` | No lobby; scattered sources and targets (D-3, REQ-46) |

Each scenario runs at two loads: the default 10 calls / min and a heavy 20 calls / min, because [HT08] found that destination-call methods gain most at high load and may lose at low load.

**Runs.** Every scenario × load is run with seeds 1..10. For one seed all four methods see the same passengers and the same boarding times (doc 08 seeding rule), so the comparison is paired: 4 scenarios × 2 loads × 10 seeds × 4 methods = 320 runs, made by `RunController.run_batch` with the 3D view off.

The other presets of `weighted` are measured on the same scenarios, loads and seeds by `python -m app.elevator_sim.weighted_eval` (ADR-7): 4 presets, `best_insertion` and `load_m0.5`, 480 runs plus the classmate building.

**Metrics.** All metrics of doc 05, read from `results/<run>.summary.json`: total and mean waiting time (the objective), maximum and 95th-percentile waiting time, mean time at the floor and mean travel time, number of stops, floors travelled and number of retries.

**Comparison.**

1. For each scenario and load, the mean over seeds of every metric per method, and the change of the mean waiting time of `eta`, `best_insertion` and `weighted` relative to `nearest_car` in percent.
2. The number of seeds (out of 10) in which `weighted` has a lower total waiting time than each other method. The same passengers are used, so this is a fair per-seed test.
3. The split of the waiting time into floor wait and travel time, to show where the gain comes from: `eta` is expected to lower the floor wait, `best_insertion` the travel time and the number of stops (grouping).
4. Maximum and 95th-percentile waiting time next to the mean, so that a gain in $W$ bought with a few very long waits is visible (ADR-3).
5. Distance from the best possible allocation, on small cases: 10 requests, 3 cars, seeds 1..10. An exhaustive search simulates every one of the $3^{10} = 59{,}049$ ways to assign the requests to cars (each assignment fixed in advance, same route model and boarding times) and keeps the lowest $W^{*}$. The gap $(W - W^{*}) / W^{*}$ in percent is reported for all four methods. The fixed assignments follow the direction rule; `weighted` also chooses the stop order, so $W^{*}$ is not a lower limit for it and its gap can be negative. This is the price of deciding online without knowing later requests; it is an evaluation result, not a pass / fail test. Made by `python -m app.elevator_sim.gap`; results in `results/evaluation/optimality-gap.md`.

**Hardware check.** One scenario (`mixed`, seed 1) is also run in hardware-in-the-loop mode with `weighted`; every elevator chosen by the ESP32 is compared with the PC-only run (NFR-03, ADR-5). The detailed test cases go to [09-STP-STD.md](09-STP-STD.md) and the results and discussion to [11-conclusion.md](11-conclusion.md).

## Sources

- [HT08] B. Hiller, A. Tuchscherer. "Real-Time Destination-Call Elevator Group Control on Embedded Microcontrollers." *Operations Research Proceedings 2007*, Springer, 2008. <https://opus4.kobv.de/opus4-matheon/files/431/4684_rt_group_elevator.pdf>
- [Smi02] R. Smith. "ETD algorithm with destination dispatch and booster options." *Elevator World*, 2002, pp. 136–142 (as cited and described in [VF25]).
- [VF25] N. Vaartjes, V. François-Lavet. "Novel RL approach for efficient Elevator Group Control Systems." arXiv:2507.00011, 2025. <https://arxiv.org/abs/2507.00011>
- [GHT07] M. Grötschel, B. Hiller, A. Tuchscherer. "Combinatorial Online Optimization: Elevators & Yellow Angels." ZIB-Report 07-36, 2007. <https://www.zib.de/groetschel/pubnew/paper/groetschelhillertuchscherer2009_pp.pdf>
- [Cao22] Z. Cao et al. "Application of Deep Q Learning with Simulation Results for Elevator Optimization." arXiv:2210.00065, 2022 (paper [3] of the brief). <https://arxiv.org/abs/2210.00065>
- [Tsa25] Tsai et al. "Optimization of Elevator Standby Scheduling Strategy in Smart Buildings." *Applied System Innovation* 8(5):132, 2025 (paper [2] of the brief). <https://www.mdpi.com/2571-5577/8/5/132>
