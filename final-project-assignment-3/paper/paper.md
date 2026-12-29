# The Next Passenger Pays: Pricing Route Time in Elevator Dispatching

Aviya Cohen, Object-Oriented Programming, Ariel University

## Abstract

When a passenger calls an elevator, a smart building must decide at once which car, the cabin of an elevator, will serve the call. We compare two algorithms that make this decision. DCS, a known method, chooses the car that costs the least time to the new passenger and to those who have already called. Our method, Load-Priced Allocation, adds a price for making a car's route longer, in order to consider the next passenger as well. A single weight sets the strength of this price, and we measure how it affects the result. In 360 simulated scenarios, the weight we chose shortened the time to the target floor by 5.2 % on average, but lengthened it in heavy morning traffic, when the cars are already full. No single weight therefore suits every situation. Both algorithms also ran on an ESP32 microcontroller.

## 2. The problem and the general algorithm

This chapter first describes the building and its elevators, then defines the problem and its objective formally. After that it lists the conditions of our study and gives the general form of the algorithm that both methods share.

### 2.1 The environment

**The building.** A building has a lobby, where most people enter and leave, and other floors, above the lobby and in many buildings also below it, for example for parking. A group of identical cars serves all floors.

**Calling an elevator.** In a conventional building, passengers press a button for up or down and enter any car that stops in this direction. The system learns their target floor only when they press it inside the car. In a smart building of the kind that we study, the passenger enters the target floor on a panel at the landing and is told at once which car to take. This is called destination control. It has two consequences. The system knows where people want to go before they get in, so it can put people with similar trips in the same car. On the other hand, it must decide immediately, and the passenger then waits for this one car.

**The car.** A car has a rated speed, an acceleration and a limited number of places. Every stop costs time: the car slows down, the doors open, people get out and in one at a time, the doors close, and the car speeds up again. An additional stop therefore delays everyone in the car, and also everyone who waits for it on another floor. A car serves the stops in its direction of travel before it turns around. A car with nothing to do returns to the lobby.

**The controller.** One controller makes the decisions for all cars. At every moment it knows

- the position, the direction and the door state of every car;
- the people in every car and their target floors;
- the people who are waiting, their origin and target floors, and the car that each of them was given.

It does not know who will call next, when, or where. This is the main difficulty of the problem: a decision that is good for the people who have already called can be bad for those who call a moment later.

### 2.2 The problem and its objective

Everyone who calls an elevator wants to reach the target floor soon. The controller can help in only one way: it chooses which car each passenger takes. We look for the choices with which people need, on average, the least time from the moment they call until they get out at their floor.

To state this exactly, we use the symbols in Table 1.

**Table 1.** The symbols of the problem.

| Symbol | Meaning |
|---|---|
| *P*, *K* | all passengers, and all cars |
| *A_i* | the time at which passenger *i* calls |
| *B_i* | the time at which the car is open for passenger *i* |
| *D_i* | the time at which passenger *i* gets out at the target floor |
| *Q* | the number of places in a car |
| *x_ic* | the decision: 1 if passenger *i* is given car *c*, and 0 if not |
| *y_i*(*t*) | 1 while passenger *i* is inside a car, and 0 at any other time |

**The time of one passenger** has two parts, the wait and the ride:

$$D_i - A_i = \underbrace{(B_i - A_i)}_{\text{wait}} + \underbrace{(D_i - B_i)}_{\text{ride}}$$

A passenger who calls at 10:00:00, gets in at 10:00:20 and gets out at 10:00:50 waits 20 s and rides 30 s, so the time is 50 s. This time also depends on the other passengers, because they decide where the car stops and how full it is. We therefore write *D_i*(*x*), where *x* stands for all decisions together.

**The objective** is the shortest mean time:

$$\min_{x}\ \ \frac{1}{|P|} \sum_{i \in P} \min\bigl(D_i(x) - A_i,\ 900\ \mathrm{s}\bigr) \qquad (1)$$

The sum adds up the times of all passengers, where a time above 900 s counts as 900 s. Dividing by the number of passengers, |*P*|, gives the mean, and we look for the decisions *x* that make it as small as possible. If three passengers need 40 s, 60 s and 950 s, the mean is (40 + 60 + 900) / 3 = 333 s. We call this mean RT900.

