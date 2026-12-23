<!--
LECTURER GUIDELINES: OPTIMIZATION PROBLEM DEFINITION (assignment brief, To Do 2)
(Hidden on GitHub, visible when editing.)

Assignment To Do 2: "Define the optimization problem of allocating an elevator
upon requesting a destination floor."

Problem statement (brief): "Given a multi-story building with a set of (smart)
elevators, we would like to design a system for optimizing the allocation of an
elevator upon a 'call'. The allocation should be done in real time (online), and
the overall objective function should minimize the overall waiting time (the time
between calling an elevator and getting to the destination)."

Destination dispatch (brief, feature 1): passengers select their target floor
beforehand; the system groups people going to the same or adjacent floors into
the same car, cutting down on unnecessary stops.

Note (brief): "This assignment should be addressed as a system challenge: make
sure you fully understand the problem state and the requirements."

Required sections:
1. Problem statement: the problem in words, tied to the brief
2. Inputs and notation: building, elevators, requests (time, src, target), state
3. Decision variables: what the allocator decides (request -> elevator, stop order)
4. Objective function: a formula for total (or mean) waiting time = arrival at
   destination minus call time; state which variant and why
5. Constraints: capacity, one elevator per request, direction / stop rules,
   physical motion (speed, acceleration, door times)
6. Online and real-time setting: requests are unknown in advance; a decision is
   made on arrival; the time budget for one decision (PC and ESP32)
7. Evaluation metrics: mean / max / percentile waiting time, stops, energy proxy
8. Assumptions and simplifications: what is left out and why

FOR OUR PROJECT
Use the same symbols as the simulation JSON (docs/08-data-formats.md) and the
classes in docs/06-design.md. The allocation method itself goes in
docs/07-allocation-method.md, not here.
-->

# Optimization Problem — Ex3: Smart Elevator Allocation System

## Problem Statement

A building has $N$ floors and $M$ elevator cars. Passengers arrive over time and, as in destination dispatch, each one enters the target floor at the moment of the call (keypad, keycard or app). Each call is one request $r = (t_r, s_r, d_r)$: call time, source floor, target floor, the same three columns as the request list of To Do 7.

When a request arrives, the system must immediately choose the car that will serve it, without knowing which requests will come later (online allocation, REQ-13). The choice is final (REQ-21). The cars then move, stop, board and drop passengers under their physical limits.

The goal, taken from the assignment brief, is to **minimize the overall waiting time**, where the waiting time of a passenger is the time from calling an elevator until reaching the destination floor. It therefore includes both the time spent waiting at the source floor and the riding time.

This document states the problem only. The allocation method that solves it (baselines, cost function, pseudocode) is in [07-allocation-method.md](07-allocation-method.md).

## Inputs and Notation

The symbols below map to fields of the class contract's simulation config and of the project run file, both documented in [08-data-formats.md](08-data-formats.md). Units follow the contract: floors, floors / s, seconds.

**Building and elevators** (from the simulation JSON, REQ-01..04)

| Symbol | Meaning | Unit | JSON field |
|--------|---------|------|------------|
| $F$ | Floors of the building ($N = \lvert F \rvert$); the default is $\{0, \dots, 19\}$ | floor | `building.floors` |
| $L \in F$ | Lobby floor | floor | `building.metadata.lobby_floor` |
| $E$ ($M = \lvert E \rvert$) | Elevator IDs | — | `building.elevators[].id` |
| $F_e \subseteq F$ | Floors where car $e$ stops | floor | `elevators[].floors` |
| $C_e$ | Capacity of car $e$ | passengers | `max_persons` |
| $W_e$ | Maximum load of car $e$ | kg | `max_weight_kg` |
| $w$ | Assumed weight of one passenger | kg | run file `simulation.passenger_weight_kg` |
| $v_e$ | Maximum speed of car $e$ | floors / s | `max_speed_floors_per_s` |
| $\alpha_e$ | Acceleration of car $e$; deceleration has the same magnitude | floors / s² | `acceleration_floors_per_s2` |
| $\tau^{open}_e$, $\tau^{close}_e$ | Door opening and closing time of car $e$ at every stop | s | `door_open_s`, `door_close_s` |
| $\beta_e$ | Time for one passenger to board or leave car $e$; normal, bounded below | s | `boarding_time_s` (`mean`, `std`, `min`) |
| $f^0_e$ | Floor of car $e$ at time 0 | floor | `initial_floor` |
| $\Delta t$ | Simulation time step | s | run file `simulation.time_step_s` |

