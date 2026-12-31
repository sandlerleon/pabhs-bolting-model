# -*- coding: utf-8 -*-
"""Analyses added for the Journal of Manufacturing Systems version .

  R1  Eq. (3), rail travel: independent geometric re-computation of the carriage travel
      (explicit head angles, every admissible rotation enumerated) against travel_m().
  R3  State machine (Fig. 3): reachable-state count per mode for N = 1..24 bolts and its
      closed form; Moore partition refinement on the reachable machine to test whether any
      of the 13 modes is redundant (behaviourally equivalent to another).
  R4  Monte Carlo: convergence of the reported estimators with sample size, bootstrap
      confidence intervals, 20 independent seeds, and Latin hypercube sampling.
  R5  Eqs. (9)-(12): nut factor implied by thread and bearing friction (9); ISO 724 basis of
      the stress area (10); first-order CV formula against the 200,000-sample model (11).

Every number written to revision_results.json is produced here; nothing is typed in.

    python jms/revision_analyses.py
"""
import io
import json
import math
import os
import sys
import itertools
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import pabhs_model as pm          # noqa: E402
import plc_verify as pv           # noqa: E402

OUT = {}
R0 = json.load(io.open(os.path.join(ROOT, "pabhs_results.json"), encoding="utf-8"))

# ====================================================================== R1  Eq. (3)


def travel_geometric(seq, n, D, runners):
    """Carriage travel computed from head angles, not from the cyclic-distance formula.
    Heads sit at angles phi + 2*pi*h/r (h = 0..r-1). To work bolt b the carriage rotates by
    the smallest |dphi| that puts SOME head on bolt b's angle 2*pi*b/n; it may turn either
    way. Every candidate rotation by an integer number of bolt pitches in (-n, n) is tried."""
    pitch_ang = 2 * math.pi / n
    m = n // runners
    seen, stations = set(), []
    for b in seq:
        if b % m not in seen:
            seen.add(b % m)
            stations.append(b)
    pos = stations[0]                       # index of the bolt under head 0
    total = 0.0
    for b in stations[1:]:
        heads = {(pos + h * m) % n for h in range(runners)}
        if b in heads:
            continue
        best = min(abs(k) for k in range(-n + 1, n)
                   if any((hb + k) % n == b for hb in heads))
        total += (D / 2.0) * best * pitch_ang          # arc length = radius x angle
        # shift every head by the chosen rotation (direction does not matter for the set)
        k = next(k for k in sorted(range(-n + 1, n), key=abs)
                 if any((hb + k) % n == b for hb in heads))
        pos = (pos + k) % n
    return total


r1 = {}
maxdiff = 0.0
for name, f in pm.FLANGES.items():
    n = f["n"]
    for r in (1, 2, 4):
        for pat, seq in (("legacy star", pm.legacy_star(n)), ("circular", pm.circular(n)),
                         ("optimised", pm.optimised_star(n, r))):
            a = pm.travel_m(seq, n, 1.0, r)[0]
            g = travel_geometric(seq, n, 1.0, r)
            maxdiff = max(maxdiff, abs(a - g))
            r1["%s | r=%d | %s" % (name, r, pat)] = {"formula_perD": round(a, 6),
                                                      "geometric_perD": round(g, 6)}
OUT["R1_rail_travel"] = {"cases": r1, "n_cases": len(r1), "max_abs_diff_perD": maxdiff}
print("R1 rail travel: %d cases, max |formula - geometric| = %.2e D" % (len(r1), maxdiff))

# ====================================================================== R3  state machine
OUTPUT = {   # Moore output of each mode: physical commands and permissives sent to the plant
    "IDLE": ("off", "off", "off", "-"), "ATMOS_CHECK": ("off", "off", "off", "-"),
    "UNBOLT": ("loosen", "off", "off", "-"), "HEAD_OPEN": ("off", "lift", "off", "-"),
    "OPEN": ("off", "off", "off", "open"), "GASKET": ("off", "off", "off", "-"),
    "HEAD_CLOSE": ("off", "lower", "off", "-"), "BOLT": ("off", "tighten", "off", "-"),
    "LEAK_TEST": ("off", "off", "steam", "-"), "AWAIT_SIGNOFF": ("off", "off", "off", "-"),
    "CLOSED": ("off", "off", "off", "closed"), "HOLD": ("off", "off", "off", "-"),
    "ESD_SAFE": ("off", "off", "off", "-")}
# keep the tool and head channels distinct (BOLT drives the tool, not the head)
OUTPUT["BOLT"] = ("tighten", "off", "off", "-")
COMBOS = [dict(zip(pv.INPUTS, v)) for v in itertools.product([False, True], repeat=len(pv.INPUTS))]


