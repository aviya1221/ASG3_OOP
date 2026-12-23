// Everything a page needs from the engine.
import { BestInsertionAllocator, EtaAllocator, NearestCarAllocator } from './allocation.js';
import { WeightedAllocator } from './weighted.js';

export { Building, ElevatorSpec } from './config.js';
export { ElevatorCar, Passenger, Phase, SimulationEngine } from './engine.js';
export { LiveTraffic, PROFILES } from './traffic.js';
export { DEFAULT_SETTINGS, PRESETS, WeightedAllocator } from './weighted.js';

const METHODS = [NearestCarAllocator, EtaAllocator, BestInsertionAllocator, WeightedAllocator];

export const methodNames = () => METHODS.map((m) => m.NAME);

/** A method by its run-file name; `settings` matter to `weighted` only. */
export function createAllocator(name, building, { passengerWeightKg = 75, settings } = {}) {
  const Method = METHODS.find((m) => m.NAME === name);
  if (!Method) throw new Error(`unknown allocation method ${name}`);
  return new Method(building, passengerWeightKg, settings);
}
