"""3D view of a run (EDD-GUI, doc 06 §2.8 3D View).

`View3D` is an EventListener. It draws the building (one slab per floor), every
car at its position with its doors, and every waiting passenger at the source
floor in the colour of the allocated car. Drawing uses tkinter (Python standard
library) with a small perspective projection of its own: the view needs only
boxes, colours and a camera.

The view never changes the simulation. It paces the run to wall-clock time
(`speed` simulated seconds per real second), redraws at most `FPS` times per
second, and turns `is_open()` false when the window is closed; the engine then
stops and the Run Controller still writes the output.

Keys: Space pause, + / - speed, arrows or mouse drag rotate, wheel zoom, Esc close.
"""
from __future__ import annotations

import math
import time
import tkinter as tk

from .config import Building
from .engine import Event, Phase

FPS = 30                       # redraw cap; NFR-07 asks for at least 20
PALETTE = ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#D55E00", "#56B4E9", "#8C564B", "#7F7F7F"]

# world units: x across the shafts, y up, z toward the back (camera in front, at -z)
FLOOR_H = 3.0
SLAB_T = 0.15
CAR_W, CAR_H, CAR_D = 2.0, 2.4, 1.8
SHAFT_GAP = 0.9
LANDING = 2.6                  # depth of the landing in front of the shafts


def _shade(colour: str, factor: float) -> str:
    r, g, b = (int(colour[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(c * factor))) for c in (r, g, b))


