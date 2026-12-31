# The Next Passenger Pays: Pricing Route Time in Elevator Dispatching

Aviya Cohen, Object-Oriented Programming, Ariel University

## Abstract

When a passenger calls an elevator, a smart building must decide at once which car, the cabin of an elevator, will serve the call. We compare two algorithms that make this decision. DCS (destination control system), a known method, chooses the car that costs the least time to the new passenger and to those who have already called. Our method, Load-Priced Allocation, counts the same time and also a price for making a car's route longer, in order to consider the next passenger as well. A single weight sets the strength of this price, and we measure how it affects the result. In 360 simulated scenarios, the weight we chose shortened the time to the target floor by 5.2 % on average, but lengthened it in heavy morning traffic, when the cars are already full. A smaller weight was better there, so no single weight is the best in every situation. Both algorithms also ran on an ESP32 microcontroller.

## 1. Introduction

![Figure 1](images/lobby-waiting.jpg)

**Figure 1.** Passengers wait for an elevator in the busy lobby of a smart building. The choice of a car for one of them also affects how long the others wait. Image generated with Google Flow.

People do not like to wait. How a wait feels, and what makes it worse, has been studied for a long time [1]. In a tall building, many people wait for an elevator several times every day (Figure 1), and each of them wants the same thing: to arrive soon. More or faster elevators would help, but they are expensive and hard to add to a building that already exists. Better decisions need only a different program.

In a smart building, passengers enter their target floor before they get in, and the system tells them at once which elevator to take. The cabin of an elevator is called a car. For every passenger, the system must choose one car immediately. The choice should be good for this passenger, for the people who are already on their way, and also for those who will call next. Nobody knows, however, who these will be. We look for a method that makes the time from call to target floor as short as possible, on average over all passengers. Chapter 2 defines this problem formally.

In this paper we compare our method with DCS, a method from the study of Vallavaraj [2]. That study examines priority for passengers with special needs, and it comes with an open simulator. For each car, DCS adds the time that the new passenger will need to the delay that this passenger will cause to everyone else, and it takes the car with the smallest sum. This principle was known before. Smith and Peters [3] described it in 2002. Hiller and Tuchscherer [4] used a similar one in a method that is fast enough for small controllers, and a version of their method runs in real buildings.

Many other methods exist, and Fernández and Cortés [5] give a survey of them. Some authors let the computer learn how to choose. Crites and Barto [6] studied conventional elevators, with buttons for up and down. They trained a team of programs, one for each car, by trial and error in a simulation. The team did better than the best rule-based methods that the authors knew. Wan et al. [7] trained one neural network for several kinds of traffic together, so that no separate program is needed for the morning, for lunch and for the evening. It also did well in traffic that it had not seen in its training. Koehler and Ottiger [8] give an overview of artificial intelligence in the elevator industry and present a project that uses automatic planning.

DCS and the methods of [3] and [4] count only people who have already called. Several authors therefore tried to include those who will call later. Nikovski and Brand [9], who also studied conventional elevators, describe a typical situation. The only car in the lobby is sent up for one passenger, although another car above could serve this passenger almost as fast. The lobby is then left without a car, and the next people who arrive there wait much longer. Their method calculates, with a probability model, how each choice affects future passengers in the lobby. In their simulations of busy morning traffic, it shortened the wait by 5 % to 55 % compared with a common method.

Sorsa et al. [10] describe future calls with random processes. They found that average values alone do not predict the situation accurately, and that a model in which passengers can arrive in groups gives better forecasts. Zhang et al. [11] do not even wait for the call. Their method follows people who walk on a floor, and a neural network predicts which of them are going to the elevators. In their simulations of afternoon traffic, the wait became about 15 % shorter at a medium load, and in the best cases more than 50 % shorter at a light load.

These studies show that it is worth thinking of the next passenger. However, their methods need a statistical model of the future calls, a way to follow people in the building, or long training. The programs of Crites and Barto [6], for example, trained for 60,000 hours of simulated operation for a single kind of traffic, as reported in [9].

We ask how far a much simpler step can go, without any forecast. We developed our method, Load-Priced Allocation, in an earlier project [12], before we knew the study of Vallavaraj. It starts from the principle that Smith and Peters described: the time of the new passenger and the delay to the others. The difference is in what else counts. Their method asks only what a choice costs the people who have already called. Our method also asks how much longer the choice keeps the car busy, because a busy car is not free for the next passenger. It therefore adds a price for every second by which the car's route becomes longer.

The strength of the price is set by one number, the weight, which we chose again for this study. With the weight 0 there is no price, and our method makes exactly the same choices as DCS. This allows us to measure what the weight alone changes.

This paper contributes:

- a simple method with one weight, which takes the next passenger into account without a forecast;
- a comparison with DCS in 360 scenarios, with the same passengers for both methods, which shows where the weight helps, where it does harm, and why;
- an experiment that everyone can repeat on their own computer, and a test of both methods on an ESP32 microcontroller.

Chapter 2 describes the elevators, the objective, our conditions and the general algorithm. Chapter 3 explains the two methods in detail and follows one decision step by step. Chapter 4 describes the experiments and their results, including the ESP32. Chapter 5 gives the summary and the conclusions, and suggests how the method can be improved.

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
| *P*, *K* | the set of all passengers, and the set of all cars |
| *C* | the number of cars in *K* |
| *A_i* | the time at which passenger *i* calls |
| *B_i* | the time at which the doors of the car begin to open for passenger *i*, or *A_i* if they are already open at the call |
| *D_i* | the time at which passenger *i* gets out at the target floor |
| *Q* | the number of places in a car |
| *x_ic* | the decision: 1 if passenger *i* is given car *c*, and 0 if not |
| *y_i*(*t*) | 1 while passenger *i* is inside a car, and 0 at any other time |

The time of one passenger has two parts, the wait and the ride:

$$D_i - A_i = \underbrace{(B_i - A_i)}_{\text{wait}} + \underbrace{(D_i - B_i)}_{\text{ride}}$$

The wait ends when the doors begin to open, so getting in is already part of the ride. Suppose that a passenger calls at 10:00:00, the doors begin to open at 10:00:20, and the passenger gets out at 10:00:50. The wait is 20 s and the ride 30 s, so the time is 50 s. This time also depends on the other passengers, because they decide where the car stops and how full it is. We therefore write *D_i*(*x*), where *x* stands for all decisions together.