**The constraints.** Every passenger is given exactly one car:

$$\sum_{c \in K} x_{ic} = 1 \qquad \text{for every passenger } i \in P \qquad (2)$$

If a decision has to be changed, as Section 2.4 describes, *x* holds the last one.

A car never carries more people than it has places. The sum counts the people who are inside car *c* at time *t*:

$$\sum_{i \in P} x_{ic}\, y_i(t) \le Q \qquad \text{for every car } c \in K \text{ and every time } t \qquad (3)$$

A passenger is either given a car or not, so each decision is 0 or 1:

$$x_{ic} \in \{0, 1\} \qquad (4)$$

One more constraint makes the problem hard. The decision for passenger *i* may use only what is known at time *A_i*, when this passenger calls. The controller does not know who will call later.

**Why we measure the whole time.** People do not like to wait, and the wait is a common measure; it is, for example, the main one in the study of Vallavaraj [1]. However, a short wait is of little use if the ride is then very long. Suppose that a passenger can wait 10 s and ride 60 s with one car, or wait 20 s and ride 30 s with another. The first car has the shorter wait, but the second one brings the passenger to the target floor 20 s earlier. Equation (1) prefers the second car.

**Why we stop at 900 s.** In a very busy building, some people have still not arrived when the measurement ends. If we left them out, a method could look better because it abandons people. We therefore count each of them as 900 s, which is 15 minutes.

**Why the controller needs a substitute.** The best choices for Equation (1) can only be found afterwards, when all calls are known. The controller must decide at the moment of the call. It therefore uses a substitute for the objective: a cost that can be computed from what is known and that should lead to a short mean time. The two methods in this paper are two different substitutes for the same objective. Our experiment measures how well each of them serves it.

### 2.3 Our conditions

We study the problem under the following conditions. They are the same for both methods.

- **The lobby is the lowest floor.** Neither method depends on this, but the simulator that we use has no floors below the lobby. Our results are therefore for buildings without them.
- **All passengers are equal.** Nobody has priority. Everyone takes one place and needs the same time to get in or out.
- **Passengers call one by one.** Each person enters a target floor, also if several people arrive together. The controller therefore knows how many people are waiting.
- **Passengers follow the instructions.** They enter the correct floor, take only the car that they were given, and do not give up, however long they wait.
- **No detours.** A car never carries a passenger away from the target floor.
- **The traffic is steady.** People arrive at random times, but within one run the average rate does not change. We study three kinds of traffic: morning, when most people go up from the lobby; lunch, when people go up and down in equal numbers; and evening, when most people go down to the lobby.
- **Everything works.** No car is out of service, and nobody holds the doors open.

Some of these conditions make the problem simpler than it is in a real building, and Chapter 5 returns to them. The numbers, such as the size of the buildings, the speed of the cars and the load levels, follow in Chapter 4.

### 2.4 The algorithm in general

The algorithm runs once for every call. It asks the same question about each car: what would change if this car took the new passenger? To answer it, the controller plans the route of the car twice, once as it is now and once with the pickup and the drop-off of the new passenger added.

**A plan** is the list of the car's stops, each with an estimated time. It starts from the present position of the car and adds up the time for the travel between the stops, for the doors, and for the people who get in and out. Table 2 shows such a plan. It comes from the example that Section 3.3 follows in full: car B stands in the lobby with nothing to do, and a passenger on floor 4 wants to go down.

**Table 2.** The plan of car B with the new passenger. Without this passenger the plan is empty.

| Planned event | Time from the call | How it is computed |
|---|---|---|
| The doors have closed and car B leaves the lobby | 4.1 s | the doors were still open |
| Car B arrives on floor 4 | 15.2 s | 11.1 s of travel |
| Car B leaves floor 4 | 21.4 s | 2 s to open, 1.2 s for one person, 3 s to close |
| Car B arrives in the lobby | 32.5 s | 11.1 s of travel |
| The doors have closed and the route is finished | 38.7 s | again 6.2 s for the stop |