**Operating settings** (chosen per run; the run-file fields are added together with the method that uses them)

| Symbol | Meaning | Range | Run-file field |
|--------|---------|-------|----------------|
| $P_{floor}$ | Weight of one second of waiting at the floor (REQ-26) | 0.1 to 1 | `floor_weight` (planned) |
| $P_{cabin}$ | Weight of one second in the car (REQ-26) | 0.1 to 1 | `cabin_weight` (planned) |
| $\mathit{detour}$ | Whether constraint 7 (direction rule) is switched off (REQ-27) | on / off | `allow_detour` (planned) |

**Requests** (from the request list, REQ-10)

| Symbol | Meaning | Unit |
|--------|---------|------|
| $R$ | All requests of a run, including retries, ordered by call time (ties in file order, REQ-14) | — |
| $t_r$ | Call time of request $r$ | s from start of run |
| $s_r, d_r \in F$, $s_r \neq d_r$ | Source and target floor of $r$ (REQ-11, REQ-12) | floor |
| $\delta_r = \operatorname{sign}(d_r - s_r)$ | Travel direction of $r$: $+1$ up, $-1$ down | — |
| $\rho(r)$ | The original request of $r$: $r$ itself, or the request it repeats via `retry_of` (REQ-16; kept by the simulator, written to the run summary) | — |
| $P \subseteq R$ | Passengers: requests with $\rho(r) = r$ (one passenger each, see assumptions) | — |

**Elevator state at time $t$** (what the allocator may see, REQ-22)

$S_e(t) = (f_e(t),\ \mathit{dir}_e(t),\ \ell_e(t),\ Q_e(t))$: current floor (or position between floors), direction (up, down, idle), load (passengers on board), and the list of assigned stops not yet served. $S(t) = (S_1(t), \dots, S_M(t))$. On the PC ↔ ESP32 link this is the contract's `ElevatorState`: `floor` (last floor passed), `queue` ($Q_e$, next stop first) and optional `persons` ($\ell_e$); the direction follows from `floor` and the first stop in `queue`.

**Times produced by the simulation** (REQ-36)

| Symbol | Meaning |
|--------|---------|
| $b_r$ | Pickup time: the doors of $r$'s car are fully open at $s_r$ (output event `PICKUP`) |
| $a_r$ | Arrival time: the doors of $r$'s car are fully open at $d_r$ (output event `DROPOFF`) |

## Decision Variables

1. **Allocation.** For every request $r \in R$ and car $e \in E$:

$$x_{r,e} = \begin{cases} 1 & \text{if request } r \text{ is served by car } e \\ 0 & \text{otherwise} \end{cases}$$

   written as $e(r)$, the car with $x_{r,e} = 1$. This is decided once, at time $t_r$.

2. **Stop order.** For every car $e$, the sequence $\sigma_e = (q_1, q_2, \dots)$ of floors at which it stops, with the times it reaches them. Every source floor and target floor of the requests allocated to $e$ appears in $\sigma_e$. The stop order is updated when a new request is allocated to $e$, but only by inserting the new request's stops; stops already promised are not removed (see Constraints).

The boarding and arrival times $b_r, a_r$ are not chosen directly; they follow from $x$, $\sigma$ and the motion model.

## Objective Function

The objective is the **total waiting time** over all passengers of a run (REQ-53, REQ-25):

$$\min_{x,\ \sigma} \; W = \sum_{p \in P} \big( a_{\lambda(p)} - t_p \big)$$

where $\lambda(p)$ is the last request in the retry chain of passenger $p$, i.e. the request with which $p$ actually reaches $d_p$. For a passenger whose car was not full, $\lambda(p) = p$ and the term is simply $a_p - t_p$. For a passenger who found the car full and pressed again, the waiting time still starts at the **original** call time $t_p$ (REQ-17, REQ-52).

