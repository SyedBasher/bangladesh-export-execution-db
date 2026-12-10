# BEOED — standing rules for Claude sessions

The owner is an applied economist working on Windows, not a software engineer.
The goal of the current round is a first real, validated release on BACI 202601
(HS2012, 2012-2024), due before 15 January 2027 (Hinrich Foundation commitment).

## Rules

- Never invent numbers. Every figure you report must come from a file or a
  command output you can point to.
- Ask before changing any design, method or file the owner did not ask you to
  change. Fix bugs; propose everything else.
- Never weaken a test or a QA gate to make something pass. If a threshold looks
  wrong, show the numbers from the build and let the owner decide.
- Keep OFFICIAL and CALCULATED tariff values separate, and never fall back from
  a missing preferential rate to MFN. Never present unreconciled rates as
  observed.
- Stata variable names must stay within 32 characters.
- No new modules or features in this round.
- Do not push, delete files, or change GitHub settings without the owner's
  explicit yes.
- Report in plain English and short paragraphs.

## Working practice

- Use the virtual environment: `.venv\Scripts\python.exe`.
- Tests: `.venv\Scripts\python.exe -m pytest -q`.
- Full build: `.venv\Scripts\python.exe scripts/run_local_build.py`
  (`--check` for preflight, `--from STAGE` to resume).
- When a build stage fails: find the root cause, fix it, add or adjust a test
  that would have caught it, and record the fix in `BUILD_STATUS.md`.
- Entry and persistence probabilities, candidate firm matches and constraint
  layers are private. They must not appear in `data/public`.