def reachable(N):
    start = ("CLOSED", N, N, True, "IDLE")
    seen, stack = {start}, [start]
    succ = {}
    while stack:
        s = stack.pop()
        row = [pv.step(s, i, N, pv.ALL_INTERLOCKS) for i in COMBOS]
        succ[s] = row
        for x in row:
            if x not in seen:
                seen.add(x)
                stack.append(x)
    return seen, succ


def moore_classes(seen, succ):
    """Moore's partition refinement: start from blocks of equal output, split until every
    state in a block goes, under each of the 512 input vectors, to the same block."""
    block = {s: OUTPUT[s[0]] for s in seen}
    ids = {v: k for k, v in enumerate(sorted(set(block.values())))}
    cls = {s: ids[block[s]] for s in seen}
    while True:
        sig = {s: (cls[s], tuple(cls[x] for x in succ[s])) for s in seen}
        ids = {v: k for k, v in enumerate(sorted(set(sig.values())))}
        new = {s: ids[sig[s]] for s in seen}
        if len(set(new.values())) == len(set(cls.values())):
            return new
        cls = new


counts = {}
for N in range(1, 25):
    seen, succ = reachable(N)
    per = defaultdict(int)
    for s in seen:
        per[s[0]] += 1
    counts[N] = {"total": len(seen), "per_mode": dict(per)}
Ns = np.array(list(counts))
tot = np.array([counts[n]["total"] for n in Ns])
a, b = np.polyfit(Ns, tot, 1)
per_mode_fit = {}
for m in pv.STATES:
    y = np.array([counts[n]["per_mode"].get(m, 0) for n in Ns])
    sl, ic = np.polyfit(Ns, y, 1)
    per_mode_fit[m] = {"slope": int(round(sl)), "intercept": int(round(ic)),
                       "exact": bool(np.all(np.round(sl) * Ns + np.round(ic) == y))}
assert per_mode_fit and all(v["exact"] for v in per_mode_fit.values()), per_mode_fit
lin_exact = bool(np.all(np.round(a) * Ns + np.round(b) == tot))

# in every reachable state at most one counter is strictly between 0 and N (why |S| is linear in N)
one_free = all(not (0 < s[1] < N and 0 < s[2] < N) for N in (4, 12, 24) for s in reachable(N)[0])
# full verification at the real flange sizes (the paper's tables use 4, 8 and 12 bolts)
real = {}
for N in (32, 48):
    full = pv.explore(N, pv.ALL_INTERLOCKS)
    asis = pv.explore(N, pv.ALL_INTERLOCKS, recovery=False)
    real[str(N)] = {"states": full["states"], "transitions": full["transitions"],
                    "violations": full["violations"], "deadlocked": full["deadlocked_states"],
                    "as_specified_states": asis["states"], "as_specified_deadlocked": asis["deadlocked_states"],
                    "as_specified_violations": asis["violations"]}
print("R3 real sizes:", real, "| one counter free:", one_free)
seen12, succ12 = reachable(12)
cls = moore_classes(seen12, succ12)
mode_of_class = defaultdict(set)
for s, c in cls.items():
    mode_of_class[c].add(s[0])
merged = sorted({tuple(sorted(v)) for v in mode_of_class.values() if len(v) > 1})
# coarsest test: could two MODES be merged at all? (any state of mode A equivalent to any of B)
OUT["R3_state_machine"] = {
    "modes": len(pv.STATES), "inputs": len(pv.INPUTS), "input_vectors": len(COMBOS),
    "reachable_states_by_N": {int(n): counts[n]["total"] for n in Ns},
    "closed_form_total": {"slope": int(round(a)), "intercept": int(round(b)), "exact_for_N_1_to_24": lin_exact},
    "per_mode_closed_form": per_mode_fit,
    "N12_states": len(seen12), "N12_transitions": len(seen12) * len(COMBOS),
    "moore_classes_N12": len(set(cls.values())),
    "modes_sharing_an_equivalence_class": merged,
    "outputs": {m: list(v) for m, v in OUTPUT.items()},
    "at_most_one_counter_free": one_free, "real_flange_sizes": real,
}
print("R3 states: |S|(N) = %d N + %d (exact N=1..24: %s); N=12: %d states, %d Moore classes; "
      "mode merges: %s" % (round(a), round(b), lin_exact, len(seen12), len(set(cls.values())),
                           merged or "none"))

