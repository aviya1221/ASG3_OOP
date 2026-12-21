# ESP32 parity over the evaluation scenarios

Run file `config/local/run-hil-scenarios.json` (local copy of `config/run.json` with the link enabled and the board's address), transport `WifiTransport`, firmware 0.1.0; profiles up_peak, mixed, down_peak, inter_floor; loads 10, 20 calls/min; seeds 1..2.
At every request the PC method and the link answer the same state; the PC answer drives the run, so every later state is the PC's (NFR-03, ADR-5).

Setup (S11b, 2026-12-21): Waveshare ESP32-S3-Zero in station mode (2.4 GHz), PC on the 5 GHz band of the same home WiFi router, so every message crosses the router. Not measured with the board's own access point.

| Method | Decisions | Different answers | Round trip median (ms) | Max (ms) | Time (s) |
|--------|----------:|------------------:|----------------------:|---------:|---------:|
| `nearest_car` | 14520 | 0 | 13.97 | 89.45 | 230 |
| `eta` | 14437 | 0 | 15.34 | 44.20 | 255 |
| `best_insertion` | 14372 | 0 | 15.55 | 107.86 | 251 |

Link: 0 timeouts, 0 resends, 0 rejected.
Result: PASS.
