# ESP32 parity over the evaluation scenarios, on the PC

The firmware's C++ core built for the PC (`firmware/host/`), compared with the Python methods. Run file `config/run.json`, transport `ProcessTransport`, firmware 0.2.0 (S25, 2026-12-30); profiles up_peak, mixed, down_peak, inter_floor; loads 10, 20 calls/min.
At every request the PC method and the link answer the same state; the PC answer drives the run, so every later state is the PC's (NFR-03, ADR-5).

| Method | Settings | Seeds | Decisions | Different answers |
|--------|----------|-------|----------:|------------------:|
| `nearest_car` | none | 1..10 | 73406 | 0 |
| `eta` | none | 1..10 | 72968 | 0 |
| `best_insertion` | none | 1..10 | 72617 | 0 |
| `weighted` | Balanced: 0.5 / 0.5, detours allowed (official) | 1..10 | 72617 | 0 |
| `weighted` | Clear the lobby: 1 / 0.6, detours allowed | 1..2 | 14372 | 0 |
| `weighted` | Smooth ride: 0.6 / 1, detours not allowed | 1..2 | 14372 | 0 |
| `weighted` | Classic: 0.5 / 0.5, detours not allowed | 1..2 | 14372 | 0 |

Result: PASS, 334,724 decisions. The runs were done in 16 parts at the same time (one per seed and preset), so reply times are not reported here.

A second check, not stored in the repository, compared the scores and not only the chosen car: 6,272 scores of `weighted` (every car at every request of four 20-minute runs at 20 calls/min, one per preset) are equal bit for bit in C++ and Python.