**Why total, and the relation to the mean.** In a given scenario the passenger set $P$ is fixed by the request list, so the mean waiting time $\bar W = W / |P|$ (REQ-54) has the same minimizer as $W$. We state the objective as the total because that is the brief's wording ("overall waiting time") and the value compared across methods in `results/` (REQ-58); the mean is reported next to it for readability.

**Why waiting and riding time are weighted equally.** The brief defines the waiting time as "the time between calling an elevator and getting to the destination", so the objective counts lobby waiting time and riding time with the same weight, 1 s = 1 s. A passenger who waits less but rides longer (because the car makes extra stops) gains nothing. This is what rewards grouping passengers with the same or adjacent targets in one car (brief feature 1, REQ-15).

Decomposition used in the evaluation, per passenger: $a_{\lambda(p)} - t_p = \underbrace{(b_{\lambda(p)} - t_p)}_{\text{waiting at floor}} + \underbrace{(a_{\lambda(p)} - b_{\lambda(p)})}_{\text{travel time}}$.

**The goal also holds at the expense of a passenger in the car.** The client confirmed that the official goal is the smallest $W$, even when a passenger who is already in the car arrives later because of it. $W$ counts every passenger the same, so a change of route that costs one rider 10 s and saves the others 30 s in total is an improvement.

### Weights as an operating preference

$W$ is the objective and the value every method is judged by. A building may still prefer a shorter wait at the floor or a shorter ride. For this, the allocator may compare its choices with a weighted sum of the same two parts:

$$J = \sum_{p \in P} \Big( P_{floor}\,(b_{\lambda(p)} - t_p) + P_{cabin}\,(a_{\lambda(p)} - b_{\lambda(p)}) \Big), \qquad P_{floor}, P_{cabin} \in [0.1,\ 1]$$

**Only the ratio of the weights matters.** Write $J(x, \sigma;\ P_{floor}, P_{cabin})$ for the value of $J$ for a given decision. For every $c > 0$,

$$J(x, \sigma;\ c\,P_{floor},\ c\,P_{cabin}) = c \cdot J(x, \sigma;\ P_{floor},\ P_{cabin}),$$

because $c$ is a common factor of every term. Multiplying all values by the same positive number does not change which decision has the smallest one, so both settings have the same minimizers. Two results follow:

- **Equal weights are the official goal.** With $P_{floor} = P_{cabin} = c$, the pickup times cancel and $J = c \sum_p (a_{\lambda(p)} - t_p) = c\,W$. So (0.5, 0.5) and (1, 1) both minimize $W$ itself.
- **The weights can be normalized.** Every pair is scaled so that the two weights sum to 2:
  $$\hat P_{floor} = \frac{2\,P_{floor}}{P_{floor} + P_{cabin}}, \qquad \hat P_{cabin} = \frac{2\,P_{cabin}}{P_{floor} + P_{cabin}}$$
  Equal weights become (1, 1), and then $J = W$ in seconds. A method that adds another term in seconds to its score (for example a price for route time) needs this step: without it, (0.5, 0.5) and (1, 1) would weigh that term differently.

**Unequal weights give up some $W$.** For example, (1, 0.4) becomes about (1.43, 0.57): one second at the floor counts as much as 2.5 s in the car. The best decision for that $J$ can have a higher $W$ than the best decision for $W$, never a lower one. This is a choice of the operator, not a different goal: $W$ is always measured and reported without weights (REQ-52, REQ-53).

**Why a weight cannot be 0.** With $P_{cabin} = 0$ the time in the car costs nothing, so nothing in $J$ rewards bringing a passenger to the target floor. With $P_{floor} = 0$ the same holds for picking a passenger up. The lower limit of 0.1 keeps both parts in the score; the ratio of the weights is then between 1 : 10 and 10 : 1.

## Constraints

