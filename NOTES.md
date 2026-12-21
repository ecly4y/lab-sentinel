# Design notes

Decisions, in the order they were taken, and the reason for each one.

## Step 1: project layout

- **Two packages, `labsim` and `labmon`.** The simulator plays the lab, the
  monitor watches it. They only share files in `state/`, as a real monitor would
  only see what the machines report.
- **State in JSON files, no database.** One can open them with any editor, and a
  handful of clients does not need more.
- **`state/` is not in git.** Every run recreates it.
- **Only PyYAML and pytest.** Everything else comes from the standard library.

## Step 2: healthy lab

- **`tick()` never waits and never touches the disk.** It changes the lab in memory
  and returns the log lines; `run` does the waiting and the writing. Tests and the
  evaluation can then play hours of lab in a fraction of a second.
- **Simulated clock.** Every timestamp comes from `lab.now`, which moves 10 seconds
  per tick. `--speed` only changes how long we wait between two ticks, so a rule
  like "no heartbeat for 60 s" means the same at any speed.
- **Only `run` writes `clients.json`.** Two processes that read, change and rewrite
  the same file would lose each other's updates. Other commands will leave a
  request in a folder and `run` will apply it at the next tick.
- **Write to a temporary file, then `os.replace`.** The monitor can read at any
  moment and never finds half a file. The file is only missing for an instant when
  `run` starts, so the monitor has to handle that case.
- **One random generator inside `Lab`.** `--seed` repeats the same choices, so a
  bug or an evaluation can be reproduced.
- **Metrics move 30% of the way to their normal value at each tick, plus noise.**
  Temperatures rise and fall gradually, like real ones, when a job starts or ends.
- **Jobs end at random after 80% of the expected duration.** Checked on one
  simulated day: the slowest took 1.52 times the expected duration, far from the
  3 times that will mean "hung".
- **The last 20 readings are in `clients.json`.** `labmon check` starts from zero
  every time, so it needs them for the z-score and to say since when a value is bad.
- **Open point for the detector: the z-score alone raises false alarms.** On one
  healthy day (seed 3) it goes over 3 in 216 of 51,726 readings. All of them come
  during steady jobs: with only 20 similar readings the standard deviation is
  sometimes tiny, so normal noise looks extreme. The hottest of these GPUs was at
  76.1 C, so also asking for a minimum temperature would remove them.
