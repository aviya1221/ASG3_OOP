"""Both methods side by side in the browser WHILE the ESP32 chooses the cars.

    python live.py --address 192.168.1.50:3333      the ESP32 (the address is in its log)
    python live.py --program                        its code as a program on the PC, for a rehearsal
    --save                                          keep the choices and times in results/

It is one whole run of each method, on the passengers of the example in the paper. Until 15 seconds
before the example it runs as fast as the board answers. Then it waits for the button on the
page and goes on at one simulated second per second. After that the rest runs fast again, and
every choice of both runs is compared with the Python code.

The two runs share one board: before a question of the other method, the board gets that method's
settings again. liftsim is not changed; each of its events only waits for its moment.
"""
import argparse
import json
import threading
import time
import webbrowser
from concurrent.futures import ProcessPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import lessons
from bench import ROOT, T_END, summarise
from board import ACCESS_POINT, METHODS, Board, BoardSim, Program, logged, save_log
from grid import building, passengers
from ours import OurSim
from record import PLACE, TEMPLATE, Recorded, number, scene

BEFORE, AFTER = 15, 68                          # seconds around the call of passenger 1
FLIGHTS, CHOICES = 30, 20                       # the page needs only the last ones


class Clock:
    """Free up to `low`, then real time from the press of the button to `high`, then free again."""
    def __init__(self, low, high, speed=1.0):
        self.low, self.high, self.speed = low, high, speed
        self.started, self.begin = threading.Event(), None
        self.waiting = set()                     # the runs that have reached `low`

    def start(self):
        if not self.started.is_set():
            self.begin = time.perf_counter()
            self.started.set()

    def now(self):
        if not self.started.is_set():
            return self.low
        return min(self.high, self.low + (time.perf_counter() - self.begin) * self.speed)

    def wait_for(self, t):
        if t <= self.low:
            return
        self.waiting.add(threading.get_ident())
        self.started.wait()
        rest = self.begin + (min(t, self.high) - self.low) / self.speed - time.perf_counter()
        if rest > 0:
            time.sleep(rest)


class Shared:
    """One board for several runs. ask() of a handle sends the settings of its method first if
    another run asked in between."""
    def __init__(self, link):
        self.link, self.lock, self.last = link, threading.Lock(), None

    def handle(self):
        return Handle(self)


class Handle:
    def __init__(self, shared):
        self.shared, self.hello = shared, None

    def ask(self, line):
        s = self.shared
        with s.lock:
            if line.startswith(b'{"type":"hello"'):
                self.hello = line
            elif s.last is not self:
                s.link.ask(self.hello)
            s.last = self
            start = time.perf_counter()
            reply = s.link.ask(line)
            self.took = time.perf_counter() - start      # this question only, without the settings
            return reply


class LiveSim(Recorded, logged(BoardSim)):
    """A recorded run whose events wait for the clock. The page reads it only between events."""
    clock = None

    def __init__(self, *args, **options):
        self.lock, self._now = threading.Lock(), 0.0
        super().__init__(*args, **options)

    @property
    def now(self):
        return self._now

    @now.setter
    def now(self, t):                            # liftsim sets it just before each event
        if self.clock is not None:
            self.lock.release()
            try:
                self.clock.wait_for(t)
            finally:
                self.lock.acquire()
        self._now = t

    def run(self):
        with self.lock:
            return super().run()

    def state(self, low):
        """What the page needs, up to the present event."""
        with self.lock:
            if not hasattr(self, "flights"):
                return {"cars": [{"f": [], "s": []} for _ in self.cars], "people": [], "choices": [], "n": 0}
            cars = []
            for c, flights, stops in zip(self.cars, self.flights, self.stops):
                f = [[number(a), s, c.target if e is None else e, number(b)] for a, s, e, b in flights[-FLIGHTS:]]
                cars.append({"f": f, "s": [[number(v) for v in stop] for stop in stops[-FLIGHTS:]]})
            people = []
            for p, called in enumerate(self.atl):
                if called > self._now:
                    break
                if not self.alight_t[p] < low - 5:
                    people.append([p, number(called), self.ao[p], self.ad[p], self.pcar[p],
                                   number(self.stepped_in.get(p)), number(self.alight_t[p])])
            choices = [[number(x["time"]), x["from"], x["to"], x["car"], x["round_trip_ms"]] for x in self.log[-CHOICES:]]
            return {"cars": cars, "people": people, "choices": choices, "n": len(self.log)}