1. **One car per request.** $\sum_{e \in E} x_{r,e} = 1$ for every $r \in R$ (REQ-20).
2. **Final allocation.** $x_{r,e}$ is fixed at time $t_r$ and never changed later (REQ-21). A request is never moved to another car, as in real destination dispatch where the passenger is told the car at the call.
3. **Online information.** The decision for $r$ may depend only on $r$, on the requests before it, and on $S(t_r)$; never on requests with a later call time (REQ-13, REQ-22).
4. **Boarding only in the allocated car.** Request $r$ boards only car $e(r)$, and only when $e(r)$ stops at $s_r$ (REQ-34). Hence $b_r \ge t_r$ and $a_r > b_r$.
5. **Capacity.** At every time $t$, $\ell_e(t) \le C_e$ and $w \cdot \ell_e(t) \le W_e$ for every car (REQ-35). A passenger who finds the allocated car full stays on the floor and becomes a retry request (see assumptions).
6. **Every allocated request is served.** Both $s_r$ and $d_r$ appear in $\sigma_{e(r)}$, $s_r$ before $d_r$; the run ends only when every passenger has arrived (REQ-32, REQ-37).
7. **Direction rule (an option, REQ-27).** This constraint applies when $\mathit{detour}$ is off. A car keeps its direction while it has assigned stops ahead in that direction, and reverses (or goes idle) only when none are left. A passenger boards only when the car is idle or moving in the passenger's direction $\delta_r$, so a passenger is never carried away from the target floor.
   When $\mathit{detour}$ is on, this constraint is dropped: the stops of $\sigma_e$ may be in any order that keeps $s_r$ before $d_r$ for every request (constraint 6), so a passenger may ride away from the target floor for a while if that lowers the score. All other constraints stay, including the final allocation (constraint 2).
   The rule is not part of the brief's problem. It is a comfort promise, and it can only make the smallest possible $W$ higher or leave it equal, because it removes stop orders from the choice. An online method does not have to gain from dropping it, since it decides without knowing later requests; this has to be measured ([07-allocation-method.md](07-allocation-method.md), Decisions).
8. **Motion.** A car starts and ends every leg at rest. It accelerates at $\alpha_e$ up to the maximum speed $v_e$, cruises, and decelerates at the same rate $\alpha_e$ (REQ-31). For a leg of $D = |i - j|$ floors the travel time is:
   $$\tau_e(i, j) = \begin{cases} \dfrac{D}{v_e} + \dfrac{v_e}{\alpha_e} & \text{if } D \ge \dfrac{v_e^2}{\alpha_e} \text{ (the car reaches } v_e\text{)} \[2mm] 2\sqrt{\dfrac{D}{\alpha_e}} & \text{otherwise (short leg: accelerate, then brake at once)} \end{cases}$$
   Every stop adds the door times and one boarding time per passenger who boards or leaves there (REQ-33). A car is at one position at a time and does not pass a floor in $\sigma_e$ without stopping there. Hence for consecutive stops $q_k, q_{k+1}$ of car $e$, with arrival times $T_k, T_{k+1}$ and $n_k$ passengers boarding or leaving at $q_k$:
   $$T_{k+1} \ge T_k + \tau^{open}_e + \sum_{p=1}^{n_k} \beta_{e,p} + \tau^{close}_e + \tau_e(q_k, q_{k+1})$$
9. **Floors are valid.** $s_r, d_r \in F$, $s_r \ne d_r$, and some car has $s_r, d_r \in F_e$; a request may only go to such a car; other requests are rejected before allocation and do not enter $R$ (REQ-11, REQ-12).

## Online and Real-Time Setting

- **Requests are unknown in advance.** The simulator hands each request to the allocation method at its call time, in call-time order (ties in file order), with the current elevator state (REQ-13, REQ-14). The method cannot look at the rest of the request list, even though the simulator has it on disk.
- **One decision per request, and it is final.** The method returns one elevator ID; the simulator then inserts the request's stops into that car's stop order. There is no later reassignment, so a decision cannot be repaired when better information arrives. The problem is therefore an online problem: the realized total $W$ is compared with offline baselines only for evaluation, never used by the method.
- **Deterministic.** The same request and the same elevator state give the same car (REQ-23). This is what lets a PC-only run and a hardware-in-the-loop run be compared request by request (NFR-03).
- **Time budget of one decision.**
  - *PC-only mode:* the decision is made between two simulation steps, so it must not need more than one step $\Delta t$ of simulated time; in wall-clock time the whole run must meet the simulation-speed target NFR-06.
  - *Hardware-in-the-loop mode:* the PC sends the request and the elevator state to the ESP32 (REQ-62) and waits for the elevator ID (REQ-63). The reply must arrive within the timeout set in the run configuration, otherwise the PC resends (REQ-64, REQ-65). The simulation clock does not advance while the PC waits, so ESP32 latency never changes $W$; it only changes how long the run takes. No fixed ESP32 latency number is set (team decision in S1/S2).
  - The method's memory and computation must fit the ESP32: it may use only $r$ and $S(t_r)$, and its work per request must grow at most with $M$ and the number of assigned stops, not with the whole request list. The concrete bound is checked in [07-allocation-method.md](07-allocation-method.md).

