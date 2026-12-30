<!--
LECTURER GUIDELINES: FIRMWARE (assignment brief, To Do 11; lecture 02a, slides 20, 21)
(Hidden on GitHub, visible when editing.)

Assignment To Do 11: "Implement the allocation method on an ESP microcontroller,
which should connect to your (PC) simulator via BLE or WiFi: the PC (simulator)
sends a source-destination request to the ESP."

Document here: board and toolchain, how to build and flash, the transport (BLE
or WiFi) and the message protocol (link to docs/06-design.md), how to run the
simulator in hardware-in-the-loop mode, and the sources / licenses of reused code.

Docs as code (lecture 02a, slide 21): a change to behaviour updates the doc in
the same commit.
-->

# Firmware (ESP32): allocation method + BLE/WiFi link

The ESP32 runs the same four allocation methods as the PC simulator (`nearest_car`, `eta`, `best_insertion` and the official method `weighted`, [docs/07-allocation-method.md](../docs/07-allocation-method.md)). The PC sends every request with the state of every car, and the board answers with the elevator ID. The order of the stops inside the car stays on the PC ([docs/06-design.md](../docs/06-design.md), SDD §2.9, EDD-Firmware).

## Decisions (S11)

| Topic | Choice | Why |
|-------|--------|-----|
| Code on the board | C++ port of `route.py`, `allocation.py` and `weighted.py` (Arduino framework) | ADR-5 needs 64-bit floats; default MicroPython has 32-bit floats. The port keeps Python's order of operations and is checked against the PC on every decision |
| Transport | WiFi TCP; the board opens its own access point | No campus network and no committed passwords; plain socket on the PC (standard library); lower round trip than BLE and no MTU splitting |
| Board | Waveshare ESP32-S3-Zero (ESP32-S3FH4R2, 4 MB flash, 2 MB PSRAM, native USB) | The team's board |

BLE is not built: a run file with `"transport": "ble"` is refused.

## Files

| Path | Content |
|------|---------|
| `lib/alloc/alloc_core.*` | Route model and the four methods, ported from `app/elevator_sim/route.py`, `allocation.py` and `weighted.py`. Plain C++17, no Arduino code |
| `lib/alloc/json_reader.*` | Small JSON reader over the line buffer; numbers through `strtod` (correct rounding, so a double arrives bit for bit) |
| `lib/alloc/service.*` | `AllocationService::handleLine`: hello / alloc → ready / result / error |
| `src/main.cpp` | Board: WiFi access point, TCP server, 4,096-byte line buffer, serial log |
| `include/secrets.example.h` | WiFi name, password, port, access point or station mode. Copy to `secrets.h` (git-ignored) to change them |
| `host/host_service.cpp` | The same core as a PC program (stdin / stdout), for the parity check without a board |
| `platformio.ini` | Build settings for the ESP32-S3-Zero |

Limits (static memory, no heap): 8 cars, 64 served floors per car, 128 stops per car, IDs up to 15 characters. A message over a limit is answered `error` `out_of_memory`. About 26 KB of static memory in all, sized for these limits (line buffer 4 KB, parsed message 10 KB, building parameters with their time tables 6 KB, route scratch 6 KB), on a board with about 300 KB of RAM (NFR-04).

`weighted` scores every pair of positions in every car, and the ESP32 computes 64-bit floats in software. To stay inside the 10 ms budget, travel times and door times come from small tables made at `hello`, and routes that begin with the same stops share the sums of that beginning. The order of the additions is the same as in Python, so the scores are equal bit for bit.

## Build and flash