class Show:
    """Both runs, the clock and the final check."""
    def __init__(self, link, speed=1.0):
        self.scenario, self.rep, self.first = lessons.EXAMPLE
        self.stream = passengers("why", *self.scenario, self.rep)
        self.call = float(self.stream["t"][self.first])
        self.clock = Clock(self.call - BEFORE, self.call + AFTER, speed)
        self.building, self.link = building(*self.scenario[:2]), link
        self.sims, self.check, self.error = [], None, None
        shared = Shared(link)
        for _, price in METHODS:
            sim = LiveSim(self.building, self.stream, T_END, shared.handle(), load_price=price)
            sim.clock = self.clock
            self.sims.append(sim)
        self.threads = [threading.Thread(target=self._run, args=(sim,), daemon=True) for sim in self.sims]

    def _run(self, sim):
        try:
            sim.run()
        except Exception as error:               # shown on the page and in the terminal
            self.error = f"{type(error).__name__}: {error}"

    def go(self):
        """Both runs and the comparison with the Python code. True if everything is equal."""
        for thread in self.threads:
            thread.start()
        for thread in self.threads:
            thread.join()
        if self.error:
            print("STOPPED:", self.error)
            return False
        equal = 0
        for (name, price), sim in zip(METHODS, self.sims):
            pc = logged(OurSim)(self.building, self.stream, T_END, load_price=price).run()
            same = sum(x == y for x, y in zip(pc.choices, sim.choices))
            if len(pc.choices) != len(sim.choices) or (summarise(pc.passenger_table(), T_END) != summarise(
                    sim.passenger_table(), T_END)):
                same = min(same, len(sim.choices) - 1)
            equal += same
            print(f"{name}: {same} of {len(sim.choices)} choices equal to the PC")
        total = sum(len(sim.choices) for sim in self.sims)
        self.check = {"equal": equal, "of": total}
        return equal == total

    def ready(self):
        """Both runs have reached the start of the real-time part."""
        return len(self.clock.waiting) == len(self.sims)

    def state(self):
        started = self.clock.started.is_set()
        phase = "error" if self.error else "live" if started else "ready" if self.ready() else "fast"
        # the clock is read first: the page must not be ahead of the events
        return {"t": self.clock.now(), "phase": phase, "error": self.error, "check": self.check,
                "runs": [sim.state(self.clock.low) for sim in self.sims]}

    def page(self):
        order = [lessons.CAR_A, lessons.CAR_B]
        order += [c for c in range(self.scenario[1]) if c not in order]
        board = "a rehearsal: the board's code on the PC" if isinstance(self.link, Program) else "ESP32"
        data = scene(self.scenario, self.state()["runs"], self.clock.low, self.clock.high, kind="example",
                     zero=self.call, marked=[self.first, self.first + 1], order=order, live=board)
        html = TEMPLATE.read_text(encoding="utf-8")
        assert html.count(PLACE) == 1
        return html.replace(PLACE, json.dumps([data], separators=(",", ":")))


def serve(show, port):
    """The page, its state and the start button, for this computer only."""
    class Handler(BaseHTTPRequestHandler):
        def answer(self, body, kind):
            body = body.encode()
            self.send_response(200)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/":
                self.answer(show.page(), "text/html")
            elif self.path == "/state":
                self.answer(json.dumps(show.state(), separators=(",", ":")), "application/json")
            else:
                self.send_error(404)

        def do_POST(self):
            if self.path == "/start" and show.ready():
                show.clock.start()
            self.answer("{}", "application/json")

        def log_message(self, *_):
            pass

    class Server(ThreadingHTTPServer):
        allow_reuse_address = False              # on Windows, two shows could share the port unnoticed

    try:
        server = Server(("127.0.0.1", port), Handler)
    except OSError:
        raise SystemExit(f"Port {port} is in use: close the other live.py, or choose another --port.") from None
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def main():
    parser = argparse.ArgumentParser(description="Both methods live, with the ESP32 choosing the cars (S35).")
    parser.add_argument("--address", default=ACCESS_POINT, help="address:port, from the board's log")
    parser.add_argument("--program", action="store_true", help="a rehearsal without the board")
    parser.add_argument("--save", action="store_true", help="save the choices and times in results/")
    parser.add_argument("--port", type=int, default=8035)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    with Program() if args.program else Board(args.address) as link:
        show = Show(link)
        serve(show, args.port)
        url = f"http://127.0.0.1:{args.port}/"
        print("The page:", url)
        if not args.no_browser:
            webbrowser.open(url)
        equal = show.go()
        if args.save and not show.error:
            for (name, _), sim in zip(METHODS, show.sims):
                print("saved:", save_log(sim, (ROOT / "build" if args.program else ROOT / "results") / f"board-live-{name}.csv.gz"))
        print("ALL EQUAL" if equal else "NOT EQUAL")
        time.sleep(3)                                # the page asks once more for the result
        if not args.no_browser:
            input("Press Enter to close. ")
    raise SystemExit(0 if equal else 1)


if __name__ == "__main__":
    main()
