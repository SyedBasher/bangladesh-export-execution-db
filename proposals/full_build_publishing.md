# Proposal: how `.github/workflows/full_build.yml` should publish results

> **Owner's decision (2026-12-24): Implemented.** See "Owner's decisions (2026-12-24)" at the end.

Status: **proposal for the owner's decision. Nothing here is implemented, and no GitHub
setting has been changed.** Drafted 2026-12-11.

## What the workflows do now

- `full_build.yml`: runs the tests and the full build (core, v02, v03, v04 if priors
  exist, QA, manifest). It uploads a temporary Actions artifact (`data/public/**`,
  `data/derived/v02/**`, the two model reports, the manifest). Permissions: `contents: read`.
  Nothing is published, and artifacts expire.
- `build.yml`: runs the core only and uploads five files, one of which
  (`data/public/beoed_public_sample.csv`) the build no longer writes. Its schedule duplicates
  `full_build.yml`'s.
- `release.yml`: `contents: write`. It runs the core only, without v02/v03, QA or the
  manifest, then uploads the same five files, including the one that no longer exists. Its
  upload step would fail, and if it succeeded it would publish files that QA never checked.

## Proposal

1. **Keep `full_build.yml` read-only.** It stays the place where a build is made and checked.
   After QA:
   - Keep the QA stop as it is: `run_qa.py` already exits with an error when `qa_pass` is
     false, so a failed QA never reaches the upload step.
   - Run the public/private boundary check (the column check from Phase 3) on every file
     in `data/public/`, and fail on any private column.
   Then write `SHA256SUMS` for every file to be published, and upload the artifact with an
   explicit allowlist of files rather than `data/public/**`.

2. **Publish from a separate, manual job, as a draft.** Replace `release.yml` with a job
   that:
   - runs only on `workflow_dispatch`, with the release tag as input;
   - takes the artifact of a named, successful `full_build.yml` run rather than rebuilding,
     so what is published is exactly what was checked;
   - re-checks `qa_pass` and `SHA256SUMS`;
   - creates a **draft** GitHub Release (`gh release create --draft`) with the public files,
     the open analytical extract, `release_manifest.json` and `SHA256SUMS`. You review the
     draft and press "Publish" yourself.
   - holds `contents: write` in this job only.

3. **Remove `build.yml`.** It is superseded by `full_build.yml` and names a file that no
   longer exists. (Deleting a file needs your yes.)

4. **Optional GitHub setting (your decision; I would not change it):** a protected
   environment, for example `release`, with you as required reviewer on the publishing job.
   This adds a second approval before a draft is even created.

## What must never be published

The allowlist excludes `data/private/**`, `data/raw/**` (the BACI archive: CEPII is the
distributor), `data/derived/annual/**` (the full panel files, unless you decide to
include them), `models/*.pkl` or any fitted model object, and the tariff layer while it is
`pilot_unreconciled`.

## Open points before the first publication

- **Data licence for BEOED's outputs.** Still undecided (`LICENSING_DECISIONS.md`: CC BY 4.0
  or CC BY-NC 4.0, to be confirmed with a lawyer). A public release without it carries no
  explicit grant.
- **Runner capacity.** The local core stage once stopped for low memory on a 16 GB machine.
  The GitHub-hosted runner's memory should be checked against the build's peak before relying
  on the scheduled run, and the 180-minute timeout against a cold BACI download.
- **The scheduled run** (`cron: '30 3 15 2 *'`, 15 February) would rebuild on the same
  BACI 202601 with nothing new. It could be dropped until a new BACI vintage exists.

## Owner's decisions (2026-12-24)

Points 1 to 3 are in place: `full_build.yml` stops unless `qa_pass` is true and no
public file carries a private column, then stages an explicit allowlist with `SHA256SUMS`;
`release.yml` runs by hand on a named build, re-checks `SHA256SUMS` and `qa_pass`, refuses
private, model and tariff files, and creates a **draft** release; `build.yml` is gone.
Point 4 (a protected GitHub environment) is a GitHub setting and was not checked. The
licence open point was settled on 2026-12-11 (CC BY 4.0).