# ====================================================================== R4  Monte Carlo
CONF = {"1 head": dict(runners=1), "A 4 heads": dict(runners=4),
        "B 4 heads + 4 channels": dict(runners=4, channels=4)}
KEYS = list(pm.STEP) + ["k_spacing", "d_frac"]


def estimators(x):
    x = np.asarray(x) / 3600.0
    return {"median": float(np.median(x)), "p05": float(np.percentile(x, 5)),
            "p95": float(np.percentile(x, 95)), "p_le_2.5h": float(np.mean(x <= 2.5))}


def run_seed(seed, n=pm.N_MC):
    pm.rng = np.random.default_rng(seed)
    saved = pm.N_MC
    pm.N_MC = n
    s = pm.sample()
    pm.N_MC = saved
    return s, {c: pm.cycle(s, **kw)["bolting_total"] for c, kw in CONF.items()}


def lhs_sample(seed, n=pm.N_MC):
    from scipy.stats import qmc
    u = qmc.LatinHypercube(d=len(KEYS), seed=seed).random(n)
    s = {}
    for j, k in enumerate(KEYS):
        lo, hi = pm.STEP[k] if k in pm.STEP else (pm.K_SPACING if k == "k_spacing" else (0.0, 1.0))
        if k == "check_passes":
            s[k] = np.minimum(lo + np.floor(u[:, j] * (hi - lo + 1)), hi)
        else:
            s[k] = lo + u[:, j] * (hi - lo)
    return s


base_s, base = run_seed(pm.SEED)
# reproduction check against the published results
repro = {c: round(estimators(base[c])["median"], 2) for c in CONF}
pub = {"1 head": R0["cycle"]["1 head, parallel flanges"]["bolting_total"]["median"],
       "A 4 heads": R0["optimisation"]["A 4 heads, single carousel"]["bolting_total"]["median"],
       "B 4 heads + 4 channels": R0["optimisation"]["B + 4 transfer channels"]["bolting_total"]["median"]}
assert repro == pub, (repro, pub)

rng_b = np.random.default_rng(7)
B = 2000
boot = {}
for c, x in base.items():
    xs = x / 3600.0
    n = len(xs)
    med, p95, pr = [], [], []
    for _ in range(B):
        y = xs[rng_b.integers(0, n, n)]
        med.append(np.median(y)); p95.append(np.percentile(y, 95)); pr.append(np.mean(y <= 2.5))
    e = estimators(x)
    p = e["p_le_2.5h"]
    boot[c] = {"median": e["median"], "median_ci95": [float(np.percentile(med, 2.5)), float(np.percentile(med, 97.5))],
               "p95": e["p95"], "p95_ci95": [float(np.percentile(p95, 2.5)), float(np.percentile(p95, 97.5))],
               "p_le_2.5h": p, "p_ci95": [float(np.percentile(pr, 2.5)), float(np.percentile(pr, 97.5))],
               "p_mcse_binomial": math.sqrt(p * (1 - p) / n)}

# running estimates (Fig. A.1) on the baseline sample
grid = np.unique(np.round(np.logspace(2, math.log10(pm.N_MC), 40)).astype(int))
running = {c: {"n": grid.tolist(),
               "median": [float(np.median(base[c][:k] / 3600)) for k in grid],
               "p95": [float(np.percentile(base[c][:k] / 3600, 95)) for k in grid],
               "p_le_2.5h": [float(np.mean(base[c][:k] <= 9000)) for k in grid]} for c in CONF}

# 20 independent seeds and LHS
seeds = [pm.SEED + 1000 + i for i in range(20)]
rep = {c: defaultdict(list) for c in CONF}
rank_hold = []
for sd in seeds:
    _, res = run_seed(sd)
    for c in CONF:
        for k, v in estimators(res[c]).items():
            rep[c][k].append(v)
    rank_hold.append(float(np.mean((res["1 head"] > res["A 4 heads"]) & (res["A 4 heads"] > res["B 4 heads + 4 channels"]))))
seed_summary = {c: {k: {"mean": float(np.mean(v)), "sd": float(np.std(v, ddof=1)),
                        "min": float(np.min(v)), "max": float(np.max(v))} for k, v in rep[c].items()} for c in CONF}
lhs = {}
for j, sd in enumerate((101, 202, 303)):
    s = lhs_sample(sd)
    for c, kw in CONF.items():
        lhs.setdefault(c, defaultdict(list))
        for k, v in estimators(pm.cycle(s, **kw)["bolting_total"]).items():
            lhs[c][k].append(v)
lhs = {c: {k: [float(min(v)), float(max(v))] for k, v in d.items()} for c, d in lhs.items()}