## Evaluation Metrics

Every allocation method is run on the same scenarios (up-peak, down-peak, inter-floor) and compared by:

| Metric | Definition | Role |
|--------|------------|------|
| Total waiting time $W$ | $\sum_{p \in P} (a_{\lambda(p)} - t_p)$ | The objective (REQ-53, REQ-58) |
| Mean waiting time | $W / \lvert P \rvert$ | Readable form of the objective (REQ-54) |
| Maximum waiting time | $\max_{p} (a_{\lambda(p)} - t_p)$ | Fairness: no passenger left waiting very long (REQ-55) |
| 95th percentile waiting time | 95th percentile of $a_{\lambda(p)} - t_p$ | Fairness, less sensitive to one outlier than the maximum |
| Mean time at floor / mean travel time | Means of $b - t$ and $a - b$ | Shows whether a method saves time at the floor or in the car |
| Passengers carried away | Passengers who, while on board, were moved away from $d_p$ at least once | Price of a detour; 0 when the direction rule applies |
| Number of stops | Total number of stop lines in the output, over all cars | Proxy for comfort and grouping quality (REQ-51) |
| Floors travelled | $\sum_e$ distance driven by car $e$, in floors | Energy proxy |
| Number of retries | Requests with a `retry_of` link | How often the one-person-per-request assumption failed |

Only the total waiting time is the goal; methods are ranked by $W$, also when they run with unequal weights. The other metrics are reported to show what the method costs elsewhere; a method that lowers $W$ but makes the maximum waiting time much worse is discussed in the conclusion, not hidden.

## Assumptions and Simplifications

1. **One person per request.** Each request is assumed to bring one passenger (the average group size, rounded down), so a car's load is the number of requests on board. A real request can hide a group (e.g. a parent and child on one call), so the allocator can underestimate a car's load.
2. **Full car → retry.** If the allocated car arrives full, the passenger does not board and presses again. The simulator creates a new request with the same source and target and the current time as its call time, and links it to the original with `retry_of` (REQ-16). The waiting time of that person is still counted from the original call (REQ-17). The allocator is not told about the link: it sees the retry as an ordinary new request, and it never predicts full cars or future requests. The class contract has no field for the link, so the simulator keeps it and writes it to the run summary defined in [08-data-formats.md](08-data-formats.md).
3. **Symmetric acceleration, no jerk.** Cars accelerate and decelerate at the same constant rate $\alpha_e$ up to a maximum speed $v_e$ (trapezoidal speed profile), and every leg starts and ends at rest. Jerk (the change of acceleration) is ignored. The travel time stays a closed formula, $\tau_e(i,j)$ above, that the ESP32 can compute.
4. **Door and boarding time.** Every stop costs the fixed door times $\tau^{open}_e + \tau^{close}_e$ plus one boarding time $\beta_e$ per passenger boarding or leaving (class contract). $\beta_e$ is drawn per passenger from a normal distribution bounded below; the allocator does not know the draws and may plan with the mean.
5. **Passengers always board.** A passenger is at the source floor from the call time on and boards the first stop of the allocated car in the right direction (with $\mathit{detour}$ on: the stop planned for the pickup), unless the car is full; nobody gives up or takes the stairs.
6. **No sensors.** The state is what the simulator knows (floor, direction, load, assigned stops). Physical sensors (brief feature 2) are out of scope, so there are no breakdowns, door obstructions or measured weights.
7. **No reassignment and no prediction.** Allocations are final, and the method does not learn or forecast traffic. Traffic patterns (brief feature 3) enter only through the generated scenarios, not through a model inside the allocator.
8. **Car floor sets.** Each car serves its own floors $F_e$ (class contract), so express cars are possible; in the default config every car serves all floors. There are no zones or parking rules.
