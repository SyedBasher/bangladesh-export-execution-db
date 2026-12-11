# Running the first real BEOED build

> **Historical.** Written for applying the v0.2.3 delivery and running the first build on
> BACI 202601, which was done on 2026-12-11 (see `BUILD_STATUS.md`). Steps 1 and 7 no
> longer apply: the repository is now on v0.3.0, and releases are made through
> `.github/workflows/full_build.yml` and `release.yml` (see `README.md`). The build
> commands themselves are still correct.

This is the step-by-step for the build that has never happened: the one where the pipeline
meets the actual CEPII BACI archive instead of a test fixture. Everything runs on your own
machine. None of it touches GitHub Actions, so your monthly usage is irrelevant to all of it.

Budget roughly two to four hours, most of which is the download and the year-by-year
aggregation, neither of which needs you in the room.

---

## Step 0 — What you need before you start

Python 3.10 or newer, and about 8 GB of free disk. The archive itself is large, and the build
extracts one year of BACI at a time into `data/tmp`, deleting each year before the next, so
peak usage is the zip plus one year rather than the whole thing unpacked.

Check your Python version:

```
python --version
```

If that prints 3.9 or older, or prints nothing, use `python3` in place of `python` for every
command below.

---

## Step 1 — Replace your repository contents

Extract `beoed-v0.2.3.zip`. Inside is a single folder, `beoed-v0.2.3`, holding the complete
project. Its contents replace what you have.

If you are working in a local clone of your repo, the cleanest way is to delete the tracked
files and copy these in over the top, rather than merging folder by folder. Four files from
the older releases are gone deliberately and should not survive:

```
docs/BEOED_Companion_Guide_v0.4.pdf
docs/BEOED_Companion_Guide_v0.4.tex
docs/BEOED_Companion_Methodology_and_Navigation_v0.4.pdf
docs/BEOED_Companion_Guide_v0.1.4.pdf
```

They describe a method the code no longer implements, which is worse than having no companion
document at all. `docs/BEOED_Companion_Guide_v0.1.5.pdf` replaced them; it is itself now
superseded by `docs/methodology.md` and kept, labelled, in `docs/archive/`.

Do not push yet. The build comes first; there is no point publishing code whose output nobody
has seen.

---

## Step 2 — Install the dependencies

From inside the project folder:

```
pip install -r requirements.txt
```

Eight packages, all standard. If you prefer to keep this isolated from your other Python work:

```
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # macOS or Linux
pip install -r requirements.txt
```

---

## Step 3 — Check the environment before committing to a long run

```
python scripts/run_local_build.py --check
```

This prints your Python version, your package versions, your free disk, and then either
`Preflight: ok.` or a list of what is wrong. It builds nothing and takes a second. If it
reports a problem, fix that first — every one of them would otherwise surface somewhere less
obvious, often after the download has already finished.

---

## Step 4 — Run the build

```
python scripts/run_local_build.py
```

That is the whole thing. It runs seven stages in order and stops at the first required one
that fails:

| Stage | What it does |
|---|---|
| `tests` | the unit and smoke tests (186 at v0.3.0) — confirms the code is intact before spending hours |
| `core` | downloads BACI, builds metadata and annual aggregates, the price index, the training panels, the entry and persistence models, the public exports and the DuckDB file |
| `v02` | the complexity and product-space layer |
| `v03` | the public firm-capability seed |
| `v04` | value capture — skipped automatically unless you have supplied priors |
| `qa` | the release quality gate |
| `manifest` | writes `release_manifest.json` with hashes |

Everything printed to the screen is also written to `logs/build_<timestamp>.log`, together
with a header recording your Python and package versions. That log is what I need if anything
goes wrong.

The download is the slow part and the part most likely to fail, because CEPII sometimes
refuses cloud and datacentre IP ranges. From a home or office connection in Dhaka it should be
fine. If it does refuse, the archive can be downloaded by hand from
<https://www.cepii.fr/CEPII/en/bdd_modele/bdd_modele_item.asp?id=37> and placed at
`data/raw/BACI_HS12_V202601.zip`; the build will find it there and skip the download.

---

## Step 5 — If a stage fails

The runner tells you which stage failed and how to resume. Fix the cause, then:

```
python scripts/run_local_build.py --from core
```

Stages already completed are not repeated, so a failure at `v02` three hours in does not mean
downloading BACI again. `--skip-tests` omits the test stage on a resume; `--only qa` runs a
single stage.

Send me the log file. It contains the traceback, the stage, and the environment header, which
is normally enough to identify the cause without a second round trip. A failure here is
expected and useful — it is the first time this code has seen real data, and the cheapest
moment to find out what it got wrong.

---

## Step 6 — Read the output before publishing anything

When the run completes, four things deserve your attention before the results go anywhere:

`models/validation_report.json` holds the honest verdict on the models. Look at the holdout
AUC for `entry_probability_3y` and `persistence_probability_3y`. An AUC near 0.5 means the
features carry no signal; something implausibly high, above roughly 0.95, usually means
information has leaked from the outcome into a feature, and is a reason to stop rather than
celebrate. The `feature_ablation` block shows what each family of features contributes on its
own. The `selection` block reports the estimated correlation between the entry and persistence
equations, with a pair-clustered interval. That estimate holds only under the exclusion
restriction named in the same block, and the `offset_sensitivity` entry shows how small a
direct effect of the excluded variables on persistence would bring it to zero. Do not read
it as a finding that selection is present or absent.

`models/qa_report.json` says which release gates passed. The thresholds in `config/build.yml`
were set before anyone had seen a real distribution, so some of them are likely to be wrong in
one direction or the other. Do not loosen a gate to make it pass; tell me what it flagged, and
we decide whether the gate or the data is at fault.

`release_manifest.json` should now list files that exist, with hashes. It currently lists five
that do not.

`data/public/` is the database itself. Open the CSV and read fifty rows as an economist rather
than as a developer: are the destination markets plausible, are the entry probabilities
ordered in a way you would defend, does anything sit at exactly 0 or exactly 1.

---

## Step 7 — Only then, push

Once the numbers survive your reading, commit and push. Adding `[skip ci]` to the end of the
commit message prevents the push from triggering the test workflow, in case your Actions
allowance is still constrained:

```
git add -A
git commit -m "v0.2.3: first full build on BACI 202601 [skip ci]"
git push
```

GitHub Pages deploys separately and is unaffected by `[skip ci]`, so the site will still
update.

After that, the February schedule in `.github/workflows/full_build.yml` takes over and the
annual rebuild runs without you — which is the point.

---

## The tariff pilot, separately

The tariff engine is not part of this chain, because it depends on an external extract rather
than on BACI. Once the core build is done and sound:

```
python scripts/fetch_tariffs.py
python scripts/normalise_tariff_extract.py --help
```

The reconciliation gate needs a real TARIC extract for the seven pilot products, downloaded
from CIRCABC. That is a separate afternoon and should not hold up the core.