1. Install [PlatformIO](https://platformio.org/) (VS Code extension "PlatformIO IDE", or `pip install platformio`).
2. Connect the board by USB-C. If it is not detected, hold BOOT while plugging it in.
3. From `firmware/`:

```bash
pio run -t upload          # build and flash
pio device monitor         # serial log, 115200 baud
```

The log shows `access point elevator-esp32, address 192.168.4.1:3333`.

The first build downloads the ESP32 toolchain (about 2.5 GB on disk). The firmware uses 55% of the program partition and 22% of the RAM (PlatformIO report, S25).

### Station mode: the board joins an existing network

Use it when the PC must keep its internet connection. The network must be 2.4 GHz with WPA2 (the ESP32-S3 has no 5 GHz radio); the PC may be on the 5 GHz band of the same router.

1. Copy `include/secrets.example.h` to `include/secrets.h` and set `LINK_WIFI_STATION` to 1, the network name and the password. The name must match exactly, spaces included.
2. Build and flash. The log shows `connected, address <ip>:3333`; the line is printed once, at boot.
3. Copy `config/run-hil.json` to `config/local/run-hil.json` and set `esp32.address` to that address. `secrets.h` and `config/local/` are git-ignored.

## Hardware-in-the-loop run

1. Connect the PC to the WiFi network `elevator-esp32` (password in `include/secrets.example.h`). While connected, the PC has no internet unless it has a second network adapter.
2. From the repository root:

```bash
python -m app.elevator_sim config/run-hil.json                 # one HIL run → results/run-hil.*
python -m app.elevator_sim.parity config/run-hil.json          # TC-040: PC-only vs HIL, CSVs compared
python -m app.elevator_sim.parity config/run.json --scenarios --transport wifi --seeds 1-2 \
       --out results/evaluation/esp32-parity-board.md          # every decision of the evaluation scenarios
```

The last command needs a run file with a `generator` section, so it starts from `config/run.json`; that file has no `address`, so it uses the access point address. In station mode, run both checks from copies in `config/local/` with the board's address.

`config/run-hil.json` sets `esp32.enabled`, the transport, `address`, `timeout_ms` and `max_retries` (format: [docs/08-data-formats.md](../docs/08-data-formats.md)). The simulation clock does not advance while the PC waits for the board, so the output is the same as the PC-only run. The serial log prints the free heap and the slowest decision since the last `hello` every 100 allocations (TC-045). The method and its settings come from the run file; `config/run-hil.json` uses `weighted`.

## Check the port on the PC (no board)

Build the core with any C++17 compiler, from `firmware/`:

```bash
g++ -std=c++17 -O2 -ffp-contract=off -o host/build/host_service.exe host/host_service.cpp lib/alloc/*.cpp
# or, without an installed compiler: pip install ziglang, then
python -m ziglang c++ -std=c++17 -O2 -ffp-contract=off -o host/build/host_service.exe host/host_service.cpp lib/alloc/*.cpp
```

Then, from the repository root:

```bash
python -m app.elevator_sim.parity config/run.json --scenarios --transport process
python -m app.elevator_sim.parity config/run.json --scenarios --transport process \
       --methods weighted --preset smooth_ride --seeds 1-2     # other settings of weighted
```

Result (S25, seeds 1..10, 4 profiles × 2 loads, all four methods): 291,608 decisions, 0 different from the PC, and 43,116 more with the other presets of `weighted`, 0 different ([results/evaluation/esp32-parity-host.md](../results/evaluation/esp32-parity-host.md)). The tests in `tests/integration/test_link.py` use this program when it is built.

## Protocol

UTF-8 JSON, one object per line, at most 4,096 bytes: `hello` → `ready`, `alloc` → `result`, otherwise `error`. The protocol version is 3: `hello` also carries the settings of `weighted`. Fields and an example are in [docs/06-design.md](../docs/06-design.md) ("PC ↔ ESP32 message protocol").

## Reused code and licenses

No third-party source code is copied into this folder. Build tools and libraries used: PlatformIO (Apache 2.0), the Arduino core for ESP32 `arduino-esp32` (LGPL 2.1) on ESP-IDF (Apache 2.0), newlib C library (BSD-style). The optional PC build can use Zig (`ziglang` on PyPI, MIT).