**The cost.** The two plans of a car are turned into one number, its cost *J*(*c*). The cost says how much worse things become if car *c* takes the passenger. The passenger is given the car with the lowest cost, which we write as

$$c^* = \arg\min_{c \in K} J(c) \qquad (5)$$

Here *c\** is the car with the smallest cost. Algorithm 1 gives all steps.

> **Algorithm 1.** Choice of the car for a new passenger.
> 1. For each car *c*:
>    1. plan the route of *c* without the new passenger;
>    2. plan the route of *c* with the new passenger;
>    3. compute the cost *J*(*c*) from the two plans.
> 2. Give the passenger the car with the lowest *J*(*c*). If two costs are equal, take the car with the lower number.

**When a decision is changed.** A decision is final, with one exception. If the car is full when it leaves the passenger's floor and the passenger could not get in, the algorithm runs again for this passenger, without that car. The time of the passenger is still counted from the first call.

**What is left to define.** Both methods in this paper use Algorithm 1 with the same plans. The only open question is the cost *J*(*c*): what should count, besides the time of the new passenger? Chapter 3 gives the two answers.

## 3. The two methods

Both methods follow Algorithm 1 and differ only in the cost *J*(*c*). Section 3.1 describes the cost of DCS, Section 3.2 the cost of our method, and Section 3.3 follows one real decision to its end.

### 3.1 DCS

DCS, short for destination control system, comes from the study of Vallavaraj [1], who also wrote the simulator that we use. The study compares five basic methods. Four of them are for conventional buildings, where passengers only press a button for up or down. DCS is the only one in which the passenger enters the target floor and is given a car at once. It is therefore the only one of the five that fits the problem of Chapter 2, and we compare our method with it.

The study also adds two rules to DCS, called DCS-P1 and DCS-P0. They give priority to passengers with disabilities, such as wheelchair users. Both can move other passengers to another car to make room for a passenger with priority, and DCS-P0 also ignores the delay that this passenger causes to others. All other passengers are treated exactly as in DCS. In our problem nobody has priority, so both rules would make the same choices as DCS, and we do not test them separately.

For each car, DCS adds two times: the time that the new passenger needs to reach the target floor, and the delay that this passenger causes to the people who already belong to the car, for example through an additional stop. The passenger is given the car with the smallest sum:

