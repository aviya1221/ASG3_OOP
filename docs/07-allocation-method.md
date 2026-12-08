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

## Baseline Methods

_TODO._

## Proposed Method

_TODO._

## Cost Function

_TODO._

## Pseudocode

_TODO._

## Complexity and Real-Time Budget

_TODO._

## Microcontroller Constraints

_TODO._

## Decisions

_TODO: `### ADR-n: <title>` blocks._

## Evaluation Plan

_TODO._
