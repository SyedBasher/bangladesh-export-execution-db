"""Run the whole BEOED build on a local machine, in order, with a log worth sending back.

The point of this script is not to add a build stage.  It is to make the first real build
reproducible and legible: each stage is timed, its output is captured to
``logs/build_<timestamp>.log`` as well as to the screen, and a failure stops the chain at the
stage that failed rather than cascading into a second, less informative error.

Run it from the repository root::

    python scripts/run_local_build.py            # everything
    python scripts/run_local_build.py --from v02 # resume after a failure
    python scripts/run_local_build.py --only core
    python scripts/run_local_build.py --check    # environment only, no build

If a stage fails, send the log file.  It contains the traceback, the stage that produced it,
and the environment header, which is usually enough to fix the cause without a second round
trip.
"""
from __future__ import annotations

import argparse
import platform
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
LOGS = ROOT / "logs"

# Ordered.  The key is what --from and --only accept; the third element says whether a
# failure should stop the chain (the tariff pilot is optional and must not block the core).
STAGES: list[tuple[str, list[str], bool]] = [
    ("tests", [sys.executable, "-m", "pytest", "-q"], True),
    ("core", [sys.executable, "scripts/build_all.py"], True),
    ("v02", [sys.executable, "scripts/build_v02.py"], True),
    ("v03", [sys.executable, "scripts/build_v03.py"], True),
    ("v04", [sys.executable, "scripts/build_v04.py"], False),
    ("qa", [sys.executable, "scripts/run_qa.py"], True),
    ("manifest", [sys.executable, "scripts/write_manifest.py"], True),
]

MIN_FREE_GB = 8.0


def skip_reason(name: str, root: Path = ROOT) -> str | None:
    """Why an optional stage should not run at all, or None if it should.

    The value-capture layer (stage v04) needs documented priors. Without them the stage has nothing to do,
    and running it only to record "FAILED" misstates what happened.
    """
    if name == "v04":
        priors = root / "data" / "external" / "value_capture_priors.csv"
        if not priors.is_file() or priors.stat().st_size == 0:
            return ("no data/external/value_capture_priors.csv; the value-capture layer "
                    "needs documented priors (optional stage)")
    return None


def _env_header() -> str:
    free_gb = shutil.disk_usage(ROOT).free / 1024**3
    lines = [
        "BEOED local build",
        f"started_utc     : {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
        f"repo            : {ROOT}",
        f"python          : {sys.version.split()[0]} ({sys.executable})",
        f"platform        : {platform.platform()}",
        f"free disk (GB)  : {free_gb:.1f}",
    ]
    for pkg in ("pandas", "numpy", "sklearn", "scipy", "pyarrow", "duckdb", "yaml", "requests", "openpyxl"):
        try:
            mod = __import__(pkg)
            lines.append(f"{pkg:<16}: {getattr(mod, '__version__', 'unknown')}")
        except Exception as exc:  # noqa: BLE001 - reporting, not handling
            lines.append(f"{pkg:<16}: MISSING ({exc.__class__.__name__})")
    return "\n".join(lines)


def _preflight() -> list[str]:
    """Things that are cheaper to catch now than three hours into a build."""
    problems: list[str] = []
    if sys.version_info < (3, 10):
        problems.append(f"Python {sys.version.split()[0]} is too old; 3.10 or newer is required.")
    if not (ROOT / "config" / "build.yml").exists():
        problems.append("config/build.yml is missing — run this from the repository root.")
    if not (SRC / "beod" / "__init__.py").exists():
        problems.append("src/beod is missing — the archive may not have been extracted fully.")
    free_gb = shutil.disk_usage(ROOT).free / 1024**3
    if free_gb < MIN_FREE_GB:
        problems.append(
            f"Only {free_gb:.1f} GB free. The BACI archive plus one extracted year needs "
            f"roughly {MIN_FREE_GB:.0f} GB of headroom."
        )
    for pkg in ("pandas", "numpy", "sklearn", "scipy", "pyarrow", "duckdb", "yaml", "requests", "openpyxl"):
        try:
            __import__(pkg)
        except ImportError:
            problems.append(f"Package '{pkg}' is not installed; run: pip install -r requirements.txt")
    return problems


