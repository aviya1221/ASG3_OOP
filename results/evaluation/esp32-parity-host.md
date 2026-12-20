# ESP32 parity over the evaluation scenarios

Run file `config/run.json`, transport `ProcessTransport`, firmware 0.1.0; profiles up_peak, mixed, down_peak, inter_floor; loads 10, 20 calls/min; seeds 1..10.
At every request the PC method and the link answer the same state; the PC answer drives the run, so every later state is the PC's (NFR-03, ADR-5).

| Method | Decisions | Different answers | Round trip median (ms) | Max (ms) | Time (s) |
|--------|----------:|------------------:|----------------------:|---------:|---------:|
| `nearest_car` | 73406 | 0 | 0.15 | 13.95 | 50 |
| `eta` | 72968 | 0 | 0.15 | 34.49 | 52 |
| `best_insertion` | 72617 | 0 | 0.15 | 18.82 | 54 |

Link: 0 timeouts, 0 resends, 0 rejected.
Result: PASS.
