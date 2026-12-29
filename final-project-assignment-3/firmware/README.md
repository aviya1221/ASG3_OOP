# The ESP32 chooses the cars

The `liftsim` simulator runs on the PC. For every choice of a car it sends the state of all cars to the ESP32 over WiFi, and the board answers with the number of a car. The same program on the board serves both methods: the load price sent at the start of a run is 0 for DCS and 0.15 for our method. Simulated time stands still during the question, so the speed of the board does not change the results.

| Path | Content |
|---|---|
| [`../core.cpp`](../core.cpp) | the calculation: the same file on the PC and on the board, with smaller tables here |
| [`lib/choose/service.h`](lib/choose/service.h) | the messages and their format |
| [`src/main.cpp`](src/main.cpp) | WiFi and the log on USB |
| [`host/host.cpp`](host/host.cpp) | the board's code as a program on the PC, for checks without a board |
| [`../board.py`](../board.py) | the PC side: asks the board, compares every choice, saves the times |

Limits: 8 cars, 64 levels, 128 planned stops for each car, 4,096 bytes for each message. Anything larger is answered with an error, never with a wrong car. The tables take 47 KB.

This is a separate program from [`firmware/`](../../firmware/README.md) of assignment 3. The board holds one of them at a time.

## Run it
1. In `final-project-assignment-3/`: `.venv/Scripts/python -m pip install platformio==6.2.0`.
2. The WiFi settings are those of assignment 3 (`firmware/include/secrets.h` in the repository root; how to write it: [Station mode](../../firmware/README.md#station-mode-the-board-joins-an-existing-network)). Without that file the board opens its own network, `elevator-esp32`.
3. Connect the board by USB and, in this folder, run `../.venv/Scripts/python -m platformio run -t upload`.
4. `../.venv/Scripts/python -m platformio device monitor` prints the address every 5 seconds while no PC is connected.
5. In `final-project-assignment-3/`: `.venv/Scripts/python board.py run --address <address>:3333`.

The last command runs both methods from beginning to end, on the passengers of the example in the paper. It compares every choice with the Python code and saves each choice with its times in `results/`. After a lost connection the question is asked again; the output says how often that happened.

Without a board: build the program (command in [`board.py`](../board.py)), then `board.py run --program` or `board.py buildings`.