class View3D:
    def __init__(self, building: Building, method: str = "", speed: float = 10.0,
                 width: int | None = None, height: int | None = None):
        self.building = building
        self.method = method
        self.speed = speed
        self.ids = [e.id for e in building.elevators]
        self.colour = {eid: PALETTE[i % len(PALETTE)] for i, eid in enumerate(self.ids)}
        pitch = CAR_W + SHAFT_GAP
        self.shaft_x = {eid: (i - (len(self.ids) - 1) / 2.0) * pitch for i, eid in enumerate(self.ids)}
        self.half_w = len(self.ids) * pitch / 2.0 + 0.4
        self.height = (building.max_floor - building.min_floor + 1) * FLOOR_H

        self.state = None                                 # latest BuildingState
        self.waiting: dict[str, tuple[int, str]] = {}     # request_id -> (src, elevator_id)
        self.drawn_positions: dict[str, float] = {}       # car position (floors) last drawn
        self.frames = 0
        self._first_frame = self._last_frame = None
        self._recent: list[float] = []
        self._cars = {}
        self._dt = 0.1
        self._paused = False
        self._finished = ""
        self._anchor = None                               # (wall time, sim time)

        self.yaw, self.pitch, self.zoom = math.radians(-28), math.radians(18), 1.0
        self._drag = None
        try:                                              # sharp drawing on scaled Windows screens
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError, ImportError):
            pass
        self.root = tk.Tk()
        height = height or int(self.root.winfo_screenheight() * 0.82)
        width = width or int(min(self.root.winfo_screenwidth() * 0.8, height * 1.25))
        self.root.title(f"Elevator simulation: {building.name}")
        self.canvas = tk.Canvas(self.root, width=width, height=height, bg="#f7f8fa", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.bind("<Escape>", lambda e: self.close())
        self.root.bind("<space>", lambda e: self._toggle_pause())
        for key, factor in (("<plus>", 2.0), ("<equal>", 2.0), ("<KP_Add>", 2.0),
                            ("<minus>", 0.5), ("<KP_Subtract>", 0.5)):
            self.root.bind(key, lambda e, f=factor: self._set_speed(self.speed * f))
        for key, dyaw, dpitch in (("<Left>", -5, 0), ("<Right>", 5, 0), ("<Up>", 0, 5), ("<Down>", 0, -5)):
            self.root.bind(key, lambda e, a=dyaw, b=dpitch: self._rotate(math.radians(a), math.radians(b)))
        self.canvas.bind("<ButtonPress-1>", lambda e: setattr(self, "_drag", (e.x, e.y)))
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<MouseWheel>", lambda e: self._set_zoom(self.zoom * (1.1 if e.delta > 0 else 1 / 1.1)))
        self.canvas.bind("<Button-4>", lambda e: self._set_zoom(self.zoom * 1.1))
        self.canvas.bind("<Button-5>", lambda e: self._set_zoom(self.zoom / 1.1))
        self._open = True
        self.root.update()

    # --- EventListener -----------------------------------------------------------
    def attach(self, engine) -> None:
        """Register on the engine. The door state is read from the engine's cars:
        BuildingState holds only what the allocator's `alloc` message carries."""
        self._cars = {c.spec.id: c for c in engine.cars}
        self._dt = engine.config.dt_s
        engine.add_listener(self)

    def on_event(self, event: Event) -> None:
        r = event.request
        if event.kind == "ASSIGN":
            if r.retry_of:
                self.waiting.pop(r.retry_of, None)
            self.waiting[r.request_id] = (r.src, event.elevator_id)
        elif event.kind == "PICKUP":
            self.waiting.pop(r.request_id, None)

    def on_step(self, state) -> None:
        self.state = state
        if not self._open:
            return
        sim_t = state.time_s + self._dt
        if self._anchor is None:
            self._anchor = (time.perf_counter(), sim_t)
        while self._open:
            now = time.perf_counter()
            if self._last_frame is None or now - self._last_frame >= 1.0 / FPS:
                self._render()
                self.root.update()
                continue
            if self._paused:
                self.root.update()
                time.sleep(0.01)
                self._anchor = (time.perf_counter(), sim_t)
                continue
            wall0, sim0 = self._anchor
            target = wall0 + (sim_t - sim0) / self.speed
            if now >= target:
                if now - target > 0.25:                  # cannot keep up: do not catch up in a burst
                    self._anchor = (now, sim_t)
                return
            time.sleep(max(0.0, min(target - now, self._last_frame + 1.0 / FPS - now)))

    def is_open(self) -> bool:
        return self._open

    def close(self) -> None:
        if self._open:
            self._open = False
            self.root.destroy()

    def finish(self, message: str) -> None:
        """The run is over and the output written: keep the last picture until closed."""
        if not self._open:
            return
        self._finished = message
        self._render()
        self.root.mainloop()

    def average_fps(self) -> float:
        if self.frames < 2 or self._last_frame == self._first_frame:
            return 0.0
        return (self.frames - 1) / (self._last_frame - self._first_frame)

    # --- controls ------------------------------------------------------------------
    def _toggle_pause(self) -> None:
        self._paused = not self._paused
        self._redraw_if_idle()

    def _set_speed(self, speed: float) -> None:
        self.speed = max(0.25, min(256.0, speed))
        if self._anchor is not None and self.state is not None:
            self._anchor = (time.perf_counter(), self.state.time_s + self._dt)
        self._redraw_if_idle()

    def _rotate(self, dyaw: float, dpitch: float) -> None:
        self.yaw = max(-1.4, min(1.4, self.yaw + dyaw))
        self.pitch = max(-0.2, min(1.2, self.pitch + dpitch))
        self._redraw_if_idle()

    def _set_zoom(self, zoom: float) -> None:
        self.zoom = max(0.3, min(6.0, zoom))
        self._redraw_if_idle()

    def _on_drag(self, e) -> None:
        if self._drag:
            self._rotate((e.x - self._drag[0]) * 0.008, (e.y - self._drag[1]) * 0.008)
        self._drag = (e.x, e.y)

    def _redraw_if_idle(self) -> None:
        if self._open and (self._paused or self._finished):
            self._render()

    # --- drawing -------------------------------------------------------------------
    def _setup_camera(self) -> None:
        self._w = max(self.canvas.winfo_width(), 100)
        self._h = max(self.canvas.winfo_height(), 100)
        span = max(self.height, 2 * self.half_w)
        self._dist = 2.5 * span
        fit = min(self._h * self._dist / (self.height * 1.15), self._w * self._dist / (4.0 * self.half_w))
        self._focal = fit * self.zoom
        self._centre = (0.0, self.height / 2.0, 0.0)
        self._cy, self._sy = math.cos(self.yaw), math.sin(self.yaw)
        self._cp, self._sp = math.cos(self.pitch), math.sin(self.pitch)

    def _cam(self, p):
        """World point -> camera space (camera at the origin, looking along +z)."""
        x, y, z = p[0] - self._centre[0], p[1] - self._centre[1], p[2] - self._centre[2]
        x, z = x * self._cy - z * self._sy, x * self._sy + z * self._cy
        y, z = y * self._cp + z * self._sp, -y * self._sp + z * self._cp
        return x, y, z + self._dist

    def _screen(self, c):
        f = self._focal / max(c[2], 0.1)
        return self._w / 2.0 + c[0] * f, self._h / 2.0 - c[1] * f

    def _floor_y(self, floor: float) -> float:
        return (floor - self.building.min_floor) * FLOOR_H

    def _box_faces(self, x0, x1, y0, y1, z0, z1):
        """Visible faces of a box: list of (name, camera points, depth)."""
        v = [self._cam(p) for p in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                                    (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))]
        faces = {"front": (0, 1, 2, 3), "back": (5, 4, 7, 6), "left": (4, 0, 3, 7),
                 "right": (1, 5, 6, 2), "top": (3, 2, 6, 7), "bottom": (4, 5, 1, 0)}
        centre = [sum(p[k] for p in v) / 8.0 for k in range(3)]
        out = []
        for name, idx in faces.items():
            pts = [v[i] for i in idx]
            fc = [sum(p[k] for p in pts) / 4.0 for k in range(3)]
            outward = [fc[k] - centre[k] for k in range(3)]
            if sum(outward[k] * fc[k] for k in range(3)) < 0:    # outward normal faces the camera
                out.append((name, pts, fc[2]))
        return out

    def _poly(self, cam_pts, **kw) -> None:
        flat = []
        for c in cam_pts:
            flat.extend(self._screen(c))
        self.canvas.create_polygon(flat, **kw)

    def _render(self) -> None:
        if not self._open:
            return
        now = time.perf_counter()
        self.frames += 1
        if self._first_frame is None:
            self._first_frame = now
        self._last_frame = now
        self._recent = [t for t in self._recent if now - t < 1.0] + [now]

        cv = self.canvas
        cv.delete("all")
        self._setup_camera()
        b = self.building
        zb, zf = CAR_D / 2.0 + 0.3, -CAR_D / 2.0 - LANDING

        # floor slabs, back to front; drawn first, so cars and passengers stay visible
        slabs = []
        for floor in b.floors:
            y = self._floor_y(floor)
            slabs += [(d, f, pts) for f, pts, d in self._box_faces(-self.half_w, self.half_w, y - SLAB_T, y,
                                                                   zf, zb) if f in ("top", "front", "left", "right")]
        for depth, face, pts in sorted(slabs, key=lambda s: -s[0]):
            fill = {"top": "#e4e8ee", "front": "#c9d0d9"}.get(face, "#d5dbe3")
            self._poly(pts, fill=fill, outline="#a7b1bd")
        for floor in b.floors:
            x, y = self._screen(self._cam((-self.half_w - 0.4, self._floor_y(floor) + 0.3, zf)))
            cv.create_text(x, y, text=str(floor), anchor="e", fill="#4a5563", font=("Segoe UI", 9))

        # shafts: back corner lines, car IDs on top
        top = self._floor_y(b.max_floor) + FLOOR_H
        for eid in self.ids:
            x = self.shaft_x[eid]
            for dx in (-CAR_W / 2.0 - 0.05, CAR_W / 2.0 + 0.05):
                p0 = self._screen(self._cam((x + dx, 0.0, CAR_D / 2.0)))
                p1 = self._screen(self._cam((x + dx, top, CAR_D / 2.0)))
                cv.create_line(*p0, *p1, fill="#b8c1cc")
            sx, sy = self._screen(self._cam((x, top + 0.6, 0.0)))
            cv.create_text(sx, sy, text=eid, fill=self.colour[eid], font=("Segoe UI", 11, "bold"))

        # cars, back to front
        cars = []
        positions = {}
        if self.state is not None:
            for s in self.state.cars:
                positions[s.elevator_id] = (s.position, s.load)
        else:
            for e in b.elevators:
                positions[e.id] = (float(e.initial_floor), 0)
        self.drawn_positions = {eid: p[0] for eid, p in positions.items()}
        for eid, (pos, load) in positions.items():
            x, y = self.shaft_x[eid], self._floor_y(pos)
            faces = self._box_faces(x - CAR_W / 2, x + CAR_W / 2, y, y + CAR_H, -CAR_D / 2, CAR_D / 2)
            depth = sum(f[2] for f in faces) / max(len(faces), 1)
            cars.append((depth, eid, x, y, load, faces))
        for depth, eid, x, y, load, faces in sorted(cars, key=lambda c: -c[0]):
            base = self.colour[eid]
            for face, pts, _ in faces:
                factor = {"front": 1.0, "top": 1.25, "bottom": 0.6}.get(face, 0.75)
                self._poly(pts, fill=_shade(base, factor), outline=_shade(base, 0.55))
                if face == "front":
                    self._draw_doors(eid, x, y, base)
            lx, ly = self._screen(self._cam((x + CAR_W / 2 + 0.15, y + CAR_H / 2, -CAR_D / 2)))
            cv.create_text(lx, ly, text=str(load), anchor="w", fill="#1f2933", font=("Segoe UI", 9, "bold"))

        # waiting passengers on the landing, in the colour of their car
        groups: dict[tuple[int, str], int] = {}
        dots = []
        for src, eid in self.waiting.values():
            k = groups.get((src, eid), 0)
            groups[(src, eid)] = k + 1
            x = self.shaft_x[eid] - CAR_W / 2 + 0.3 + (k % 5) * 0.35
            z = -CAR_D / 2 - 0.5 - (k // 5) * 0.45
            c = self._cam((x, self._floor_y(src) + 0.35, z))
            dots.append((c[2], c, eid))
        for _, c, eid in sorted(dots, key=lambda d: -d[0]):
            sx, sy = self._screen(c)
            r = max(3.0, 0.24 * self._focal / max(c[2], 0.1))
            cv.create_oval(sx - r, sy - r, sx + r, sy + r, fill=self.colour[eid], outline="#1f2933")

        self._draw_hud()

    def _load(self, eid: str) -> int:
        if self.state is None:
            return 0
        return self.state.car(eid).load

    def _draw_doors(self, eid: str, x: float, y: float, base: str) -> None:
        car = self._cars.get(eid)
        opening = 0.0
        if car is not None and self.state is not None:
            t = self.state.time_s + self._dt
            if car.phase == Phase.OPEN:
                opening = 1.0
            elif car.phase == Phase.OPENING:
                opening = 1.0 - (car.phase_end - t) / max(car.spec.door_open_s, 1e-9)
            elif car.phase == Phase.CLOSING:
                opening = (car.phase_end - t) / max(car.spec.door_close_s, 1e-9)
        opening = max(0.0, min(1.0, opening))
        z = -CAR_D / 2 - 0.01
        w = CAR_W * 0.8
        dx0, dx1, y0, y1 = x - w / 2, x + w / 2, y + 0.1, y + CAR_H - 0.25
        self._poly([self._cam(p) for p in ((dx0, y0, z), (dx1, y0, z), (dx1, y1, z), (dx0, y1, z))],
                   fill="#fff1bf", outline=_shade(base, 0.5))
        panel = (w / 2) * (1.0 - opening)
        door = _shade(base, 0.8)
        if panel > 0.01:
            for a, bb in ((dx0, dx0 + panel), (dx1 - panel, dx1)):
                self._poly([self._cam(p) for p in ((a, y0, z), (bb, y0, z), (bb, y1, z), (a, y1, z))],
                           fill=door, outline=_shade(base, 0.5))

    def _draw_hud(self) -> None:
        cv = self.canvas
        t = self.state.time_s + self._dt if self.state is not None else 0.0
        fps = len(self._recent)
        status = self._finished or ("paused" if self._paused else f"x{self.speed:g}")
        lines = [f"{self.building.name}   method: {self.method}",
                 f"t = {int(t // 60):02d}:{t % 60:05.2f}   {status}   {fps} fps",
                 f"waiting: {len(self.waiting)}"]
        hud = cv.create_text(14, 12, text="\n".join(lines), anchor="nw", fill="#1f2933", font=("Segoe UI", 11))
        y = cv.bbox(hud)[3] + 8
        for eid in self.ids:
            label = cv.create_text(36, y, text=f"{eid}  load {self._load(eid)}", anchor="nw",
                                   fill="#1f2933", font=("Segoe UI", 10))
            y0, y1 = cv.bbox(label)[1], cv.bbox(label)[3]
            cv.create_rectangle(14, y0 + 2, 28, y1 - 2, fill=self.colour[eid], outline="#1f2933")
            y = y1 + 4
        cv.create_text(14, self._h - 10, anchor="sw", fill="#6b7785", font=("Segoe UI", 9),
                       text="Space pause   + / - speed   drag or arrows rotate   wheel zoom   Esc close "
                            "(the output is written either way)")
