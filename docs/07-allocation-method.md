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

## Baseline Methods

All three methods (two baselines, one proposed) answer one request at a time, read only the request $r = (t_r, s_r, d_r)$ and the state $S(t_r)$, and are deterministic: the same input gives the same car, ties go to the car listed first in `building.elevators` (REQ-23). They consider only cars with $s_r, d_r \in F_e$ (doc 05 constraint 9). All three use the same **route model** (next section), so a difference in results comes from the scoring rule alone.

| Run-file name | Method | Score of car $e$ (lowest wins) | Why it is a baseline |
|---------------|--------|--------------------------------|----------------------|
| `nearest_car` | Nearest car, direction-aware | Floors the car must drive along its route until it stops at $s_r$ leaving in direction $\delta_r$ | The classic rule of conventional group control (Barney's "nearest car"; "NearestNeighbor" in [GHT07]); the simple reference the brief and REQ-24 ask for |
| `eta` | Estimated time of arrival at the caller | $\hat b_r - t_r$: estimated time until the car's doors open at $s_r$, including the door and boarding time of the stops before it | Uses the full time model, but only for the new passenger's floor wait. Comparing it with `best_insertion` shows what counting the ride and the delay to other passengers is worth |

`nearest_car` ignores stops and door times; `eta` ignores the ride to $d_r$ and the passengers already assigned. Both are cheaper than the proposed method, but neither scores the objective $W$.

## Proposed Method

**Best Insertion with an estimated-time-to-destination cost** (run-file name `best_insertion`, class `ProposedAllocator`).

When request $r$ arrives, the method tries it in every car. For car $e$ it inserts the pickup stop $s_r$ and the drop-off stop $d_r$ into the car's planned route, at the positions the direction rule allows. It then estimates how much the total waiting time $W$ grows: the new passenger's own time from call to arrival, plus the delay the two new stops cause to every passenger already assigned to $e$. The car with the smallest growth gets the request.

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

**Estimated stop times.** With $q_0 = f_e$ and stops $q_1, \dots, q_K$ of the route, the estimated arrival time at stop $k$ is

$$\hat T_k = \hat T_{k-1} + \delta^{dwell}_{k-1} + \tau_e(q_{k-1}, q_k), \qquad \hat T_0 = t_r, \quad \delta^{dwell}_0 = 0,$$

$$\delta^{dwell}_k = \tau^{open}_e + \bar\beta_e\,(n^{on}_k + n^{off}_k) + \tau^{close}_e,$$

where $\tau_e$ is the trapezoidal travel time of doc 05 (constraint 8) and $\bar\beta_e$ is the mean boarding time (`boarding_time_s.mean`); the allocator does not know the drawn boarding times (doc 05 assumption 4). The predicted load after stop $k$ is $\hat\ell_k = \ell_e + \sum_{j \le k} (n^{on}_j - n^{off}_j)$.

**Why only drop-off times matter.** Every term of $W$ is $a_p - t_p$, and $t_p$ is fixed. So the change of $W$ caused by inserting $r$ depends only on when passengers *arrive*: delaying a pickup matters only through the drop-off it delays. Let $\hat T_k$ be the stop times of car $e$ before the insertion and $\hat T'_k$ after it, and let $k^{off}_r$ be the stop where $r$ leaves. The cost of giving $r$ to $e$ is

$$\Delta W_e(r) = \underbrace{\big(\hat T'_{k^{off}_r} - t_r\big)}_{\text{new passenger: call to arrival}} \;+\; \underbrace{\sum_{k=1}^{K} n^{off}_k \,\big(\hat T'_{\pi(k)} - \hat T_k\big)}_{\text{delay to passengers already assigned to } e}$$

where $\pi(k)$ is the position of old stop $k$ in the new route. The first term is the estimate of $a_r - t_r$ (the objective term of $r$); the second is the estimated growth of the other terms of $W$ that belong to car $e$. Passengers of other cars are not affected, because cars are independent once allocations are fixed.

**Decision.**

$$e(r) = \operatorname*{arg\,min}_{e \in E_r} \Delta W_e(r), \qquad E_r = \{e : s_r, d_r \in F_e,\ \hat\ell^{\,\prime}_{k^{on}_r} \le C^{eff}_e\}$$

with $C^{eff}_e = \min\big(C_e, \lfloor W_e / w \rfloor\big)$ the capacity in persons and $\hat\ell'_{k^{on}_r}$ the predicted load after $r$ boards. If $E_r$ is empty, the minimum is taken over all cars that serve $s_r$ and $d_r$. Waiting and riding time have weight 1 each, as in doc 05; there is no fairness term (ADR-3).

## Pseudocode

_TODO._

## Complexity and Real-Time Budget

_TODO._

## Microcontroller Constraints

_TODO._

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

## Evaluation Plan

_TODO._

## Sources

- [HT08] B. Hiller, A. Tuchscherer. "Real-Time Destination-Call Elevator Group Control on Embedded Microcontrollers." *Operations Research Proceedings 2007*, Springer, 2008. <https://opus4.kobv.de/opus4-matheon/files/431/4684_rt_group_elevator.pdf>
- [Smi02] R. Smith. "ETD algorithm with destination dispatch and booster options." *Elevator World*, 2002, pp. 136–142 (as cited and described in [VF25]).
- [VF25] N. Vaartjes, V. François-Lavet. "Novel RL approach for efficient Elevator Group Control Systems." arXiv:2507.00011, 2025. <https://arxiv.org/abs/2507.00011>
- [GHT07] M. Grötschel, B. Hiller, A. Tuchscherer. "Combinatorial Online Optimization: Elevators & Yellow Angels." ZIB-Report 07-36, 2007. <https://www.zib.de/groetschel/pubnew/paper/groetschelhillertuchscherer2009_pp.pdf>
- [Cao22] Z. Cao et al. "Application of Deep Q Learning with Simulation Results for Elevator Optimization." arXiv:2210.00065, 2022 (paper [3] of the brief). <https://arxiv.org/abs/2210.00065>
- [Tsa25] Tsai et al. "Optimization of Elevator Standby Scheduling Strategy in Smart Buildings." *Applied System Innovation* 8(5):132, 2025 (paper [2] of the brief). <https://www.mdpi.com/2571-5577/8/5/132>
