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
