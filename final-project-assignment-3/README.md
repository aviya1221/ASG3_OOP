# Our method against DCS: how to repeat the experiment

Two methods choose the elevator for each passenger: DCS, the method of Vallavaraj (2026), and ours, which adds a price for making a car's route longer. Both run in his simulator, [liftsim](https://github.com/alanvallavaraj/liftsim), with the same passengers.

**The paper:** [The Next Passenger Pays: Pricing Route Time in Elevator Dispatching](paper/paper.pdf) (PDF, 23 pages).

**Where our method comes from:** we first developed it in [assignment 3](https://github.com/aviya1221/ASG3_OOP), where it is called `weighted`. Here we take its central idea, a price for making a car's route longer, and add it to DCS, with a weight of 0.15 instead of 0.25.

## Run it
You need Python 3.13, Git and an internet connection. We tested on Windows 11.

```powershell
git clone https://github.com/aviya1221/final-project-assignment-3.git
cd final-project-assignment-3
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python demo.py
```

| Command | What it repeats | Time on our computer |
|---|---|---|
| `demo.py` | 120 of the 21,600 runs of the check | about 2 minutes |
| `demo.py --full` | both stages of the experiment, 79,200 runs | about 80 minutes |

Both commands compare every repeated run with the saved results, column by column, and say if anything is different. They print the result table and then open a page that shows the two methods side by side. The runs on the page are recorded at that moment, on your computer.

- `demo.py` uses only Python.
- `demo.py --full` first installs a C++ compiler (about 400 MB, inside `.venv`), builds `core.cpp` and checks that it chooses the same cars as the Python code. If the compiler does not work on your computer, the runs continue in Python with the same results, but much more slowly.
- The saved results in `results/` are only read. New files go to `build/`.
- Add `--no-browser` if the page should not open by itself.

## What you should see
`120 of 120 runs are equal to the saved results, in every column.` and this result: our method is faster in 330 of 360 scenarios, by 5.2 % on average. It is slower in most mornings with a load above 100 %. The third tab of the page shows our largest loss.

The passengers are drawn at random from fixed seeds, so everybody gets the same ones. That is why `requirements.txt` names exact versions.

## Where things are
| File | Content |
|---|---|
| [paper/](paper/) | the paper: `paper.pdf`, built from `paper.md` by `build_pdf.py`; `paper-he.md` is a Hebrew translation |
| [PROTOCOL-DCS.md](PROTOCOL-DCS.md) | the rules, written before the runs (Hebrew) |
| [notes/dcs-results.md](notes/dcs-results.md) | the results (Hebrew, with a summary in English) |
| `results/grid-search.csv.gz`, `results/grid-check.csv.gz` | every run of the two stages |
| [grid.py](grid.py) | the experiment and its statistics |
| [tail.py](tail.py) | two later checks: the slowest passengers, and a smaller weight in the busy morning |
| [opening.py](opening.py) | a check of an inaccuracy in the simulator (Section 4.1 of the paper) |
| [evening.py](evening.py) | why our method does not lose in a busy evening (Section 4.5 of the paper) |
| [ours.py](ours.py), [core.cpp](core.cpp) | our method in Python, and the choice of the car in C++ |
| [record.py](record.py), [demo_page.html](demo_page.html) | the recording and the page |
| [board.py](board.py), [live.py](live.py), [firmware/](firmware/README.md) | the ESP32 chooses the cars |

`python -m pytest` runs the tests. The tests of `core.cpp` need the library that `demo.py --full` builds. One test compares our price with the code of [the earlier project](https://github.com/aviya1221/ASG3_OOP) and is skipped when that code is not in the folder above.

The simulator is downloaded at a fixed version and used unchanged. Its code has the MIT licence, its data CC BY 4.0.
