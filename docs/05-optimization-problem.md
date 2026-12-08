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

_TODO._

## Inputs and Notation

_TODO._

## Decision Variables

_TODO._

## Objective Function

_TODO._

## Constraints

_TODO._

## Online and Real-Time Setting

_TODO._

## Evaluation Metrics

_TODO._

## Assumptions and Simplifications

_TODO._