The objective is the shortest mean time:

$$\min_{x}\ \ \frac{1}{|P|} \sum_{i \in P} \min\bigl(D_i(x) - A_i,\ 900\ \mathrm{s}\bigr) \qquad (1)$$

The sum adds up the times of all passengers, where a time above 900 s counts as 900 s. Dividing by the number of passengers, |*P*|, gives the mean, and we look for the decisions *x* that make it as small as possible. If three passengers need 40 s, 60 s and 950 s, the mean is (40 + 60 + 900) / 3 ≈ 333 s. We call this mean RT900.

**The constraints.** Every passenger is given exactly one car:

$$\sum_{c \in K} x_{ic} = 1 \qquad \text{for every passenger } i \in P \qquad (2)$$

If a decision has to be changed, as Section 2.4 describes, *x* holds the last one.

A car never carries more people than it has places. The sum counts the people who are inside car *c* at time *t*. Who they are depends on the decisions *x*, just as *D_i* does:

$$\sum_{i \in P} x_{ic}\, y_i(t) \le Q \qquad \text{for every car } c \in K \text{ and every time } t \qquad (3)$$

A passenger is either given a car or not, so each decision is 0 or 1:

$$x_{ic} \in \{0, 1\} \qquad \text{for every passenger } i \in P \text{ and every car } c \in K \qquad (4)$$

One more constraint makes the problem hard. The decision for passenger *i* may use only what is known at time *A_i*, when this passenger calls. The controller does not know who will call later.

**Why we measure the whole time.** People do not like to wait, and the wait is a common measure; it is, for example, the main one in the study of Vallavaraj [2]. However, a short wait is of little use if the ride is then very long. Suppose that a passenger can wait 10 s and ride 60 s with one car, or wait 20 s and ride 30 s with another. The first car has the shorter wait, but the second one brings the passenger to the target floor 20 s earlier. Equation (1) prefers the second car.

**Why we stop at 900 s.** In a very busy building, some people have still not arrived when the measurement ends. If we left them out, a method could look better because it abandons people. We therefore count each of them as 900 s, which is 15 minutes.

**Two more measures.** RT900 is the measure by which we compare the methods. To understand the result better, we also report two others:

- **The mean wait** is the mean of *B_i* − *A_i* over all passengers, where a wait above 600 s counts as 600 s. This is the main measure of Vallavaraj [2].
- **The 95 % time** is the time from call to target floor that only 5 % of the passengers of a run exceed. It shows how long the slowest passengers need, which a mean can hide. A time above 900 s again counts as 900 s.

**Why the controller needs a substitute.** The best choices for Equation (1) can only be found afterwards, when all calls are known. The controller must decide at the moment of the call. It therefore uses a substitute for the objective: a cost that can be computed from what is known and that should lead to a short mean time. The two methods in this paper are two different substitutes for the same objective. Our experiment measures how well each of them serves it.

### 2.3 Our conditions

We study the problem under the following conditions. They are the same for both methods.

- **The lobby is the lowest floor.** Neither method depends on this, but the simulator that we use has no floors below the lobby. Our results are therefore for buildings without them.
- **All passengers are equal.** Nobody has priority. Everyone takes one place and needs the same time to get in or out.
- **Passengers call one by one.** Each person enters a target floor, even if several people arrive together. The controller therefore knows how many people are waiting.
- **Nobody has to walk.** Passengers stand in front of their car as soon as they have called.
- **Passengers follow the instructions.** They enter the correct floor, take only the car that they were given, and do not give up, however long they wait.
- **No detours.** A car never carries a passenger away from the target floor.
- **Every car serves every floor.** No car is reserved for a part of the building.
- **Free cars wait in the lobby.** A car with nothing to do returns to the lobby, in all kinds of traffic. This rule comes from the study of Vallavaraj [2]. We use the simulator of that study, which moves the cars by this rule whichever method chooses them, so both methods follow it.
- **The traffic is steady.** People call at random times and independently of each other, which is called a Poisson process. Within one run the average rate does not change. We study three kinds of traffic: morning, when most people go up from the lobby; lunch, when people go up and down in equal numbers; and evening, when most people go down to the lobby.
- **Everything works.** No car is out of service, and nobody holds the doors open.

Some of these conditions make the problem simpler than it is in a real building, and Chapter 5 returns to them. The numbers, such as the size of the buildings, the speed of the cars and the load levels, follow in Chapter 4.

### 2.4 The algorithm in general

The algorithm runs once for every call. It asks the same question about each car: what would change if this car took the new passenger? To answer it, the controller plans the route of the car twice, once as it is now and once with the pickup and the drop-off of the new passenger added.

A plan is the list of the car's stops, each with an estimated time. It starts from the present position of the car and adds up the time for the travel between the stops, for the doors, and for the people who get in and out. Table 2 shows such a plan. It comes from the example that Section 3.3 follows in full: car B stands in the lobby with nothing to do, and a passenger on floor 4 wants to go down.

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

**When a decision is changed.** A decision is final, with one exception. If a car is full when it leaves a floor, everyone who is still waiting there for this car is given a new one, including those who want to go in the other direction. The algorithm runs again for these passengers, one after another, without the car that has just left. Their time is still counted from the first call. This happens almost only when more people call than the cars can carry, and Section 4.5 gives the numbers.

**What is left to define.** Both methods in this paper use Algorithm 1 with the same plans. The only open question is the cost *J*(*c*): what should count, besides the time of the new passenger? Chapter 3 gives the two answers.

## 3. The two methods

Both methods follow Algorithm 1 and differ only in the cost *J*(*c*). Section 3.1 describes the cost of DCS, Section 3.2 the cost of our method, and Section 3.3 follows one real decision to its end.

### 3.1 DCS

DCS, short for destination control system, comes from the study of Vallavaraj [2], as does the simulator that we use. The study compares five basic methods. Four of them are for conventional buildings, where passengers only press a button for up or down. DCS is the only one in which the passenger enters the target floor and is given a car at once. It is therefore the only one of the five that fits the problem of Chapter 2, and we compare our method with it. The principle behind its cost was described earlier by Smith and Peters [3], and our method uses it too.

