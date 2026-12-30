# ESP32 hardware-in-the-loop run (S11b, S25)

Setup: Waveshare ESP32-S3-Zero. In station mode the board is on the 2.4 GHz band and the PC on the 5 GHz band of the same home WiFi router, so every message crosses the router. In access point mode the PC joins the board's own network.

## TC-040 with `weighted`, the official method (S25, 2026-12-30, firmware 0.2.0)

Run file `config/run-hil.json` (in station mode a local copy with the board's address). The PC keeps the stop order; the board chooses the car.

| | Station mode | The board's own access point |
|---|---:|---:|
| `ASSIGN` rows with the same elevator | 627 / 627 | 627 / 627 |
| Output CSVs byte-identical | yes | yes |
| W, PC and HIL | 22547.47 s | 22547.47 s |
| Round trip, median | 11.95 ms | 11.09 ms |
| Round trip, maximum | 36.72 ms | 21.53 ms |
| Timeouts, resends, rejected replies, reconnects | 0 | 0 |
| HIL wall time | 9.4 s | 8.8 s |
| Slowest decision on the board | 1.89 ms | 1.95 ms |

Result: PASS (TC-040) in both modes. The access point mode was run once.

## TC-040 with `best_insertion` (S11b, 2026-12-21, firmware 0.1.0, station mode)

Output of `python -m app.elevator_sim.parity`, run file `config/run-hil.json` with the board's address:

- PC-only output: `results/run-hil-pc.output.csv`; HIL output: `results/run-hil.output.csv`
- Firmware 0.1.0; HIL wall time 9.5 s
- ASSIGN rows with the same elevator: 627 / 627 (HIL rows: 627)
- Output CSVs byte-identical: yes
- W: PC 23991.82 s, HIL 23991.82 s
- Round trip: median 12.27 ms, max 39.39 ms; timeouts 0, resends 0, rejected 0, reconnects 0
- Result: PASS (TC-040)

A second run with no serial monitor open: PASS, 627 / 627, round trip median 14.28 ms, max 105.86 ms, no resends.

## TC-044: lost link (board reset during the run; S11b, firmware 0.1.0)

Not repeated with firmware 0.2.0, which did not change the connection handling.

The board was restarted over USB (RTS) in the middle of a run, four times. Every time: 2 reply timeouts of 1 s, connection closed by the board, one reconnect, `hello` answered by `ready`, the same request resent.

| Request at the reset | Timeouts | Reconnects | Same elevator as the PC | Output CSVs byte-identical |
|----------------------|---------:|-----------:|------------------------:|----------------------------|
| R191 | 2 | 1 | 627 / 627 | yes |
| R176 | 2 | 1 | 627 / 627 | yes |
| R338 | 2 | 1 | 627 / 627 | yes |
| R241 | 2 | 1 | 627 / 627 | yes |

The parity tool prints `FAIL (TC-040)` for these runs, because TC-040 allows no resend; the resends are the purpose of TC-044.

Board that does not come back (put in download mode during the run): 4 tries for R211, then `link: no valid reply for R211 after 4 tries`; the run stopped, the output up to that moment was written, exit code 1.

Result: PASS (TC-044 on the board). The board was back on the network about 1.5 to 2 s after the reset, against 4 tries of 1 s, so a network that takes longer than about 4 s to rejoin would stop the run.

## TC-045: memory and resets

| Run | Allocations | Free heap, first report | Free heap, last report | Resets | Error replies |
|-----|------------:|------------------------:|-----------------------:|-------:|--------------:|
| Evaluation scenario (TC-040 run) | 627 | 259,996 bytes | 259,996 bytes | 0 | 0 |
| Same boot, then every scenario decision of the three older methods | 43,956 | 259,996 bytes | 259,712 bytes | 0 | 0 |
| S25, `weighted`, access point mode (TC-040 run) | 627 | 249,772 bytes | 249,772 bytes | 0 | 0 |
| S25, `weighted`, station mode (TC-040 run) | 627 | 253,668 bytes | 253,668 bytes | 0 | 0 |
| Same boot, then every decision of [esp32-parity-board.md](esp32-parity-board.md) | 58,328 | 253,668 bytes | 253,372 bytes | 0 | 0 |

Result: PASS (TC-045) on the evaluation scenario. Over the longer runs the free heap was 284 and 296 bytes lower at the end; it stayed almost constant in the second half of each run, so it does not look like a leak. The allocation code itself uses no heap.

Slowest decision on the board (parse, allocate, build the reply): in S11b 1.69 ms in the TC-040 run and 2.95 ms over all 43,956 allocations; in S25 5.31 ms over all scenario decisions of `weighted`, within the 10 ms budget of [06-design.md](../../docs/06-design.md).