# sample size needed for a given precision of P(T <= 2.5 h) (worst case p = 0.5 and actual p)
need = {c: {"n_for_mcse_0.005": int(math.ceil(boot[c]["p_le_2.5h"] * (1 - boot[c]["p_le_2.5h"]) / 0.005 ** 2))}
        for c in CONF}

OUT["R4_monte_carlo"] = {
    "random_variables": len(KEYS), "variables": KEYS, "n": pm.N_MC, "seed": pm.SEED,
    "generator": "NumPy PCG64 (default_rng)", "bootstrap_resamples": B,
    "reproduces_published_medians": True, "bootstrap": boot, "running": running,
    "seed_replicates": {"n_seeds": len(seeds), "summary": seed_summary,
                        "ranking_holds_fraction_min": float(min(rank_hold))},
    "lhs_range_over_3_designs": lhs, "sample_size_needed": need,
    "evaluations_per_sample": "every sample evaluated for every configuration (common random numbers)"}
for c in CONF:
    print("R4 %-24s median %.3f h [%.3f, %.3f]  P(<=2.5h) %.4f [%.4f, %.4f]  seed SD median %.4f h"
          % (c, boot[c]["median"], *boot[c]["median_ci95"], boot[c]["p_le_2.5h"], *boot[c]["p_ci95"],
             seed_summary[c]["median"]["sd"]))

# ====================================================================== R5  Eqs (9)-(12)
# (9) nut factor from friction, after Motosh: K = P/(2 pi d) + mu_t d2/(2 d cos 30) + mu_b Db/(2 d)
# heavy hex nut: bearing outer ~ across flats s = 1.5 d (+3 mm), hole ~ 1.07 d -> Db = (s + dh)/2
k_of_mu = {}
for d in (36, 48, 64):
    P = pm.PITCH[d]
    d2 = d - 0.649519 * P
    Db = ((1.5 * d + 3.2) + 1.07 * d) / 2.0
    k_of_mu[str(d)] = {}
    for mu in (0.10, 0.12, 0.14, 0.16):
        K = P / (2 * math.pi * d) + mu * d2 / (2 * d * math.cos(math.radians(30))) + mu * Db / (2 * d)
        k_of_mu[str(d)]["%.2f" % mu] = round(K, 4)
    # friction coefficient implied by K = 0.16 and K = 0.20
    lin = (d2 / (2 * d * math.cos(math.radians(30))) + Db / (2 * d))
    k_of_mu[str(d)]["mu_for_K0.16"] = round((0.16 - P / (2 * math.pi * d)) / lin, 3)
    k_of_mu[str(d)]["mu_for_K0.20"] = round((0.20 - P / (2 * math.pi * d)) / lin, 3)
# (10) ISO 724: d2 = d - 0.649519 P, d3 = d - 1.226869 P  ->  (d2 + d3)/2 = d - 0.938194 P
coef = (0.649519 + 1.226869) / 2
# (11) first-order CV vs the sampled model
grid_cmp = []
for g in R0["preload"]["torque_control_grid"]:
    approx = math.sqrt((g["tool_pm"] / math.sqrt(3)) ** 2 + g["cv_K"] ** 2)
    grid_cmp.append({"cv_K": g["cv_K"], "tool_pm": g["tool_pm"], "sampled": g["preload_cv"],
                     "first_order": round(approx, 4),
                     "rel_err": round((approx - g["preload_cv"]) / g["preload_cv"], 4)})
# second-order term for 1/K with K normal: CV(1/K) ~ CV_K (1 + CV_K^2)  (Taylor to 3rd order)
OUT["R5_equations"] = {
    "eq9_K_from_friction": k_of_mu,
    "eq10_stress_area_coefficient": round(coef, 6),
    "eq11_first_order_vs_sampled": grid_cmp,
    "eq11_max_abs_rel_err": max(abs(x["rel_err"]) for x in grid_cmp),
    "eq11_max_abs_rel_err_cvK_le_0.10": max(abs(x["rel_err"]) for x in grid_cmp if x["cv_K"] <= 0.10)}
print("R5 K(mu) M48:", k_of_mu["48"], "| A_s coef %.6f | Eq.11 max rel err %.3f (CV_K<=0.10: %.3f)"
      % (coef, OUT["R5_equations"]["eq11_max_abs_rel_err"], OUT["R5_equations"]["eq11_max_abs_rel_err_cvK_le_0.10"]))

json.dump(OUT, io.open(os.path.join(HERE, "revision_results.json"), "w", encoding="utf-8"), indent=1)
print("saved jms/revision_results.json")
