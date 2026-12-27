"""Our allocation rule inside the benchmark's simulator.

The benchmark's DCS gives a new passenger to the car with the lowest

    cost = time to destination of the new passenger + delay to the car's other passengers

We add one term, the load price of our `weighted` method (app/elevator_sim/weighted.py):

    + mu * (how much later the car finishes its route)
    mu = load_price * (people on board or waiting for a car) / (number of cars)

A longer route also delays people who have not called yet. In an almost empty building
there is nobody to delay, so mu is near 0; in a busy building a longer route costs more.

Only the choice of the car changes. The cars, doors, boarding and passengers stay the
benchmark's. Its cars never carry a rider away from the target floor, so this is the
"Classic" setting of our method (no detours), not the official "Balanced" one.
The default load price, 0.1, was chosen in the pilot (notes/pilot-log.md); our project uses 0.25.
"""
from bench import Sim

UP, DOWN = 1, -1


class OurSim(Sim):
    def __init__(self, building, arrivals, t_end, load_price=0.1, **options):
        super().__init__(building, "DCS", arrivals, t_end, **options)
        self.load_price = load_price

    def _mu(self):
        """Price of one second of extra route time, the same for all cars."""
        people = sum(c.load + sum(len(waiting) for waiting in c.pick.values()) for c in self.cars)
        return self.load_price * people / len(self.cars)

    def _route_end(self, visit, people_at):
        """Time at which the doors close after the last planned stop (now, if there is none)."""
        if not visit:
            return self.now
        last = max(visit.values())
        moving = sum(people_at[stop] for stop, t in visit.items() if t == last)
        return last + self.b.t_open + self.b.t_p * moving + self.b.t_close

    def _alloc_dcs(self, i, exclude=-1):
        """The benchmark's DCS rule plus the load price (the line marked OURS)."""
        src, dst = self.ao[i], self.ad[i]
        d = UP if dst > src else DOWN
        mu = self._mu()
        best, best_cost, best_load = None, float("inf"), None
        for c in self.cars:
            if c.i == exclude and len(self.cars) > 1:
                continue
            old, people_at, _ = self._plan(c)
            new, _, load = self._plan(c, (src, d, 1, {dst: 1}, self.size[i]))

            pickup = new.get(("x", src, d), self.now + 1e4)
            cost = new.get(("xd", dst), pickup + 1e4) - self.now          # the new passenger
            for stop, t_old in old.items():                               # delay to the others
                t_new = new.get(stop, t_old)
                if t_new > t_old:
                    cost += people_at[stop] * (t_new - t_old)

            with_new = {**people_at, ("x", src, d): 1, ("xd", dst): 1}
            cost += mu * (self._route_end(new, with_new) - self._route_end(old, people_at))  # OURS

            if load is None or load > self.cap:                           # the car would be full
                cost += 600.0
            cost += 1e-6 * c.i                                            # tie: lower car number
            if cost < best_cost:
                best, best_cost, best_load = c, cost, load
        return best, best_load
