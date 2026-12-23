# Browser simulator

A street of buildings in 3D, with elevators that run the project's allocation method live in the browser. It needs no installation and no PC application: the page is static files, and the simulation is a JavaScript copy of the Python engine that gives the same results.

Everything can be changed while it runs: the city, the traffic and how the elevators choose. The page is in English and Hebrew.

**Open it: <https://aviya1221.github.io/ASG3_OOP/>**

## Run it locally

From the repository root, with Python 3.13:

```bash
python -m http.server 8000 --bind 127.0.0.1 --directory web
```

Then open <http://localhost:8000>. A web server is needed because browsers do not load JavaScript modules from a file opened with a double click. The page needs a browser with WebGL 2; it loads nothing from the internet.

## What you see

- Every building has transparent floors, and every elevator has its own colour. The doors open and close at the simulated times.
- A waiting passenger stands on the floor of the call, in the colour of the elevator that was chosen. Riders stand inside the car.
- The status card counts the passengers who wait, ride or have arrived, and shows the average time, for the street or for the chosen building. "All waiting times" opens the full table; the − button folds the card to one line, and + brings it back.
- The light follows the time of day, which runs 60 times faster than the elevators. It changes the traffic only when the traffic is set to "Full day".
- The vehicles on the road and the houses behind the street are decoration.

| Action | Mouse | Touch | Keyboard |
|--------|-------|-------|----------|
| Turn the camera | Drag | One finger | |
| Zoom | Wheel | Two fingers | |
| Move the camera sideways | Right-button drag | Two fingers | |
| Go to a building | Click it, or its button | Tap it, or its button | Tab to its button, then Enter |
| Back to the whole street | "Whole street" button | "Whole street" button | Esc |

## User guide

The settings panel is at the side; on a phone the "Settings" button opens it over the lower half. The controls change **the building you are looking at**, or every building when you look at the whole street. The small text next to each title says which. "differs" means that the buildings have different values.

### Run

Pause, speed (simulated seconds per real second) and the time of day.

### How the elevator chooses

Every call gets its elevator at once, and that elevator never changes. These settings decide which one it is and in which order it stops. A change holds for the next calls; stops that are already planned stay.

- **A second at the floor / A second in the car**: which kind of waiting is saved first. Only the ratio matters: 0.5 and 0.5 is the same as 1 and 1.
- **🚀 Everyone arrives faster**: on, an elevator may take a small detour with the people inside if that saves time overall. Off, whoever is inside always rides their own way. In our measurements the detours save about 1 % of the total time on average, so not every single passenger gains.

| Preset | At the floor | In the car | Detours | In real life | Measured against Balanced |
|--------|---:|---:|---|---|---|
| Balanced (official) | 0.5 | 0.5 | on | Every second counts the same | Lowest total time on average |
| Clear the lobby | 1 | 0.6 | on | A crowded office lobby in the morning | 15 to 22 % less waiting at the floor, 13 to 22 % longer ride |
| Smooth ride | 0.6 | 1 | off | A hotel or a hospital | 8 to 12 % shorter ride, nobody rides the wrong way, 21 to 28 % more waiting at the floor |
| Classic | 0.5 | 0.5 | off | The elevator you know | About 1 % more total time, nobody rides the wrong way |

The numbers are averages over four kinds of traffic, at 10 and at 20 calls per minute, in a building of 20 floors and 4 elevators ([results/evaluation/weighted.md](../results/evaluation/weighted.md)). Single cases can differ: in quiet morning traffic, Smooth ride had a slightly lower total time than Balanced.

### Traffic

Calls per minute, and the kind of traffic: morning (up from the lobby), noon (both ways), evening (down to the lobby), between floors, or a full day that goes through all of them with the time of day. In a full day the rate you choose is the rate of the rush hours.

**Overload** appears when calls come faster than the elevators can serve them and the queue keeps growing. It takes about 5 simulated minutes to notice. Lower the rate, or add elevators.

### City

1 to 6 buildings, 5 to 60 floors, 1 to 8 elevators. The sliders change every building, or only the one you are looking at. When you look at the whole street, the table "Each building on its own" below them has the floors and elevators of every building, so you can set each one without going to it. New floors or elevators restart only that building.

### Compare

"Compare settings on …" shows two to four copies of one building, A to D, with **the same passengers** in every copy. Choose a letter in the panel and give that copy a preset or your own weights. The street waits and goes on when you come back.

| Figure | Meaning |
|--------|---------|
| Total (W) | All waiting time of all passengers, from the call to the target floor. This is what the project minimizes |
| Average | Total divided by the number of passengers; it is the sum of the next two |
| At the floor / In the car | Average time until the pickup / from the pickup to the target floor |
| Longest | The longest time of one passenger |
| Rode the wrong way | Passengers whose elevator moved away from their floor while they were inside |

