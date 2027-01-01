# Throughput-constrained design and formal verification of automated multi-tool assembly systems

Leon Sandler, Independent Researcher — sandler.leon@gmail.com
ORCID [0009-0007-4584-808X](https://orcid.org/0009-0007-4584-808X)

Models, verification, benchmarks and figures for *"Throughput-constrained design and formal
verification of automated multi-tool assembly systems: a pressure-vessel closure case study,"*
submitted to the **Journal of Manufacturing Systems** (release v1.2.0; v1.1.0 and v1.2.0 add
analyses to v1.0.0, see below).

> **Every performance figure here is a model prediction from stated assumptions.**
> No system has been built or tested. The step-time ranges, bolt-circle diameters and
> head masses are assumptions or swept parameters, labelled as such in the code.

## The question

An automated architecture for opening and closing a 92-bolt, three-flange coke drum —
orbital pneumatic torque runners, a bolt carousel, a counterbalanced head manipulator and
an interlocking sequence controller — was first proposed with targets of 1.5–2.5 h
bolting, ±2 % torque accuracy and no personnel in the hazard zone. This repository tests
each target.

## What the models say

| Question | Result |
|---|---|
| Bolting time, 1 torque head per flange | median **7.96 h**; best case 2.96 h — cannot meet 2.5 h |
| Bolting time, 4 synchronised heads per flange (A) | median **2.28 h**; ≤ 2.5 h in 73 % of samples |
| Rate-limiting element with 4 heads | the **carousel** (26 % of bottom-flange time) |
| B: + one bolt-transfer channel per head — best *uniform* configuration (legacy procedure unchanged) | **1.82 h**; ≤ 2.5 h in 98 % (92 % with correlated inputs; 74–86 % in the event-level simulation, v1.2.0) |
| C: + one fewer star pass (needs preload validation) | **1.60 h**; ≤ 2.5 h in 100 % |
| D: + exactly optimised tool path (Held–Karp, load-spreading constraint) | 1.57 h — little gain: the opposite-bolt rule fixes most travel |
| E: + pipelined servicing | 1.57 h — no gain: bottom head is critical in every phase |
| Complete operation (bolting + heads + gaskets + leak test) | B **3.68 h**, R 3.46 h, F 3.51 h (3.43 h only for the unqualified D/E); never ≤ 2.5 h |
| Ranking 1 > 2 > 4 heads > 4 heads + 4 channels | held across all 20,000 simulated samples under uniform, triangular and correlated inputs |
| Servicing envelope for a 2.5 h complete operation | ≤ 41 min (B) or 54 min (C) vs 1.85 h median assumed |
| Time budget the 2.5 h target implies | 23 s per bolt-pass vs 75 s modelled |
| ±2 % torque accuracy | almost no effect on preload; nut-factor scatter dominates |
| Torque–angle re-torque | bolts outside ±10 % of target: 32 % → 5 % (CV_K 10 %) |
| Interlock logic as first specified | safe, but **1,232 of 2,105** states deadlock after an ESD mid-sequence |
| With a resume rule | 0 deadlocks, 0 safety violations; every interlock mutant detected |
| Pneumatic head lift | needs a counterbalance carrying ≥ 70 % of a 10 t head |

## Added in v1.1.0

| Topic | What was added | Result |
|---|---|---|
| Rail-travel equation (Eq. 3) | derivation from arc length + cyclic (Lee) distance; independent geometric recomputation | 27 cases, exact agreement |
| State-machine figure (Fig. 3) | state machine redrawn (vector PDF + 600 dpi TIFF) | `figures/figure3_state_machine.png` |
| States and transitions | Moore-machine formalism; partition-refinement minimality test; closed-form state counts; full transition table; verification at the real flange sizes | 145 classes at N = 12, no mergeable modes; \|S\|(N) = 46N + 163 exactly for N = 1–24; N = 48: 2,371 states, 1,213,952 transitions, 0 violations, 0 deadlocks |
| Monte Carlo procedure | 20 random variables, PCG64 seed, common random numbers; bootstrap (2,000), 20 seeds, 3 Latin hypercube designs | median of B 1.823 h [1.818, 1.828]; P(≤ 2.5 h) 0.980 [0.978, 0.982]; seed SD ≤ 0.014 h |
| Derivations of Eqs. 9–12 | K from thread friction (μ ≈ 0.12–0.15 for K = 0.16–0.20); ISO 724 stress area; GUM error propagation checked against sampling; cylinder force balance | Eq. 11 within 3 % for CV_K ≤ 0.10, −27 % at 0.20 (results use sampling) |

No v1.0.0 result changed: `jms/revision_analyses.py` asserts that the published medians are
reproduced before running anything new.

## Added in v1.2.0

| Topic | What was added | Result |
|---|---|---|
| Configuration framework | T_f(N, r, c) decomposition, regime boundaries, 35 synthetic configurations | bottleneck migrates tool work → transfer → supporting ops; B is supporting-bound; surrogate within 2.5 % |
| Per-flange allocation | min Σ(r + αc) s.t. P(bolting ≤ 2.5 h) ≥ 0.95, first under M1 (F), then under **all six** variability models (robust, 1,575 allocations, confirmed on independent draws) | **R** (8 heads + 2 channels bottom, 4 + 2 top, 1 + 1 inlet): worst case 0.958 (search) / 0.960 (confirmation), 14 % cheaper than B, same for α = 0.25–1; F (4 + 1 top) is near-robust only (worst case 0.941) |
| Discrete-event simulation | individual retries/reviews, per-bolt variation, head synchronisation, channel queues, shared air | expected-delay model is optimistic for multi-head stations: B 0.98 → 0.74–0.86 |
| Elastic interaction | linear bolt-interaction model, benchmarked on a published M72 flange study; eight simultaneous heads on the 48-bolt head; attainment vs number of check passes | pattern within 0.25 pp; 8 heads = 1 or 4 heads for local coupling, better for flange-wide coupling; compliant joints need 4 check passes → robust allocation costs 21 units |
| Preload benchmark | Farias torque–clamp-force data (48 tests), held-out prediction | MAPE 3.3 % (per condition), 15.7 % (per friction class) |
| Operation-time benchmark | West & Deuse screw-driving data (22,500 operations) as empirical multipliers | ranking of medians unchanged; B 0.83 / 0.74 |
| Controller v2 | gas check before bolting, head-lock and per-bolt physical engagement confirmation, protected resume memory; invariants I1–I11 on every transition, progress P1, recovery P2, alternation P3 | v1 fails I1, I8–I10, P2, P3; v2 passes all at N = 4–48 (22N + 70 states); 14/14 mutants detected |
| Shared compressed air | drum-wide supply for K tools, tool time × max(1, R/K) | R keeps ≥ 0.95 for K ≥ 12 of its 13 tools; 0.91 at K = 10 |

## Benchmark data (not redistributed in raw form)

The derived tables `code/benchmarks/farias_runs.csv` and `code/benchmarks/screw_driving_ops.csv`
are extracted from two public datasets, both CC BY 4.0:

- Farias A. *Dataset on force and torque for fastener clamping*, Mendeley Data v4,
  [10.17632/jffwrb4pcd.4](https://doi.org/10.17632/jffwrb4pcd.4) (described in Ferreira et al.,
  Data in Brief 52 (2024) 110022). Save the archive as `code/benchmarks/data/farias/farias_v4.zip`.
- West N, Deuse J. *Industrial screw driving dataset collection*, Zenodo v1.2.4,
  [10.5281/zenodo.23853641](https://doi.org/10.5281/zenodo.23853641). Save
  `s01_variations-in-thread-degradation.zip`, `s02_variations-in-surface-friction.zip` and
  `s04_variations-in-assembly-conditions-2.zip` in `code/benchmarks/data/west_deuse/`.

Then `python -I benchmarks/preprocess_benchmarks.py` regenerates the two tables.

## Contents

```
code/
  pabhs_model.py        geometry, star-sequence rail travel, Monte Carlo cycle time,
                        sensitivity, admissibility, bottleneck-removal study (A–E) with an
                        exact constrained tool-path optimiser, preload, manipulator, FMEA,
                        exposure
  plc_verify.py         exhaustive state-space check of the interlock logic, liveness
                        (deadlock) check, and mutation tests
  make_figures.py       Figures 1–10 (300 dpi PNG + TIFF)
  harvest_refs.py       Crossref metadata + abstracts for every DOI reference
  build_manuscript.py   manuscript; every number read from the JSON outputs
  jms/revision_analyses.py   v1.1.0 analyses -> jms/revision_results.json
  jms/make_figures_jms.py    redrawn Fig. 3 and convergence Fig. A.1
  jms/make_jms_build.py      derives jms/build_manuscript_jms.py from build_manuscript.py
                             by asserted text replacements (the diff from the v1.0.0
                             version is exactly what that script lists)
  jms/build_submission_items.py  highlights, cover letter, figure files
  jms/crossref_new.py        Crossref metadata for the references added in v1.1.0
  jms/plc_verify2.py         v1.2.0 controller v2 + progress/recovery/alternation checks
  jms/revision2_analyses.py  v1.2.0 analyses -> jms/revision2_results.json
  jms/make_figures_jms2.py   Figures 11–15
  jms/make_jms_build2.py     derives jms/build_manuscript_jms2.py from build_manuscript_jms.py
  jms/build_response2.py     point-by-point record of the pre-submission feedback
  jms/revision3_analyses.py  robust allocation, eight-head elastic check, check-pass and
                             air-supply sensitivity, state-count check -> jms/revision3_results.json
  jms/make_jms_build3.py     derives jms/build_manuscript_jms3.py (the submitted version)
  jms/build_response3.py     record of the third feedback round (A–E)
  jms/rubriq_merge3.py       selective merge of the copyedited manuscript (jms/rubriq/)
  benchmarks/                preprocessing script + derived benchmark tables
figures/                Figures 1–15, A.1 (earlier Fig. 3 versions in _superseded/)
manuscript/             JMS manuscript and highlights
```

## Reproducing

```bash
pip install -r requirements.txt
cd code
python pabhs_model.py      # -> pabhs_results.json (seed 20260925, 20,000 samples)
python plc_verify.py       # -> plc_verify_results.json
python make_figures.py     # -> figures/
python build_manuscript.py
# v1.1.0 additions
python jms/revision_analyses.py   # -> jms/revision_results.json (~5 min)
python jms/make_figures_jms.py
python jms/make_jms_build.py && python jms/build_manuscript_jms.py   # set PABHS_OUT for the output folder
# v1.2.0 additions
python jms/plc_verify2.py         # -> jms/plc_verify2_results.json
python jms/revision2_analyses.py  # -> jms/revision2_results.json (~7 min)
python jms/make_figures_jms2.py
python jms/revision3_analyses.py  # -> jms/revision3_results.json (~10 min)
python jms/make_figures_jms.py && python jms/make_figures_jms2.py
python jms/make_jms_build.py && python jms/make_jms_build2.py && python jms/make_jms_build3.py
python jms/build_manuscript_jms3.py   # manuscript before copyediting
python jms/rubriq_merge3.py jms/rubriq/PABHS_JMS_Manuscript_rub.docx out.docx   # submitted version:
    # US-English copyedit kept, sense-changing edits reversed (listed and asserted in the script)
```

## Citation

- Code and model, all versions (resolves to the latest): [10.5281/zenodo.22969547](https://doi.org/10.5281/zenodo.22969547)
- Release v1.0.0: [10.5281/zenodo.22969548](https://doi.org/10.5281/zenodo.22969548)
- Manuscript preprint, all versions: [10.5281/zenodo.22969549](https://doi.org/10.5281/zenodo.22969549); JMS manuscript v2.0.0: [10.5281/zenodo.25860331](https://doi.org/10.5281/zenodo.25860331)

## License

Code MIT (`LICENSE`); manuscript text and figures CC BY 4.0.
