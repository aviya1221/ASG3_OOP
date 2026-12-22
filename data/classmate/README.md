# Classmate run (input for S15 / S16)

These four files come from a classmate's simulator, as they sent them on 2026-12-22. They are kept unchanged:

| File | What |
|---|---|
| `config.json` | their simulation parameters ("Ariel Tower", floors -2 to 20, 2 elevators), class JSON format |
| `requests.csv` | their generated request list, 251 requests |
| `output.csv` | their simulator output (`request_id,time_s,src,dst,elevator_id,event,floor`) |
| `output_stops.csv` | their stop list (`time_s,elevator_id,floor,picked_up,dropped_off`) |

`run-classmate.json` is ours: a run file that feeds their parameters and requests to our simulator.

```bash
.venv/Scripts/python -m app.elevator_sim data/classmate/run-classmate.json
.venv/Scripts/python -m app.elevator_sim.reorder config/run.json --extra data/classmate/run-classmate.json
```

The analysis is in [results/evaluation/classmate-comparison.md](../../results/evaluation/classmate-comparison.md).
