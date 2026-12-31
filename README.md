# Automated bolting and head handling for multi-flange pressure-vessel closures

Leon Sandler, Independent Researcher — sandler.leon@gmail.com
ORCID [0009-0007-4584-808X](https://orcid.org/0009-0007-4584-808X)

Models, verification and figures for *"Automated bolting and head handling for
multi-flange pressure-vessel closures: a simulation-based design evaluation with a
delayed-coking case study,"* submitted to the **Journal of Manufacturing Systems**
(release v1.1.0; v1.1.0 adds derivations and analyses to v1.0.0, see below).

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
| B: + one bolt-transfer channel per head — **preferred for experimental development** (legacy procedure unchanged) | **1.82 h**; ≤ 2.5 h in 98 % (92 % with correlated inputs) |
| C: + one fewer star pass (needs preload validation) | **1.60 h**; ≤ 2.5 h in 100 % |
| D: + exactly optimised tool path (Held–Karp, load-spreading constraint) | 1.57 h — little gain: the opposite-bolt rule fixes most travel |
| E: + pipelined servicing | 1.57 h — no gain: bottom head is critical in every phase |
| Complete operation (bolting + heads + gaskets + leak test), best config | **3.43 h**; never ≤ 2.5 h — servicing steps alone are ≥ 1.12 h |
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
figures/                Figures 1–10, A.1 (v1.0.0 Fig. 3 in _superseded/)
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
```

## Citation

- Code and model, all versions (resolves to the latest): [10.5281/zenodo.22969547](https://doi.org/10.5281/zenodo.22969547)
- Release v1.0.0: [10.5281/zenodo.22969548](https://doi.org/10.5281/zenodo.22969548)
- Manuscript preprint: [10.5281/zenodo.22969550](https://doi.org/10.5281/zenodo.22969550)

## License

Code MIT (`LICENSE`); manuscript text and figures CC BY 4.0.
