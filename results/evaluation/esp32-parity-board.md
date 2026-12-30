# ESP32 parity over the evaluation scenarios

Run file `config/local/run-hil-scenarios.json` (local copy of `config/run.json` with the link enabled and the board's address), transport `WifiTransport`, firmware 0.2.0; profiles up_peak, mixed, down_peak, inter_floor; loads 10, 20 calls/min; seeds 1..2.
At every request the PC method and the link answer the same state; the PC answer drives the run, so every later state is the PC's (NFR-03, ADR-5).
Settings of `weighted`: floor 0.5, cabin 0.5, detours allowed, load price 0.25. The other presets were compared only with the C++ core on the PC ([esp32-parity-host.md](esp32-parity-host.md)).

Setup (S25, 2026-12-30): Waveshare ESP32-S3-Zero in station mode (2.4 GHz), PC on the 5 GHz band of the same home WiFi router, so every message crosses the router.

| Method | Decisions | Different answers | Round trip median (ms) | Max (ms) | Slowest decision on the board (ms) | Time (s) |
|--------|----------:|------------------:|----------------------:|---------:|---------:|---------:|
| `nearest_car` | 14520 | 0 | 13.22 | 126.17 | 1.76 | 214 |
| `eta` | 14437 | 0 | 14.18 | 61.91 | 2.64 | 237 |
| `best_insertion` | 14372 | 0 | 14.19 | 64.26 | 2.90 | 235 |
| `weighted` | 14372 | 0 | 13.96 | 64.35 | 5.31 | 264 |

Link: 0 timeouts, 0 resends, 0 rejected.
Result: PASS.

The slowest decision (parse, allocate, build the reply) comes from the last serial log line of each method; the log has one line per 100 allocations.