$$J_{DCS}(c) = \underbrace{(T_c - t)}_{\text{new passenger}} + \underbrace{\sum_k n_k \max(0,\ \tau'_k - \tau_k)}_{\text{delay to the others}} + \underbrace{600 \cdot F_c}_{\text{car too full}} \qquad (6)$$

- **The new passenger.** *t* is the present time, and *T_c* is the time at which car *c* is planned to reach the target floor. The difference is the time that the new passenger needs.
- **The delay to the others.** For each stop *k* of the car, *τ_k* is the planned time without the new passenger and *τ'_k* the planned time with this passenger. The difference is the delay of the stop. It is multiplied by *n_k*, the number of people who get in or out there, because each of them is delayed. The sign Σ adds up all stops.
- **A car that is too full.** *F_c* is 1 if the car would not have enough places, and 0 otherwise. The additional 600 s make sure that such a car is chosen only when there is hardly any alternative.

For example, suppose that a car would bring the new passenger to the target floor in 40 s, and that the additional stop delays two people by 9 s each. The car has enough places. Its cost is 40 + 2 · 9 + 0 = 58 s. A car with a cost of 55 s would be preferred, even if the new passenger needed 50 s with it.

### 3.2 Our method: Load-Priced Allocation

DCS counts only the time of people who have already called. Suppose that it sends an empty car from the lobby to a high floor for one passenger. The car has no other passengers, so nobody is delayed, and the cost contains only the time of this passenger. However, the car is now busy until it has finished this route. If somebody calls in the lobby in the meantime, this person has to wait until a car comes back. The cost of DCS does not include this wait.

Our method takes it into account. It keeps the cost of DCS and adds a price for every second by which the route of the car becomes longer. Between two cars that are about equally good for the present passengers, it therefore prefers the one that will be free again sooner:

$$J_{ours}(c) = J_{DCS}(c) + \underbrace{\mu\,(E'_c - E_c)}_{\text{price of the longer route}}, \qquad \mu = w \cdot \frac{N}{C} \qquad (7)$$

- **How much longer the route becomes.** *E_c* is the time at which car *c* finishes its planned route without the new passenger, and *E'_c* the time with this passenger. For a car with nothing to do, *E_c* is the present time.
- **The price of one second.** This is *μ*. It is the same for all cars, but it is calculated again for every decision.
- **How busy the building is.** *N* is the number of people who are waiting or riding at that moment, without the new passenger, and *C* is the number of cars. *N*/*C* is therefore the number of people per car.
- **The weight.** *w* is a constant that we choose. It is the only parameter of the method.

For example, take a building with 4 cars, 20 people who wait or ride, and the weight 0.15. One second of route then costs 0.15 · 20 / 4 = 0.75. If a car's route would become 20 s longer, 0.75 · 20 = 15 s are added to its cost. With only 4 people in the building, the same route would add 3 s.

**Why the price depends on the number of people.** A busy car matters more when many people use the elevators, because somebody else will probably call soon. In an empty building the price is 0. The number of people is only a simple sign of future demand and not a forecast.

**What the weight does.** The weight decides how much the next passenger counts against those who have already called.

- With *w* = 0 the price disappears and the method is exactly DCS. Every difference between the two methods therefore comes from the weight.
- With a larger *w*, the method prefers cars whose route hardly changes, usually because they already stop on the way. It accepts that the present passengers may arrive later.

Chapter 4 describes how we chose *w* = 0.15 and what other values do.

### 3.3 One decision, step by step

Figure 2 shows one decision from our simulation, in a building with 10 floors above the lobby and three cars, in lunch traffic at 50 % load. Passenger 1, on floor 4, wants to go down to the lobby. Car A comes down from floor 9 and stops on floor 4 anyway, because somebody gets out there. Car B stands empty in the lobby. Car C, which is not drawn, is on floor 4 but goes up to floor 8 first.

![Figure 2](../charts/dcs-example.png)

**Figure 2.** One decision in which the methods differ, and what follows from it. The times are measured in two runs that differ only in this decision. Car C is not shown.

Three people are riding and there are three cars, so one second of route costs *μ* = 0.15 · 3 / 3 = 0.15.

**Table 3.** The cost of each car for passenger 1, in planned seconds. The lowest cost of each method is in bold.

| | Car A | Car B | Car C |
|---|---|---|---|
| Time of passenger 1 to the lobby | 33.2 | 32.5 | 52.8 |
| Delay to others | 0 | 0 | 0 |
| **Cost of DCS** | 33.2 | **32.5** | 52.8 |
| Route becomes longer by | 18.5 | 38.7 | 18.5 |
| Price of the longer route (× 0.15) | 2.8 | 5.8 | 2.8 |
| **Cost of our method** | **36.0** | 38.3 | 55.6 |

**DCS chooses car B**, to save passenger 1 a planned 0.7 s. Car B leaves the lobby empty after 4 s. After 8 s passenger 2 calls in the lobby and has to wait. After 15 s cars A and B open on floor 4 at almost the same moment, although one of them would have been enough. Passenger 2 waits 25 s for car B to return.

**Our method chooses car A**, because its route becomes only 18.5 s longer, against 38.7 s for car B. Car B is still in the lobby when passenger 2 calls, and passenger 2 gets in without waiting.

Passenger 2 reaches the target floor in 29 s instead of 57 s. Passenger 1 needs 43 s instead of 36 s, mostly because one more person joins car A on floor 4. These measured times are longer than the planned ones, which end when the car arrives and cannot include people who call later. In total, the decision changed the times of eight passengers: passenger 1 arrived later, the other seven arrived earlier, and together they saved 34 s.

The weight decides this case. Here any weight above about 0.035 gives car A, and any smaller one gives car B, as DCS does.

We chose this example because it is easy to follow, and not every decision ends so well. In both runs all other decisions were made by our method. If DCS makes all decisions of the run, passengers 1 and 2 need 33 s and 52 s. The comparison in Chapter 4 uses complete runs of each method.
