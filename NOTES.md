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

## Step 3: first faults and `inject`

- **A fault changes where a metric is heading, not its value.** `disk_full` returns
  "the disk goes towards 98.5%", and `update_metrics` moves it there with the same
  formula used for a healthy client. The symptom appears gradually, and when the
  fault is repaired the value goes back to normal gradually too.
- **Each fault is a function of the client, listed in the `EFFECTS` dictionary.** It
  returns values and log messages without changing anything, so it is easy to test.
  Adding a fault means writing one function and one dictionary entry.
- **`offline` is the exception, handled in `tick()`.** An offline machine does not send
  wrong values, it sends none: the last ones stay in the file and the heartbeat ages.
- **`inject` leaves a file in `state/commands/`, `run` applies it.** This keeps one
  writer for `clients.json`. There is one file per request, named by time, so requests
  stay in order and two of them cannot overwrite each other.
- **One fault per client at a time.** A second one is ignored and recorded. In the
  evaluation every detected problem then has exactly one known cause.
- **`events.jsonl` is the truth, `clients.json` only the symptoms.** The word "fault"
  never appears in what the monitor reads, otherwise the evaluation would be rigged.
- **`clients.json` also contains the simulated time.** The monitor compares it with
  the last heartbeat; the clock of the real computer would be wrong at any speed but 1.
- **`--fault-rate` is in faults per client per simulated hour.** It does not depend on
  the length of a tick. Checked: rate 2 on 6 clients for 24 hours gave 292 faults, 288
  expected.

## Session 1 review

- **`gpu_overheat` heads to 96 C, not to the alarm threshold of 90.** The temperature
  always moves by a few degrees. Heading to exactly 90 it would sit on the threshold:
  measured over 100 simulated hours, only half of the readings are above 90 and the
  alarm would switch off 46 times per hour. At 96 every reading stays above it.
- **Below 90 C the log only has a warning.** A GPU can be warm because it is working
  hard, so warm is not yet a fault.
- **An offline client is recognised by its heartbeat, not by its values.** The values are
  the last ones it sent, so they look healthy. The sign is `last_heartbeat` falling
  behind the `time` at the top of `clients.json`.

## Step 4: detector, first rules

- **A rule is a function: client in, anomaly or None out.** Rules are kept in the
  `RULES` list, and `find_anomalies` runs all of them on every client. As with faults,
  adding one means one function and one entry.
- **Thresholds are in `config.yaml`.** They can be changed without touching the code.
- **`labmon` does not import `labsim`.** It only reads `clients.json`, so it could watch
  a real lab that writes the same file.
- **Every anomaly carries its evidence and since when.** A person, or Claude, can check
  it without looking at the code. "Since when" comes from the history, so it goes back
  20 readings (200 seconds) at most.
- **Tests break a client in memory and never wait.** They check that the right problem is
  found and that nothing else is: the comparison is with the whole list of anomalies.
- **Rules for hung jobs and driver errors will come with their faults,** so that each
  rule has a fault to be tested with.
- **Offline means silent for more than 60 seconds,** so 60 exactly is still fine. The age
  is the lab's time minus the last heartbeat.
- **`since` is always text, copied from the client,** because JSON has no type for dates.