def _run(name: str, cmd: list[str], log) -> tuple[bool, float]:
    banner = f"\n{'=' * 72}\n[{name}] {' '.join(cmd)}\n{'=' * 72}"
    print(banner, flush=True)
    log.write(banner + "\n")
    log.flush()

    env_path = str(SRC)
    import os

    env = dict(os.environ)
    env["PYTHONPATH"] = env_path + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    env.setdefault("PYTHONUNBUFFERED", "1")

    started = time.time()
    proc = subprocess.Popen(
        cmd, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, bufsize=1,
    )
    assert proc.stdout is not None
    for line in proc.stdout:
        sys.stdout.write(line)
        sys.stdout.flush()
        log.write(line)
    proc.wait()
    elapsed = time.time() - started
    status = "ok" if proc.returncode == 0 else f"FAILED (exit {proc.returncode})"
    tail = f"[{name}] {status} in {elapsed / 60:.1f} min"
    print(tail, flush=True)
    log.write(tail + "\n")
    log.flush()
    return proc.returncode == 0, elapsed


def main() -> int:
    ap = argparse.ArgumentParser(description="Run the BEOED build locally.")
    ap.add_argument("--from", dest="start", metavar="STAGE",
                    help="resume from this stage (" + ", ".join(s for s, _, _ in STAGES) + ")")
    ap.add_argument("--only", metavar="STAGE", help="run a single stage")
    ap.add_argument("--check", action="store_true", help="run the environment check and stop")
    ap.add_argument("--skip-tests", action="store_true", help="omit the test stage")
    args = ap.parse_args()

    header = _env_header()
    print(header, flush=True)

    problems = _preflight()
    if problems:
        print("\nPreflight found problems:\n", flush=True)
        for p in problems:
            print(f"  - {p}", flush=True)
        if not args.check:
            print("\nFix these first; nothing was built.", flush=True)
        return 1
    print("\nPreflight: ok.", flush=True)
    if args.check:
        return 0

    names = [s for s, _, _ in STAGES]
    stages = list(STAGES)
    if args.only:
        if args.only not in names:
            print(f"Unknown stage '{args.only}'. Choose from: {', '.join(names)}")
            return 2
        stages = [s for s in stages if s[0] == args.only]
    elif args.start:
        if args.start not in names:
            print(f"Unknown stage '{args.start}'. Choose from: {', '.join(names)}")
            return 2
        stages = stages[names.index(args.start):]
    if args.skip_tests:
        stages = [s for s in stages if s[0] != "tests"]

    LOGS.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    log_path = LOGS / f"build_{stamp}.log"

    timings: list[tuple[str, float, bool]] = []
    failed: str | None = None
    with log_path.open("w", encoding="utf-8") as log:
        log.write(header + "\n")
        for name, cmd, required in stages:
            reason = skip_reason(name)
            if reason:
                line = f"[{name}] skipped: {reason}"
                print(line, flush=True)
                log.write(line + "\n")
                timings.append((name, 0.0, None))
                continue
            ok, elapsed = _run(name, cmd, log)
            timings.append((name, elapsed, ok))
            if not ok:
                if required:
                    failed = name
                    break
                log.write(f"[{name}] optional stage failed; continuing.\n")

        summary = ["", "=" * 72, "summary", "=" * 72]
        for name, elapsed, ok in timings:
            label = "skipped" if ok is None else ("ok    " if ok else "FAILED")
            summary.append(f"  {name:<10} {label:<7} {elapsed / 60:6.1f} min")
        if failed:
            summary += [
                "",
                f"The build stopped at '{failed}'. Nothing after it ran.",
                f"Send this log file: {log_path}",
                f"To resume once the cause is fixed: python scripts/run_local_build.py --from {failed}",
            ]
        else:
            summary += ["", "All stages completed.", "",
                        "Worth looking at before anything is published:",
                        "  models/validation_report.json   - holdout AUC, ablation, selection rho",
                        "  models/qa_report.json           - which gates passed",
                        "  release_manifest.json           - what exists and its hashes",
                        "  data/public/                    - the released tables"]
        text = "\n".join(summary)
        print(text, flush=True)
        log.write(text + "\n")

    print(f"\nLog written to {log_path}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
