# ESP32 hardware-in-the-loop run (S11b)

Setup (S11b, 2026-12-21): Waveshare ESP32-S3-Zero in station mode (2.4 GHz), PC on the 5 GHz band of the same home WiFi router, so every message crosses the router. Not measured with the board's own access point.

## TC-040: same allocations as the PC

Output of `python -m app.elevator_sim.parity`, run file `config/run-hil.json` with the board's address:

- PC-only output: `results/run-hil-pc.output.csv`; HIL output: `results/run-hil.output.csv`
- Firmware 0.1.0; HIL wall time 9.5 s
- ASSIGN rows with the same elevator: 627 / 627 (HIL rows: 627)
- Output CSVs byte-identical: yes
- W: PC 23991.82 s, HIL 23991.82 s
- Round trip: median 12.27 ms, max 39.39 ms; timeouts 0, resends 0, rejected 0, reconnects 0
- Result: PASS (TC-040)

A second run with no serial monitor open: PASS, 627 / 627, round trip median 14.28 ms, max 105.86 ms, no resends.

## TC-044: lost link (board reset during the run)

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
| Same boot, then every decision of [esp32-parity-board.md](esp32-parity-board.md) | 43,956 | 259,996 bytes | 259,712 bytes | 0 | 0 |

Result: PASS (TC-045) on the evaluation scenario. Over the longer run the free heap was 284 bytes lower at the end; it stayed within 32 bytes of the final value for the last 29,500 allocations, so it does not look like a leak. The allocation code itself uses no heap.

Slowest decision on the board (parse, allocate, build the reply): 1.69 ms in the TC-040 run, 2.95 ms over all 43,956 allocations.
