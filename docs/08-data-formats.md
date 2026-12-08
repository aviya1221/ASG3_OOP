<!--
LECTURER GUIDELINES: DATA FORMATS (assignment brief, To Do 6, 7, 10; lecture 02a API docs)
(Hidden on GitHub, visible when editing.)

Assignment To Do 6: "Define a detailed list of all the simulation parameters -
this should be agreed upon through the class (make it in a JSON format)."
Assignment To Do 7: "Define a time-based request allocation list: time, src,
target. Define an auto-generator of time-based requests that takes the
simulation JSON as input."
Assignment To Do 10: "The output of the simulator should be the same format as
the time-based request list, just with an allocation, and a line for each stop
(with elevator ID)."

Required sections:
1. Simulation parameters: every JSON field with name, type, unit, range, default
   and meaning (building, elevators, kinematics, doors, capacity, traffic profile,
   random seed, ...)
2. Request list format: columns time, src, target (+ any agreed extra columns),
   units, ordering, file type
3. Request generator: inputs (the simulation JSON), the traffic model, seeding
   (same seed -> same list), output location
4. Simulator output format: request-list columns + allocation (elevator ID), plus
   one line for each stop with the elevator ID
5. Examples: a small JSON, a few request lines, the matching output lines
6. Versioning and class agreement: schema version, link to the class-agreed
   schema, what changed and when

FOR OUR PROJECT
The JSON is the shared language between the allocation algorithm and the
realistic request generator. The class-agreed JSON schema lives in schemas/;
config/*.json must validate against it. check_docs.py checks that request lists
in data/requests/*.csv start with time,src,target, that outputs in results/*.csv
start with the same columns and carry an elevator ID column, and that every
JSON file parses.
-->

# Data Formats — Ex3: Smart Elevator Allocation System

## Simulation Parameters

_TODO: one row per JSON field (name, type, unit, range, default, meaning). Schema: `schemas/`._

## Request List Format

_TODO: `time, src, target`._

## Request Generator

_TODO._

## Simulator Output Format

_TODO: request-list columns + allocation, and a line for each stop with the elevator ID._

## Examples

_TODO._

## Versioning and Class Agreement

_TODO._
