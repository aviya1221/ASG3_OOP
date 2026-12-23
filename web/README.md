# Browser simulator

A street of buildings in 3D, with elevators that run the project's allocation method live in the browser. It needs no installation and no PC application: the page is static files, and the simulation is a JavaScript copy of the Python engine that gives the same results.

The live control panel (sliders, presets, compare mode) is not built yet.

## Run it locally

From the repository root, with Python 3.13:

```bash
python -m http.server 8000 --bind 127.0.0.1 --directory web
```

Then open <http://localhost:8000>. A web server is needed because browsers do not load JavaScript modules from a file opened with a double click. The page needs a browser with WebGL 2; it loads nothing from the internet.

## What you see

- Every building has transparent floors, and every elevator has its own colour. The doors open and close at the simulated times.
- A waiting passenger stands on the floor of the call, in the colour of the elevator that was chosen. Riders stand inside the car.
- The card at the top left counts the passengers who wait, ride or have arrived, for the street or for the chosen building.
- The light follows the time of day, which runs 60 times faster than the elevators. The slider at the bottom right sets it. It changes only the light, not the traffic.
- The vehicles on the road and the houses behind the street are decoration.

| Action | Mouse | Touch | Keyboard |
|--------|-------|-------|----------|
| Turn the camera | Drag | One finger | |
| Zoom | Wheel | Two fingers | |
| Move the camera sideways | Right-button drag | Two fingers | |
| Go to a building | Click it, or its button | Tap it, or its button | Tab to its button, then Enter |
| Back to the whole street | "Whole street" button | "Whole street" button | Esc |

## Address options

Without options the page shows four different buildings. Options go after the address, for example `http://localhost:8000/?buildings=2&floors=30&hour=20`.

| Option | Meaning | Range | Default |
|--------|---------|-------|---------|
| `buildings` | Number of buildings | 1 to 6 | 4 |
| `floors` | Floors of every building | 5 to 60 | differs per building |
| `cars` | Elevators of every building | 1 to 8 | differs per building |
| `rate` | Calls per minute in every building | 0 to 60 | differs per building |
| `speed` | Simulated seconds per real second | 0.25 to 32 | 4 |
| `hour` | Time of day at the start | 0 to 24 | 8 |

Every building uses the official method, `weighted` with the Balanced preset, and the elevator parameters of [config/simulation.json](../config/simulation.json).

## Code structure

| Path | Content |
|------|---------|
| `index.html`, `style.css`, `main.js` | The page: frame loop, status card, address options |
| `engine/` | The simulation engine, without any drawing |
| `sim/world.js` | One engine and one traffic source per building; turns real time into simulated time |
| `sim/meter.js` | Frame rate measurement |
| `scene/layout.js` | Sizes, places, colours and daylight as plain numbers |
| `scene/city.js` | Camera, click to focus, the row of buildings |
| `scene/tower.js` | One building: floors, cars, doors, people |
| `scene/street.js` | Sky, sun, road, trees, lamps, far houses |
| `scene/instances.js` | Helpers for drawing many equal parts in one call (`InstancedMesh`) |
| `vendor/three/` | three.js, unchanged |
| `test/` | Tests of the engine and of the parts that need no browser |

The design is in [docs/06-design.md](../docs/06-design.md), components 2.10 and 2.11.

## Tests

With Node.js 22 or newer, from the repository root:

```bash
node --test "web/test/*.test.js"
```

The drawing itself is checked by hand in a browser (TC-056 in [docs/09-STP-STD.md](../docs/09-STP-STD.md)).

## Frame rate

Target: at least 30 frames per second with 4 buildings of 20 floors and 4 elevators. Measured on 2026-12-23 over 8 seconds per row, 10 calls per minute per building unless noted, at 1920 × 1080 in Chrome 158 (headless) on a laptop with Intel UHD integrated graphics:

| Scene | Frames per second | Slowest frame | Page's own work per frame |
|-------|---:|---:|---:|
| 4 buildings × 20 floors × 4 cars, day | 60.0 | 19.9 ms | 2.7 ms |
| Same, night | 60.0 | 20.3 ms | 3.2 ms |
| Same, night, camera on one building | 60.0 | 20.9 ms | 3.3 ms |
| 6 buildings × 60 floors × 8 cars, night, 20 calls per minute | 60.0 | 18.3 ms | 3.6 ms |

60 is the most the browser draws on this screen. The first 3 seconds, when the page loads, are not counted. A real phone has not been measured. To read the current rate in the browser console: `elevatorCity.meter.report()`.

## License of three.js

The 3D drawing uses [three.js](https://threejs.org) 0.188.0, copyright three.js authors, under the MIT License. The files `three.module.js`, `three.core.js` and `OrbitControls.js` in `vendor/three/` are unchanged copies from the npm package `three`; the license text is in [vendor/three/LICENSE](vendor/three/LICENSE).