The lowest value of a row is green. The figures are real times, never weighted, and people who are still on their way count with their time so far. A change of settings during the run affects only later passengers, so press "Start again" for a clean comparison. One run is one sample: a preset that is better on average can lose for some minutes.

### Link

The address of the page always holds the present settings, and "Copy a link with these settings" copies it. Whoever opens it gets the same city and settings from the start of the run, not the same moment.

## Address options

The panel writes a full address by itself (`b` for each building, `compare` and `c` for the copies). For a short address by hand, use the options below. Without options the page shows four different buildings. Options go after the address, for example `http://localhost:8000/?buildings=2&floors=30&hour=20`.

| Option | Meaning | Range | Default |
|--------|---------|-------|---------|
| `buildings` | Number of buildings | 1 to 6 | 4 |
| `floors` | Floors of every building | 5 to 60 | differs per building |
| `cars` | Elevators of every building | 1 to 8 | differs per building |
| `rate` | Calls per minute in every building | 0 to 60 | differs per building |
| `speed` | Simulated seconds per real second | 0.25 to 32 | 4 |
| `hour` | Time of day at the start | 0 to 24 | 8 |
| `lang` | Language of the page | `en`, `he` | language of the browser |

At the start every building uses the official method, `weighted` with the Balanced preset, and the elevator parameters of [config/simulation.json](../config/simulation.json).

## Code structure

| Path | Content |
|------|---------|
| `index.html`, `style.css`, `main.js` | The page and its frame loop |
| `ui/panel.js` | Control panel and status card |
| `ui/texts.js` | Every text, in English and Hebrew |
| `engine/` | The simulation engine, without any drawing |
| `sim/city.js` | Applies the choices of the panel to the running buildings; compare mode |
| `sim/settings.js` | Limits, full-day traffic, and the link that keeps the settings |
| `sim/metrics.js` | Live waiting times and the overload sign |
| `sim/world.js` | One engine per building, own or shared traffic; turns real time into simulated time |
| `sim/meter.js` | Frame rate measurement |
| `scene/layout.js` | Sizes, places, colours and daylight as plain numbers |
| `scene/city.js` | Camera, click to focus, the row of buildings |
| `scene/tower.js` | One building: floors, cars, doors, people |
| `scene/street.js` | Sky, sun, road, trees, lamps, far houses |
| `scene/instances.js` | Helpers for drawing many equal parts in one call (`InstancedMesh`) |
| `vendor/three/` | three.js, unchanged |
| `test/` | Tests of the engine and of the parts that need no browser |

The design is in [docs/06-design.md](../docs/06-design.md), components 2.10 and 2.11.

## Publishing

A push to `main` that changes `web/` starts [.github/workflows/pages.yml](../.github/workflows/pages.yml). It runs the tests below and, only if they pass, publishes this folder without `test/` on GitHub Pages. The repository setting Settings → Pages → Source must be "GitHub Actions". A visitor may need to reload the page once to get a new version.

## Tests

With Node.js 22 or newer, from the repository root:

```bash
node --test "web/test/*.test.js"
```

The drawing itself is checked by hand in a browser (TC-056 and TC-059 in [docs/09-STP-STD.md](../docs/09-STP-STD.md)).

## Frame rate

Target: at least 30 frames per second with 4 buildings of 20 floors and 4 elevators. Measured on 2026-12-23 over 8 seconds per row, 10 calls per minute per building unless noted, at 1920 × 1080 in Chrome 158 (headless) on a laptop with Intel UHD integrated graphics:

| Scene | Frames per second | Slowest frame | Page's own work per frame |
|-------|---:|---:|---:|
| 4 buildings × 20 floors × 4 cars, day | 60.0 | 19.9 ms | 2.7 ms |
| Same, night | 60.0 | 20.3 ms | 3.2 ms |
| Same, night, camera on one building | 60.0 | 20.9 ms | 3.3 ms |
| 6 buildings × 60 floors × 8 cars, night, 20 calls per minute | 60.0 | 18.3 ms | 3.6 ms |

Compare mode, measured in the same way with the control panel open (S23):

| Scene | Frames per second | Slowest frame | Page's own work per frame |
|-------|---:|---:|---:|
| 4 copies × 20 floors × 4 cars, 20 calls per minute, speed 16 | 60.0 | 17.1 ms | 2.3 ms |
| 4 copies × 60 floors × 8 cars, 60 calls per minute, speed 4 | 60.0 | 19.2 ms | 4.4 ms |

60 is the most the browser draws on this screen. The first 3 seconds, when the page loads, are not counted. The page works on a phone, but the frame rate there has not been measured. To read the current rate in the browser console: `elevatorCity.meter.report()`.

## License of three.js

The 3D drawing uses [three.js](https://threejs.org) 0.188.0, copyright three.js authors, under the MIT License. The files `three.module.js`, `three.core.js` and `OrbitControls.js` in `vendor/three/` are unchanged copies from the npm package `three`; the license text is in [vendor/three/LICENSE](vendor/three/LICENSE).