The study also adds two rules to DCS, called DCS-P1 and DCS-P0. They give priority to passengers with disabilities, such as wheelchair users. Both can move other passengers to another car to make room for a passenger with priority, and DCS-P0 also ignores the delay that this passenger causes to others. All other passengers are treated exactly as in DCS. In our problem nobody has priority, so both rules would make the same choices as DCS, and we do not test them separately.

For each car, DCS adds two times: the time that the new passenger needs to reach the target floor, and the delay that this passenger causes to the people who already belong to the car, for example through an additional stop. The passenger is given the car with the smallest sum:

$$J_{DCS}(c) = \underbrace{(T_c - t)}_{\text{new passenger}} + \underbrace{\sum_k n_k \max(0,\ \tau'_k - \tau_k)}_{\text{delay to the others}} + \underbrace{600\ \mathrm{s} \cdot F_c}_{\text{car too full}} \qquad (6)$$

- **The new passenger.** *t* is the present time, and *T_c* is the time at which car *c* is planned to reach the target floor. The difference is the time that the new passenger needs.
- **The delay to the others.** The sign Σ adds up all stops *k* that are already planned for the car. For each of them, *τ_k* is the planned time without the new passenger and *τ'_k* the planned time with this passenger. The difference is the delay of the stop. It is multiplied by *n_k*, the number of people who get in or out there, not counting the new passenger. Someone who is still waiting for the car is counted at two stops, the pickup and the drop-off. If both are delayed by 10 s, this adds 20 s to the cost.
- **A car that is too full.** *F_c* is 1 if, according to the plan, the car has no free place when the new passenger is to get in, and 0 otherwise. The additional 600 s make sure that such a car is chosen only when there is hardly any alternative.

For example, suppose that a car would bring the new passenger to the target floor in 40 s, and that the additional stop delays two people by 9 s each. The car has enough places. Its cost is 40 + 2 · 9 + 0 = 58 s. A car with a cost of 55 s would be preferred, even if the new passenger needed 50 s with it.

### 3.2 Our method: Load-Priced Allocation

DCS counts only the time of people who have already called. Suppose that it sends an empty car from the lobby to a high floor for one passenger. The car has no other passengers, so nobody is delayed, and the cost contains only the time of this passenger. However, the car is now busy until it has finished this route. If somebody calls in the lobby in the meantime, this person has to wait until a car comes back. The cost of DCS does not include this wait.

Our method takes it into account. Its cost has two parts. The first is the one that DCS uses too: the time of the new passenger and the delay to the others. The second is a price for every second by which the route of the car becomes longer. Between two cars that are about equally good for the present passengers, it therefore prefers the one that will be free again sooner:

$$J_{ours}(c) = J_{DCS}(c) + \underbrace{\mu\,(E'_c - E_c)}_{\text{price of the longer route}}, \qquad \mu = w \cdot \frac{N}{C} \qquad (7)$$

- **How much longer the route becomes.** *E_c* is the time at which car *c* finishes its planned route without the new passenger, and *E'_c* the time with this passenger. A route is finished when the doors have closed after the last planned stop. If the car then returns empty to the lobby, this trip is not part of the route. For a car with nothing to do, even if it is on its way back to the lobby, *E_c* is the present time.
- **The price of one second.** This is *μ*. It is the same for all cars, but it is calculated again for every decision.
- **How busy the building is.** *N* is the number of people who have been given a car and have not yet reached their target floor, whether they are waiting or riding. The new passenger is not counted. *C* is the number of cars, so *N*/*C* is the number of people per car. This is the load in the name of our method.
- **The weight.** *w* is a constant that we choose. It is the only parameter of the method.

For example, take a building with 4 cars, 20 people who wait or ride, and the weight 0.15. One second of route then costs 0.15 · 20 / 4 = 0.75. If a car's route would become 20 s longer, 0.75 · 20 = 15 s are added to its cost. With only 4 people who wait or ride, the same route would add 3 s.

**Why the price depends on the number of people.** A busy car matters more when many people use the elevators, because somebody else will probably call soon. In an empty building the price is 0. The number of people is only a simple sign of future demand and not a forecast.

**What the weight does.** The weight decides how much the next passenger counts against those who have already called.

- With *w* = 0 the price disappears and the method is exactly DCS. Every difference between the two methods therefore comes from the weight.
- With a larger *w*, the method prefers cars whose route hardly changes, usually because they already stop on the way. It accepts that the present passengers may arrive later.

Chapter 4 describes how we chose *w* = 0.15 and what other values do.

### 3.3 One decision, step by step

Figure 2 shows one decision from our simulation, in a building with 10 floors above the lobby and three cars, in lunch traffic at 50 % load. Passenger 1, on floor 4, wants to go down to the lobby. Car A comes down from floor 9 and stops on floor 4 anyway, because somebody gets out there. Car B stands empty in the lobby. Car C, which is not drawn, is on floor 4, where its doors are just opening, and then goes up to floor 8.

![Figure 2](../charts/dcs-example.png)

**Figure 2.** One decision in which the methods differ, and what follows from it. The times are measured in two runs that differ only in this decision. Pictures 2 and 3 show two moments together: passenger 2 calls after 8 s, and the cars open on floor 4 after 15 s. Car C is not shown.

Three people are riding and there are three cars, so one second of route costs *μ* = 0.15 · 3 / 3 = 0.15 (Table 3). The plan of car C contains a stop on floor 4 that will not take place, because of an inaccuracy in the simulator (Section 4.1). Without it, the route would become 34.6 s longer and not 18.5 s. Car C has the highest cost in both cases.

**Table 3.** The cost of each car for passenger 1, in planned seconds. The lowest cost of each method is in bold.

| | Car A | Car B | Car C |
|---|---|---|---|
| Time of passenger 1 to the lobby | 33.2 | 32.5 | 52.8 |
| Delay to others | 0 | 0 | 0 |
| **Cost of DCS** | 33.2 | **32.5** | 52.8 |
| Route becomes longer by | 18.5 | 38.7 | 18.5 |
| Price of the longer route (× 0.15) | 2.8 | 5.8 | 2.8 |
| **Cost of our method** | **36.0** | 38.3 | 55.6 |

DCS chooses car B, to save passenger 1 a planned 0.7 s. Car B leaves the lobby empty after 4 s. After 8 s passenger 2 calls in the lobby and has to wait. After 15 s cars A and B open on floor 4 at almost the same moment, although one of them would have been enough. Passenger 2 waits 25 s for car B to return.

Our method chooses car A, because its route becomes only 18.5 s longer, against 38.7 s for car B. Car B is still in the lobby when passenger 2 calls, and passenger 2 gets in without waiting.

Passenger 2 reaches the target floor in 29 s instead of 57 s. Passenger 1 needs 43 s instead of 36 s, mostly because another person calls on floor 4 while the doors of car A are closing, so they open again. These measured times are longer than the planned ones, which end when the car arrives and cannot include people who call later. In total, the decision changed the times of eight passengers: passenger 1 arrived later, the other seven arrived earlier, and together they saved 34 s.

The weight decides this case. Here any weight above about 0.035 gives car A, and any smaller one gives car B, as DCS does.

We chose this example because it is easy to follow, and not every decision ends so well. In both runs all other decisions were made by our method. If DCS makes all decisions of the run, passengers 1 and 2 need 33 s and 52 s. The comparison in Chapter 4 uses complete runs of each method.

## 4. Experiments and results

This chapter describes the simulator, the buildings and the traffic, and the course of the experiment. It then gives the results, explains them, and shows how you can repeat the experiment on your own computer. The last section describes the experiment with the ESP32.

### 4.1 The simulator

We used liftsim, the open-source simulator from the study of Vallavaraj [2]. We did not change it. It already calculates the cost of DCS, which is also the first part of our cost. To run our method, we therefore only had to add the price of Equation (7).

The simulator imitates a building over time. It moves from one event to the next: a passenger calls, a car arrives at a floor, the doors have opened, a passenger has got in, the doors have closed. For every event it updates the positions of the cars and the people in them. At the end we know for each passenger the time of the call, the time at which the doors of the car began to open, and the time at which the passenger got out.

The travel time of a car from one stop to the next depends on the distance *d*, the rated speed *v* and the acceleration *a*:

$$t_{\text{travel}}(d) = 0.5\ \mathrm{s} + \begin{cases} d/v + v/a & \text{if } d \ge v^2/a \\ 2\sqrt{d/a} & \text{otherwise} \end{cases} \qquad (8)$$

The 0.5 s are the delay at the start. On a long way the car reaches its rated speed, which is the first case; on a short one it has to brake before that, which is the second case. The floors are 3.6 m apart. In the example of Section 3.3, the way over four floors is 14.4 m long and takes 0.5 + 14.4 / 1.6 + 1.6 / 1.0 = 11.1 s.

At a stop, the doors need 2 s to open and 3 s to close, and each person needs 1.2 s to get in or out. A car takes people up to 80 % of its rated load. This is the number of places *Q* in Equation (3).

**Checks.** Vallavaraj reports that the simulator agrees within 2 % with the classical calculation of the time for a round trip of a car [2]. We checked our addition in two ways. With the weight 0, our program gave exactly the published results of DCS in all 1,080 runs that we compared (54 scenarios of that study, 20 repetitions of each). To make the experiment faster, we also wrote the calculation of the cost in C++; in 60 runs over all buildings it made the same 127,303 choices as the original Python code.

**An inaccuracy in the plans.** After the experiment we found a small error in the simulator. While the doors of a car open, the simulator also plans a second, later stop on the same floor for the people who are getting out there. This stop will not take place. It happens with both methods. We therefore repeated the check (Section 4.3) with corrected plans. Our method was then 4.7 % faster than DCS on average instead of 5.2 %, and our conclusions stay the same. Section 4.4 gives the details. All other results in this paper come from the original simulator.

### 4.2 Buildings, traffic and load

**Buildings.** We studied 20 buildings: every combination of five heights and four numbers of cars. Three of them (10 floors with 3 cars, 16 with 4, and 24 with 6) come from the study of Vallavaraj, and the other 17 are our own. Taller buildings have larger and faster cars, as Table 4 shows.

**Table 4.** The buildings. The capacity is the number of people whom the cars can carry up from the lobby in five minutes.

| Floors above the lobby | Places per car (*Q*) | Speed (m/s) | Acceleration (m/s²) | Capacity with 3 / 4 / 6 / 8 cars |
|---|---|---|---|---|
| 10 | 10 | 1.6 | 1.0 | 75 / 100 / 150 / 200 |
| 16 | 13 | 2.5 | 1.0 | 76 / 101 / 151 / 202 |
| 24 | 16 | 3.5 | 1.2 | 77 / 102 / 153 / 204 |
| 32 | 16 | 5.0 | 1.2 | 74 / 98 / 147 / 196 |
| 40 | 16 | 6.0 | 1.2 | 71 / 94 / 141 / 188 |

**Traffic.** Each passenger makes one of three kinds of trip: from the lobby to another floor, from another floor to the lobby, or between two other floors. The three kinds of traffic differ in how often each trip occurs (Table 5). All floors are equally likely.

**Table 5.** The kinds of traffic, with the shares of the trips.

| Traffic | From the lobby | To the lobby | Between other floors |
|---|---|---|---|
| Morning | 85 % | 10 % | 5 % |
| Lunch | 40 % | 40 % | 20 % |
| Evening | 5 % | 85 % | 10 % |

**Load.** The same number of passengers can be few for one building and many for another. We therefore measure the load relative to the capacity of the building:

$$\text{load} = \frac{\text{people who call in five minutes, on average}}{\text{capacity of the building in five minutes}} \qquad (9)$$

The capacity comes from the classical calculation, in which every car leaves the lobby full, stops at the expected number of floors and returns empty [13]. The building with 10 floors and 3 cars has a capacity of 75 people. At a load of 50 %, about 37 people call in five minutes, and at 130 % about 97.

We used the six load levels of Vallavaraj's study: 50, 70, 85, 100, 115 and 130 %. The capacity is always that of cars that carry people up from the lobby, even when we study lunch or the evening. A load of 100 % is therefore a reference and not a fixed limit. At lunch the cars carry people in both directions, and almost every building could still serve 130 %. In the evening, a load above 100 % was already too much for some of the buildings.

The 20 buildings, three kinds of traffic and six load levels give 20 · 3 · 6 = 360 scenarios.

### 4.3 The course of the experiment

**One run.** A run simulates 75 minutes. The first five minutes are not measured, because the building is still empty at the start. We measure everyone who calls between minute 5 and minute 60. The last 15 minutes are there so that each of these passengers can be followed for at least 900 s, the limit in Equation (1).

**The same passengers for all methods.** In every repetition, each method gets exactly the same passengers, who call at the same times on the same floors. A difference between the methods therefore cannot come from one of them having easier passengers. Each scenario was repeated 20 times with different passengers.

**Two stages.** If we chose the weight and measured its success with the same passengers, the result could look better than it is. We therefore separated the two:

1. **Search.** We tried eight weights, 0 (DCS), 0.02, 0.05, 0.1, 0.15, 0.25, 0.5 and 1, in all scenarios: 360 · 8 · 20 = 57,600 runs. The rule for the choice was fixed in advance: we take the weight with the best mean over all scenarios.
2. **Check.** We ran the chosen weight on new passengers, together with DCS and with a third weight, 0.25, the value from our earlier project: 360 · 3 · 20 = 21,600 runs. All results in Section 4.4 come from this stage.

We wrote the rules of the experiment down before the runs. We already knew from an earlier test, with the passengers that Vallavaraj published, that a weight of 0.1 was on average 3.9 % faster than DCS over 36 scenarios. This is one more reason why we used only new passengers here.

**The measure.** For each scenario *s*, we compare the mean time of the two methods:

$$\Delta_s = 100 \cdot \left( \frac{\text{RT900 of our method in } s}{\text{RT900 of DCS in } s} - 1 \right) \qquad (10)$$

Here RT900 in a scenario is the mean of its 20 repetitions. A value of −5 means that our method is 5 % faster, and +5 that it is 5 % slower. The main result is the mean of Δ over all 360 scenarios, so that every scenario counts the same.

**The choice of the weight.** Figure 3 shows the result of the search. A small weight helps almost everywhere. In a busy morning, a large weight does great harm; in the other scenarios the time continues to fall up to a weight of 0.25. The best mean over all scenarios belongs to 0.15 (−5.1 %), and we used this weight in the check. The weight 0.1 was almost as good (−5.0 %), so we do not claim that 0.15 is the best possible value.

The rule looks only at the mean over all scenarios, and this has a disadvantage. In the 40 scenarios of the busy morning, the weight 0.05 was the best: it was 4.2 % faster than DCS, while 0.15 was 9.9 % slower. In the other 320 scenarios, however, 0.05 brought only half of the gain, 3.5 % instead of 7.0 %. These scenarios are the large majority, so the rule chose 0.15. Section 4.5 returns to the smaller weight.

![Figure 3](../charts/dcs-weight.png)

**Figure 3.** The effect of the weight in the search stage. The blue line shows the 40 scenarios with morning traffic and a load above 100 %, the grey line all others. Below 0, our method is faster than DCS. The blue line leaves the picture and continues to +63 % at the weight 0.5 and +70 % at 1. The horizontal axis is not to scale.

### 4.4 Results

Over all scenarios, our method shortened the time from call to target floor by 5.2 % (Table 6).

**Table 6.** The main result, on new passengers. The measures are defined in Section 2.2. The first two columns are means over all scenarios. The last one is the mean of the differences in the single scenarios, so it is not exactly the ratio of the first two.

| | DCS | Our method | Mean difference |
|---|---|---|---|
| Time from call to target floor (RT900) | 113.3 s | 108.3 s | −5.2 % |
| Mean wait, up to 600 s | 62.0 s | 55.9 s | −14.4 % |
| 95 % time: only 5 % of the passengers need longer | 202.1 s | 190.1 s | −6.2 % |
| Passengers who needed more than 900 s | 0.51 % | 0.43 % | |

Because the passengers are random, another set of passengers would give a slightly different number. We estimated this uncertainty by drawing the 20 repetitions of each scenario again at random, with replacement, 10,000 times. In 95 % of the draws the result was between −5.4 % and −5.0 %, so chance does not explain the difference.

**The gain comes from the wait.** Up to a load of 100 %, the wait became shorter in all 240 scenarios, while the ride became slightly longer in 232 of them. This is what we expect from the method: more people share a car, so the cars stop more often on the way, but a car is free sooner for the next passenger.

**The slowest passengers gain too.** The better mean is not paid for by a few passengers who arrive very late. The time that only 5 % of the passengers exceed became 6.2 % shorter on average, and it was shorter in 332 of the 360 scenarios. The exception is again the morning above a load of 100 %, where it became 9.2 % longer. In the other 320 scenarios it was 8.1 % shorter. We added this measure after we had seen the main result, because a mean can hide a few passengers who arrive very late, and we wanted to know whether this happens here.

**The result depends on the traffic and the load.** Our method was faster in 330 of the 360 scenarios: in all 120 at lunch, in all 120 in the evening, and in 90 of the 120 in the morning. On average it was 7.4 % faster at lunch and 8.3 % faster in the evening. Figure 4 shows where the losses are. In the morning, our method was 4.6 % faster up to a load of 100 %, but 9.3 % slower above it. The largest loss was 67 %, in the building with 10 floors and 8 cars at a load of 130 %.

![Figure 4](../charts/dcs-overview.png)

**Figure 4.** Mean difference in the time from call to target floor between our method and DCS, over the 20 buildings. On average, our method is faster everywhere except in the morning above a load of 100 %. The grey line is the mean of lunch and evening. At a load of 130 %, the difference is −6.7 % at lunch and −11.2 % in the evening.

**The gain grows with the building.** Up to a load of 100 %, it rose from 5.1 % with 10 floors to 7.7 % with 40 floors, and from 4.9 % with 3 cars to 7.6 % with 8 cars. The height includes the larger and faster cars of the tall buildings, so we cannot separate these effects.

**The best weight depends on the load.** The third weight, 0.25, was better than 0.15 by 1.7 percentage points up to a load of 85 %, but worse by 22 points in the morning above 100 %. No single weight is therefore best everywhere.

**The result with corrected plans.** With the correction of Section 4.1, our method was faster than DCS in 324 scenarios instead of 330, and by 4.7 % on average instead of 5.2 %. At lunch and in the evening the result hardly changed. In the morning above a load of 100 %, the loss grew from 9.3 % to 13.1 %, and the largest loss from 67 % to 104 %. With the weight 0.05, our method was still faster there in 37 of the 40 scenarios, by 3.2 % on average.

### 4.5 Why the weight helps, and when it does harm

**Why it helps.** To see what the weight changes, we asked both methods for their choice in exactly the same situation. Table 7 shows the passengers who called in the lobby in the morning, at a load of 100 %. The methods disagreed in 39 % of these choices.

**Table 7.** What the chosen car does when the two methods disagree (lobby, morning, load 100 %). One run for each of the 20 buildings, in which our method made the decisions. The numbers are rounded.

| The chosen car | DCS | Our method |
|---|---|---|
| starts a new trip for this passenger | 88 % | 5 % |
| already stops at the target floor | 0 % | 27 % |
| already makes a trip and gets one more stop | 12 % | 67 % |

DCS usually starts a new trip, because this delays nobody who has already called. Our method usually adds the passenger to a trip that is already planned. Over all three kinds of traffic at this load, when the methods disagreed, our choice made the route longer by 31 s less than the choice of DCS and picked up the new passenger 25 s earlier. Because the ride was longer, this passenger was planned to arrive only 9 s earlier. In return, the other passengers of the car were delayed by 24 s more, all of them together. The next passenger benefits: in separate runs of the two methods at this load, the cars of our method had 13 to 16 % less route left when somebody called, depending on the kind of traffic.

**When it does harm.** Adding passengers to a planned trip helps as long as the cars have free places. When every car leaves the lobby full, adding passengers to a trip does not bring more people up. It only adds stops, and every trip takes longer. Table 8 shows this for our largest loss. People are also left behind more often and need a new decision (Section 2.4). In the morning above a load of 100 %, there were 1.7 decisions per passenger with DCS and 1.9 with our method. Up to a load of 100 % there was almost exactly one.

**Table 8.** The building with 10 floors and 8 cars, morning, load 130 %, from minute 5 to minute 60. Means of the 10 runs of the test described below.

| | DCS | Our method |
|---|---|---|
| Target floors per trip from the lobby | 3.6 | 4.4 |
| Trips from the lobby | 243 | 230 |
| People per trip (10 places) | 9.7 | 10.0 |
| People who left the lobby | 2,360 | 2,290 |
| People waiting at minute 60 | 102 | 171 |

The price makes this worse, because it grows with the number of people, *N* in Equation (7). More people arrive than the cars can carry, so the queue grows. The price of one second then rises, in this building from 1.0 after five minutes to 4.1 after an hour. A new trip looks more and more expensive, more stops are added to the existing trips, and the queue grows faster still.

**A test of this explanation.** If the growing price is the cause, the loss should disappear when the price cannot grow without limit. We therefore ran our method once more, with 10 repetitions of each scenario and with an upper limit: for the price, the number of people per car was counted only up to half of the places in a car. Nothing else was changed. In the morning above a load of 100 %, our method without the limit was 9.7 % slower than DCS, and with the limit it was 1.9 % faster. Up to a load of 100 %, the limit changed the mean result by less than one percentage point. Figure 5 shows the queue in the building of Table 8.

![Figure 5](../charts/dcs-queue.png)

**Figure 5.** People waiting in the building with our largest loss (10 floors, 8 cars, morning, load 130 %), mean of 10 runs. With an upper limit on the price, the queue is similar to that of DCS and shorter at the end of the hour.

This test used a third set of passengers, which is why the loss is 9.7 % here and 9.3 % in Section 4.4. We designed it after we had seen the losses. The limit explains the loss. It is not part of our method, and the results in Section 4.4 do not include it.

**Why the evening is different.** In the evening, many cars are full too, but our method was faster in all 40 scenarios above a load of 100 %. The likely reason is the target floor. In the morning, an additional passenger often adds another target floor to the trip. In the evening, most passengers go to the lobby, so a shared car needs no additional stop to let them out. In our runs above a load of 100 %, our method made 6.8 % more stops per trip than DCS in the morning, and 0.6 % fewer in the evening.

**A smaller weight in the busy morning.** If the price becomes too high there, a smaller weight should help as well. In the search stage, 0.05 was faster than DCS in 39 of the 40 scenarios with morning traffic above a load of 100 %. After we had seen the losses, we also ran it with the passengers of Section 4.4. It was faster than DCS in all 40 scenarios, by 4.6 % on average (95 % of the draws between 3.9 % and 5.2 %). A price on the route is therefore useful even when the cars are full, as long as it is small.

Above a load of 100 %, the numbers also depend on the length of the run. If more people arrive than the cars can carry, the queue grows for as long as the run lasts. These results therefore hold for the 55 minutes that we measured.

### 4.6 Repeating the experiment on your own computer

Everyone can repeat the experiment and see the results. The code, the saved results and the instructions are public [12]. A computer with Python 3.13, Git and an internet connection is enough. We tested this on Windows 11. After the installation, one command is needed:

```
python demo.py
```

It repeats 120 of the 21,600 runs of the check, which takes about two minutes on our computer, and compares every value with the saved results. The command `python demo.py --full` repeats both stages of the experiment, 79,200 runs, in about 80 minutes. We did this once with a fresh copy of the project, and all 79,200 runs were equal to the saved ones. This is possible because the random passengers are always created from the same starting numbers.

At the end, a page opens in the browser (Figure 6). It shows the same building twice, side by side, once with DCS and once with our method, with the same passengers. The reader can watch three runs that were recorded on this computer a moment before: the example of Section 3.3, a lunch hour, and our largest loss.

![Figure 6](images/page-lunch.png)

**Figure 6.** The page that opens after the experiment, here with a lunch hour in a building with 16 floors and 4 cars at a load of 85 %. Both buildings have the same passengers. The picture shows minute 25; the small chart at the bottom shows how many people wait during the whole hour, and that this number is sometimes higher with our method. Over the hour, the mean time was 82 s with DCS and 76 s with our method.

### 4.7 The experiment with the ESP32

In a building, the method would have to run on a small controller and not on a PC. We therefore checked whether both methods also run on an ESP32, a cheap microcontroller. We used a Waveshare ESP32-S3-Zero.

**The setup.** The simulator runs on the PC and plays the role of the building. When a passenger calls, the PC sends the state of all cars to the ESP32 over WiFi. The ESP32 plans the routes, calculates the cost of every car and answers with the number of the chosen car. The simulated time stands still during the question, so the speed of the board does not influence the results. The board runs the same C++ code as the PC. One program serves both methods, because they differ only in the weight: 0 for DCS and 0.15 for our method.

**The memory.** The program on the PC uses large tables, about 300 KB for each car. The board has far less memory, so we reduced them to 47 KB for all cars together. The board can therefore serve at most 8 cars, 64 floors including the lobby, and 128 planned stops for each car, which is enough for all our buildings.

**The result.** The ESP32 made all decisions in 122 complete runs: 60 scenarios and the example of Section 3.3, each with both methods. The 60 scenarios are the 20 buildings with each of the three kinds of traffic, and each scenario uses one of the six load levels in turn. We compared every decision with that of the PC. All 242,191 were the same.

The ESP32 needed 1 to 3.3 ms for one decision, depending on the building (median of each run), and never more than 4.3 ms. With the message over WiFi and back, it took 5 to 9 ms, and 106 ms in the slowest case. A passenger does not notice this.

In these 60 scenarios our method was 5.2 % faster than DCS and won 56 of them. This is only one run for each scenario, so our conclusions rest on the larger experiment. The board shows that the methods also work on real hardware. A recording of a live run, in which the ESP32 chooses the cars for both methods side by side, is part of the project [12] (Figure 7).

![Figure 7](images/esp32-live.png)

**Figure 7.** A picture from the recording of the live run, 16 s after passenger 1 of Section 3.3 has called. With DCS, passenger 2 is waiting in the lobby; with our method, passenger 2 is already on the way up in car B. The ESP32 chose the cars in both buildings, and the times on the page include the message over WiFi. Here each method makes all decisions of its run, so the left building differs slightly from Figure 2.

## 5. Summary and conclusions

### 5.1 Summary

A smart building has to decide at the moment of the call which car takes a passenger, without knowing who will call next. In this paper we compared two algorithms for this decision. DCS gives the passenger the car with the lowest cost for the people who have already called. Our method, Load-Priced Allocation, comes from an earlier project of ours. It uses the same cost and adds a price for every second by which the route of the car becomes longer. One number, the weight, sets the strength of this price. With the weight 0 the two methods are the same, so we could measure exactly what the weight changes.

We ran both methods with the same passengers in 360 scenarios: 20 buildings, three kinds of traffic and six load levels. We chose the weight in a first stage and measured its effect on new passengers in a second one. Both methods also ran on an ESP32, which made the same decisions as the PC.

### 5.2 Conclusions from the comparison

1. **The weight has a clear effect, and on average it helps.** With the weight 0.15, the mean time from call to target floor became 5.2 % shorter, and our method was faster than DCS in 330 of the 360 scenarios.
2. **The gain comes from a shorter wait.** Our method adds a passenger to a trip that is already planned, where DCS usually starts a new one. The ride becomes slightly longer, but a car is free sooner for the next passenger.
3. **The same weight does harm in a busy morning, when the cars are already full.** In the morning above a load of 100 %, our method with the weight 0.15 was 9.3 % slower than DCS. The price grows with the queue, the cars stop at more floors on each trip, and the queue grows further.
4. **A smaller weight helps there too.** In a test that we added after we had seen the losses, our method with the weight 0.05 was 4.6 % faster than DCS in the same scenarios. The price itself is therefore not wrong in a busy morning; 0.15 is only too much.
5. **No single weight is best in every situation.** A larger weight was better at a low load and much worse in a busy morning. The value 0.15 is a compromise.

This leads to a simple conclusion: the weight should change with the time of day. A small weight is right for the busy morning hours, and a larger one, such as 0.15, for the rest of the day. Section 5.4 describes this.

### 5.3 Patterns in the scenarios

When we looked at all scenarios together, some patterns appeared again and again. We found them after we knew the results, mostly with the passengers of the search stage. They show what should be tested next, but they are not proven results.

- **A small weight almost never does harm.** With the weight 0.05, our method was faster than DCS in 359 of the 360 scenarios of the search stage, and in the remaining one it was only 1 % slower. The mean gain was smaller, 3.6 %.
- **The busier the building, the smaller the best weight.** In 53 of the 60 combinations of building and traffic, the best weight at a load of 130 % was smaller than at 50 %.
- **In the morning, the best price of one second hardly changes.** The price of one second is *μ* in Equation (7). We estimated it from the number of passengers and their mean time. With the best weight for each load, it stayed between about 0.6 and 1.4. With the fixed weight 0.15, it rises to about 5 at a load of 130 %. This is another sign that the price becomes too high there, and not that a price is wrong in itself.
- **The losses begin when DCS itself begins to fall behind.** In the morning, we compared the time of DCS at each load with its time at 50 % in the same building. As long as it was less than 1.5 times as long, our method lost in none of 46 scenarios. When it was 1.5 to 2 times as long, our method lost in 3 of 33, and when it was longer still, in 27 of 41.
- **The best weight depends on the traffic and the load, and hardly on the building.** Table 9 shows this. For each row, we chose the weights with one half of the runs and measured the result with the other half.

**Table 9.** What we gain if the weight may depend on the situation. Means of 50 random divisions of the runs into two halves.

| The weight is chosen for | Mean difference to DCS | Largest loss |
|---|---|---|
| all scenarios together (one weight) | −5.1 % | 84 % |
| each building | −5.4 % | 35 % |
| each load | −7.0 % | 10 % |
| each kind of traffic | −7.1 % | 4 % |
| each kind of traffic and load | −8.2 % | 3 % |

The largest loss of a method depends strongly on the passengers. With the weight 0.15, it was 67 % with the passengers of Section 4.4, 90 % with those of the search stage, and 60 % with those of Section 4.5. The mean difference was almost the same each time (5.1 to 5.2 %).

### 5.4 How the method can be improved

The results suggest four improvements. We list them from the simplest to the most complex.

**1. A smaller weight in the busy morning hours.** With the weight 0.15, our method loses almost only when the cars are overloaded in the morning. If this happens at about the same time every day, the solution is simple. The operator can measure for some weeks when people call, and find the morning hours in which the load rises above 100 %. The controller then uses a small weight during these hours, for example 0.05, and 0.15 at all other times. This is easy to build: the program stays the same, and only one number changes with the time of day.

Our results show what this can bring. If we take the weight 0.05 in the 40 morning scenarios above a load of 100 % and 0.15 in the other 320, the mean gain rises from 5.2 % to 6.8 %. Our method is then faster than DCS in 358 of the 360 scenarios, and the largest loss falls from 67 % to 2 %. (With the correction of Section 4.1, the mean gain is 6.5 %, our method is faster in 353 scenarios, and the largest loss is 4 %.) The weight can also be set to 0 in the busy hours, which means that DCS itself is used there. The mean gain is then 6.3 %. This calculation assumes that the switch always happens at the right time. A real test must also include the change from one weight to the other during the day, and days on which the busy hours begin earlier or later than usual.

**2. An upper limit on the price.** This solution needs no timetable. The number of people per car is counted only up to half of the places in the car:

$$\mu = w \cdot \min\left(\frac{N}{C},\ \frac{Q}{2}\right) \qquad (11)$$

This is the limit that we used in Section 4.5 to test our explanation. In that test it raised the mean gain from 5.1 % to 6.1 %, the number of scenarios won from 330 to 349, and reduced the largest loss from 60 % to 6 %. We chose half of the places in order to isolate the cause of the loss, so another limit may be better. The limited method must now be tested as a method of its own, on new passengers.

**3. A weight that follows the traffic.** Instead of a fixed timetable, the controller can react to what happens. It sees where people call, where they want to go and how many of them are waiting. It could recognise the kind of traffic and the load from this and change the weight during the day. According to Table 9, the gain could reach about 8 %. This is an upper estimate, because in our experiment the traffic was known in advance and did not change.

**4. Grouping by target floor when the cars are full.** If every car leaves the lobby full, it no longer helps to save trips. It is then more important that each trip has few stops, so passengers with the same target floor should travel together. The controller can recognise this situation, because it knows how full the cars are. We have not tried this yet.

### 5.5 Limits of this study

- **The results come from a simulator.** We did not test the methods with a real elevator. The ESP32 was real, but the building around it was simulated. The simulator also has a small inaccuracy in its plans (Section 4.1). With corrected plans, the mean gain was 4.7 % instead of 5.2 %.
- **The traffic was simple.** Within one run the average rate did not change, and all floors were equally likely. In a real building the traffic changes during the day, and some floors are busier than others.
- **The people were simple too.** Everyone entered a target floor, took the correct car and needed the same time at the door. Passengers with special needs were not included.
- **The building was simplified.** Nobody had to walk to the car, and every car served every floor, even in the tallest buildings. Free cars always returned to the lobby, although another floor may be better in the evening. The system also knew at once who had not been able to get into a full car.
- **Not all buildings are realistic.** A building with 40 floors and only 3 cars, for example, would hardly be built. We included such cases to see the whole range. None of the buildings has floors below the lobby.
- **We compared our method with one other method.** DCS fits our problem and its code is public, but there are other methods for destination control, and our results say nothing about them.

### 5.6 Final remark

A decision for one passenger also changes the time of the passengers who call later. DCS does not count this effect. A simple price on the route time is enough to include it, and one number controls how strong it is. Our experiment shows that this price shortens the time in most situations, and also where it must be kept small: in a busy morning, when the cars are already full.

## References

[1] R. C. Larson, "Perspectives on queues: Social justice and the psychology of queueing," *Operations Research*, vol. 35, no. 6, pp. 895–905, 1987. doi:10.1287/opre.35.6.895

[2] A. I. B. Vallavaraj, "Priority boarding in lift group control: A simulation study of its cost to other passengers and of a priority-aware destination control rule," preprint, Preprints.org, 2026. doi:10.20944/preprints202611.1795.v1. Code: github.com/alanvallavaraj/liftsim (commit fbe61f0)

[3] R. Smith and R. Peters, "ETD algorithm with destination dispatch and booster options," presented at ELEVCON Milan, 2002; also in *Elevator World*, July 2002. peters-research.com

[4] B. Hiller and A. Tuchscherer, "Real-time destination-call elevator group control on embedded microcontrollers," in *Operations Research Proceedings 2007*, pp. 357–362. Springer, 2008. doi:10.1007/978-3-540-77903-2_55

[5] J. R. Fernández and P. Cortés, "A survey of elevator group control systems for vertical transportation: A look at recent literature," *IEEE Control Systems Magazine*, vol. 35, no. 4, pp. 38–55, 2015. doi:10.1109/MCS.2015.2427045

[6] R. H. Crites and A. G. Barto, "Elevator group control using multiple reinforcement learning agents," *Machine Learning*, vol. 33, no. 2–3, pp. 235–262, 1998. doi:10.1023/A:1007518724497

[7] J. Wan, K. Lee and H. Shin, "Traffic pattern-aware elevator dispatching via deep reinforcement learning," *Advanced Engineering Informatics*, vol. 61, 102497, 2024. doi:10.1016/j.aei.2024.102497

[8] J. Koehler and D. Ottiger, "An AI-based approach to destination control in elevators," *AI Magazine*, vol. 23, no. 3, pp. 59–78, 2002. doi:10.1609/aimag.v23i3.1657

[9] D. N. Nikovski and M. Brand, "Marginalizing out future passengers in group elevator control," in *Proceedings of the 19th Conference on Uncertainty in Artificial Intelligence (UAI)*, pp. 443–450, 2003. arXiv:1212.2499

[10] J. Sorsa, H. Ehtamo, J.-M. Kuusinen, M. Ruokokoski and M.-L. Siikonen, "Modeling uncertain passenger arrivals in the elevator dispatching problem with destination control," *Optimization Letters*, vol. 12, no. 1, pp. 171–185, 2018. doi:10.1007/s11590-017-1130-0

[11] J. Zhang, A. Tsiligkaridis, H. Taguchi, A. Raghunathan and D. Nikovski, "Transformer networks for predictive group elevator control," in *2022 European Control Conference (ECC)*, pp. 1429–1435, 2022. doi:10.23919/ECC55457.2022.9838059. arXiv:2208.08948

[12] The code, results and instructions of this paper: github.com/aviya1221/final-project-assignment-3. The earlier project, in which our method was developed: github.com/aviya1221/ASG3_OOP

[13] G. Barney and L. Al-Sharif, *Elevator Traffic Handbook: Theory and Practice*, 2nd ed. Routledge, 2016. doi:10.4324/9781315723600
