// Building model (port of app/elevator_sim/config.py). Input: the class contract's
// simulation JSON as a parsed object (docs/08-data-formats.md).
import { floorDiv } from './pymath.js';

/** A contract `floors` value (range object or list) as a sorted list. */
export function floorsOf(spec) {
  if (Array.isArray(spec)) return [...spec].sort((a, b) => a - b);
  return Array.from({ length: spec.max - spec.min + 1 }, (_, i) => spec.min + i);
}

export class ElevatorSpec {
  /** @param e one entry of the contract's `building.elevators` */
  constructor(e) {
    this.id = e.id;
    this.servedFloors = new Set(floorsOf(e.floors));
    this.initialFloor = e.initial_floor;
    this.maxSpeed = e.max_speed_floors_per_s;
    this.acceleration = e.acceleration_floors_per_s2;
    this.doorOpenS = e.door_open_s;
    this.doorCloseS = e.door_close_s;
    this.maxPersons = e.max_persons;
    this.maxWeightKg = e.max_weight_kg;
    this.boardingMeanS = e.boarding_time_s.mean;
    this.boardingStdS = e.boarding_time_s.std;
    this.boardingMinS = e.boarding_time_s.min;
  }

  serves(floor) {
    return this.servedFloors.has(floor);
  }

  /** Trapezoidal travel time from rest to rest (doc 05 constraint 8). */
  travelTime(fromPos, toFloor) {
    const d = Math.abs(toFloor - fromPos);
    if (d <= 0) return 0;
    const v = this.maxSpeed, a = this.acceleration;
    return d >= v * v / a ? d / v + v / a : 2 * Math.sqrt(d / a);
  }

  capacityPersons(passengerWeightKg) {
    return Math.min(this.maxPersons, floorDiv(this.maxWeightKg, passengerWeightKg));
  }

  /** Boarding (or leaving) time for a standard-normal draw z. */
  boardingTime(z) {
    return Math.max(this.boardingMinS, this.boardingMeanS + this.boardingStdS * z);
  }
}

export class Building {
  /** @param config the contract's simulation JSON, parsed */
  constructor(config) {
    const b = config.building;
    this.name = b.name;
    this.floors = floorsOf(b.floors);
    this.lobby = b.metadata?.lobby_floor ?? this.floors[0];
    this.elevators = b.elevators.map((e) => new ElevatorSpec(e));
    this._byId = new Map(this.elevators.map((e) => [e.id, e]));
    this._check();
  }

  /** The contract rules that a wrong setting in the browser could break. */
  _check() {
    if (this._byId.size !== this.elevators.length) throw new Error('duplicate elevator id');
    if (!this.elevators.length) throw new Error('a building needs an elevator');
    if (!this.floors.includes(this.lobby)) throw new Error('lobby_floor is not a building floor');
    for (const e of this.elevators) {
      if (![...e.servedFloors].every((f) => this.floors.includes(f))) {
        throw new Error(`elevator ${e.id}: floors outside the building`);
      }
      if (!e.serves(e.initialFloor)) throw new Error(`elevator ${e.id}: initial_floor is not served`);
    }
  }

  spec(id) {
    const spec = this._byId.get(id);
    if (!spec) throw new Error(`unknown elevator ${id}`);
    return spec;
  }

  anyCarServes(src, dst) {
    return this.elevators.some((e) => e.serves(src) && e.serves(dst));
  }
}
