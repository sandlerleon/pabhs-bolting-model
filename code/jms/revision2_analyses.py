# -*- coding: utf-8 -*-
"""Second-round analyses for the Journal of Manufacturing Systems version.

  G1  configuration framework: the cycle time decomposed into tool work, travel, fastener
      transfer and supporting operations; bottleneck migration with tool heads r and transfer
      channels c; analytic surrogate; 35 synthetic flange configurations (N = 16..64)
  G2  per-flange resource allocation: minimum normalised equipment cost subject to
      P(T_bolting <= 2.5 h) >= 0.95, heads and channels chosen independently for each flange
  G3  discrete-event simulation: individual retry and operator events, per-bolt time variation,
      head synchronisation, transfer-channel contention and a shared-air limit, against the
      expected-delay model of Eqs. (5)-(8)
  G4  elastic interaction between bolts: nearest-neighbour interaction model benchmarked against
      the published M72 ring-flange FE study (Braithwaite & Mehmanparast 2019); sequential versus
      simultaneous tightening, two-pass and optimised sequences on the 48-bolt head
  G5  preload: lognormal and truncated nut factor; external benchmark on measured torque and
      preload (Farias et al. dataset; Ferreira et al. 2024): held-out prediction of preload,
      empirical nut-factor scatter fed into the preload model
  G6  empirically informed time variability (West & Deuse screw-driving dataset): ranking of
      architectures under assumed, correlated and empirical variability models
  G7  consistency figures: complete operation of B, automation coverage of B, head moment
  G8  controller v2 (plc_verify2.py): state counts per mode, Moore classes

    python jms/revision2_analyses.py     (~10 min)
"""
import csv
import io
import itertools
import json
import math
import os
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
os.chdir(ROOT)
import pabhs_model as pm          # noqa: E402
import plc_verify2 as pv2         # noqa: E402

OUT = {}
H = 3600.0
pm.rng = np.random.default_rng(pm.SEED)
S = pm.sample()                                   # the published baseline sample
assert round(float(np.median(pm.cycle(S, runners=4, channels=4)["bolting_total"])) / H, 2) == 1.82
NM = pm.N_MC
FL = pm.FLANGES
TS = S["t_atmos"] + 2 * S["t_head"] + S["t_gasket"] + S["t_leak"]    # supporting operations


def med_h(x):
    return round(float(np.median(x)) / H, 3)


# ====================================================================== G1 framework
def components(f, s, r, c, star_passes=3, pattern="legacy"):
    """Open + close time of one flange split into tool work (station work incl. expected
    retry/review delays), travel and transfer; identical in sum to pm.flange_times."""
    n = f["n"]
    d_lo, d_hi = f["d_mm"]
    d = d_lo + s["d_frac"] * (d_hi - d_lo)
    D = n * s["k_spacing"] * d / 1000.0 / math.pi
    p = np.interp(d, sorted(pm.PITCH), [pm.PITCH[k] for k in sorted(pm.PITCH)])
    t_spin = pm.ENGAGE_LEN * d / p / s["rpm_spin"] * 60.0
    star = pm.legacy_star(n) if pattern == "legacy" else (
        pm.optimised_star(n, r) if pattern == "optimised" else pm.circular(n))
    circ = pm.circular(n)
    work = n // r
    out = {"work": 0.0, "delay": 0.0, "travel": 0.0}

    def add(seq, t_tool, npass):
        du, mv = pm.travel_m(seq, n, 1.0, r)
        out["work"] = out["work"] + npass * work * (s["t_align"] + s["t_engage"] + t_tool + s["t_release"] + s["t_verify"])
        out["delay"] = out["delay"] + npass * work * ((1 - (1 - s["p_retry"]) ** r) * (s["t_engage"] + t_tool)
                                                      + (1 - (1 - s["p_operator"]) ** r) * s["t_operator"])
        out["travel"] = out["travel"] + npass * (du * D / s["v_carriage"] + mv * s["t_move"])
    add(star, s["t_breakout"], pm.LOOSEN_STAR_PASSES)
    add(circ, t_spin, 1)
    add(circ, t_spin, 1)
    add(star, s["t_torque"], star_passes)
    add(circ, s["t_torque"], s["check_passes"])
    out["transfer"] = 2 * n * s["t_transfer"] / c
    out["total"] = out["work"] + out["delay"] + out["travel"] + out["transfer"]
    return out


# consistency with the published model
for name, f in FL.items():
    for r, c in ((1, 1), (4, 1), (4, 4)):
        o, cl, _, _ = pm.flange_times(f, S, runners=r, channels=c)
        assert np.allclose(components(f, S, r, c)["total"], o + cl)

CASE = {"1 head": (1, 1, 3), "2 heads": (2, 1, 3), "A 4 heads, 1 channel": (4, 1, 3),
        "B 4 heads, 4 channels": (4, 4, 3), "C B + 2 star passes": (4, 4, 2)}
g1_case = {}
for cname, (r, c, sp) in CASE.items():
    comp = components(FL["bottom head"], S, r, c, sp)
    tot = comp["total"] + TS
    g1_case[cname] = {
        "bottom_bolting_h": med_h(comp["total"]),
        "share_of_complete": {k: round(float(np.median(v / tot)), 3) for k, v in
                              (("tool work", comp["work"] + comp["delay"]), ("travel", comp["travel"]),
                               ("transfer", comp["transfer"]), ("supporting", TS))},
        "share_of_bolting": {k: round(float(np.median(v / comp["total"])), 3) for k, v in
                             (("tool work", comp["work"] + comp["delay"]), ("travel", comp["travel"]),
                              ("transfer", comp["transfer"]))}}
    sh = g1_case[cname]["share_of_complete"]
    g1_case[cname]["dominant"] = max(sh, key=sh.get)

# regime boundaries from the surrogate (median inputs): transfer overtakes tool work when
# 2 N tau_c / c > (N / r) sum(tau_pass)  ->  r / c > sum(tau_pass) / (2 tau_c)
bot = FL["bottom head"]
smed = {k: np.array([float(np.median(v))]) for k, v in S.items()}
smed["check_passes"] = np.array([2.0])
cm1 = components(bot, smed, 1, 1)
tau_pass_sum = float((cm1["work"] + cm1["delay"])[0]) / bot["n"]      # tool-work seconds per bolt, all passes
tau_c = float(smed["t_transfer"][0])
ratio_transfer = tau_pass_sum / (2 * tau_c)

SYN = []
for N in (16, 24, 32, 48, 64):
    f = {"n": N, "d_mm": (48, 64)}
    base = components(f, S, 1, 1)["total"]
    base_sur = float(components(f, smed, 1, 1)["total"][0])
    for r in (1, 2, 4, 8):
        for c in sorted({1, r}):
            comp = components(f, S, r, c)
            sur = components(f, smed, r, c)
            tot = comp["total"] + TS
            shares = {k: float(np.median(v / tot)) for k, v in
                      (("tool work", comp["work"] + comp["delay"]), ("travel", comp["travel"]),
                       ("transfer", comp["transfer"]), ("supporting", TS))}
            SYN.append({"N": N, "r": r, "c": c, "bolting_median_h": med_h(comp["total"]),
                        "surrogate_h": round(float(sur["total"][0]) / H, 3),
                        "surrogate_rel_err": round(float(sur["total"][0]) / float(np.median(comp["total"])) - 1, 3),
                        "speedup_vs_1head": round(float(np.median(base)) / float(np.median(comp["total"])), 2),
                        "speedup_surrogate": round(base_sur / float(sur["total"][0]), 2),
                        "shares_complete": {k: round(v, 3) for k, v in shares.items()},
                        "dominant": max(shares, key=shares.get),
                        "travel_share_bolting": round(float(np.median(comp["travel"] / comp["total"])), 3),
                        "transfer_share_bolting": round(float(np.median(comp["transfer"] / comp["total"])), 3),
                        "regime": "supporting-bound" if float(np.median(comp["total"])) < float(np.median(TS)) else
                                  ("bolting-bound, transfer >= 25 %" if float(np.median(comp["transfer"] / comp["total"])) >= 0.25
                                   else "bolting-bound, tool work")})
superlinear = [x for x in SYN if x["r"] > 1 and x["speedup_vs_1head"] > x["r"]]
OUT["G1_framework"] = {
    "case_bottom_head": g1_case, "tool_work_s_per_bolt_median": round(tau_pass_sum, 1),
    "tau_transfer_median_s": round(tau_c, 1), "transfer_overtakes_tool_work_when_r_over_c_exceeds": round(ratio_transfer, 2),
    "supporting_ops_median_h": med_h(TS), "synthetic": SYN, "n_synthetic": len(SYN),
    "surrogate_max_abs_rel_err": max(abs(x["surrogate_rel_err"]) for x in SYN),
    "superlinear_cases": len(superlinear), "superlinear_max": max((x["speedup_vs_1head"] / x["r"] for x in superlinear), default=None),
    "regime_counts": {k: sum(1 for x in SYN if x["regime"] == k) for k in
                      ("bolting-bound, tool work", "bolting-bound, transfer >= 25 %", "supporting-bound")}}
for cname, v in g1_case.items():
    v["regime"] = "supporting-bound" if v["bottom_bolting_h"] < OUT["G1_framework"]["supporting_ops_median_h"] else "bolting-bound"
print("G1", {k: (v["bottom_bolting_h"], v["dominant"]) for k, v in g1_case.items()},
      "| r/c threshold %.2f | surrogate err %.3f | superlinear %d" %
      (ratio_transfer, OUT["G1_framework"]["surrogate_max_abs_rel_err"], len(superlinear)))

# ====================================================================== G2 per-flange allocation
CAND = {"bottom head": (1, 2, 3, 4, 6, 8), "top head": (1, 2, 4, 8), "feed inlet": (1, 2, 3, 4, 6)}
SAMPLES = {"baseline": S, "correlated": pm.sample_alt("correlated", pm.SEED + 12)}


def flange_arrays(ss):
    arr = {}
    for fname, rs in CAND.items():
        for r in rs:
            for c in range(1, r + 1):
                o, cl, _, _ = pm.flange_times(FL[fname], ss, runners=r, channels=c)
                arr[(fname, r, c)] = (o, cl)
    return arr


G2 = {}
for sname, ss in SAMPLES.items():
    arr = flange_arrays(ss)
    keys = {f: [k for k in arr if k[0] == f] for f in CAND}
    rows = []
    for kb in keys["bottom head"]:
        for kt in keys["top head"]:
            ob = np.maximum(arr[kb][0], arr[kt][0])
            cb = np.maximum(arr[kb][1], arr[kt][1])
            for ki in keys["feed inlet"]:
                tot = np.maximum(ob, arr[ki][0]) + np.maximum(cb, arr[ki][1])
                rows.append((kb[1:], kt[1:], ki[1:], float(np.mean(tot <= 2.5 * H)), float(np.median(tot)) / H))
    G2[sname] = rows
OPP = lambda r: r in (1, 2, 4, 8)        # keeps opposite-bolt pairing (legacy pattern family)
alloc = {}
for alpha in (0.25, 0.5, 1.0):
    for sname, rows in G2.items():
        for scope in ("pattern-preserving", "all divisors"):
            best = None
            front = []
            for b, t, i, P, md in rows:
                if scope == "pattern-preserving" and not all(OPP(x[0]) for x in (b, t, i)):
                    continue
                cost = sum(x[0] + alpha * x[1] for x in (b, t, i))
                front.append((cost, P, md, b, t, i))
                if P >= 0.95 and (best is None or (cost, -P) < (best[0], -best[1])):
                    best = (cost, P, md, b, t, i)
            uni = [x for x in front if x[3] == (4, 4) and x[4] == (4, 4) and x[5] == (4, 4)][0]
            # Pareto front: maximal P for each cost
            fr = {}
            for cost, P, md, *_ in front:
                fr[cost] = max(fr.get(cost, 0), P)
            pareto, bestP = [], -1
            for cost in sorted(fr):
                if fr[cost] > bestP:
                    pareto.append((cost, round(fr[cost], 4)))
                    bestP = fr[cost]
            alloc["%s|%s|%.2f" % (sname, scope, alpha)] = {
                "min_cost_feasible": {"cost": best[0], "P": round(best[1], 4), "median_h": round(best[2], 3),
                                      "bottom_rc": best[3], "top_rc": best[4], "inlet_rc": best[5]} if best else None,
                "uniform_B": {"cost": uni[0], "P": round(uni[1], 4), "median_h": round(uni[2], 3)},
                "pareto": pareto}
robust = {}
Pc = {(b, t, i): P for b, t, i, P, md in G2["correlated"]}
for alpha in (0.25, 0.5, 1.0):
    for scope in ("pattern-preserving", "all divisors"):
        best = None
        for b, t, i, P, md in G2["baseline"]:
            if scope == "pattern-preserving" and not all(OPP(x[0]) for x in (b, t, i)):
                continue
            Pmin = min(P, Pc[(b, t, i)])
            cost = sum(x[0] + alpha * x[1] for x in (b, t, i))
            if Pmin >= 0.95 and (best is None or (cost, -Pmin) < (best[0], -best[1])):
                best = (cost, Pmin, md, b, t, i)
        robust["%s|%.2f" % (scope, alpha)] = {"cost": best[0], "P_min_of_both": round(best[1], 4), "median_h": round(best[2], 3),
                                              "bottom_rc": best[3], "top_rc": best[4], "inlet_rc": best[5]}
fig_scatter_corr = [(sum(x[0] + 0.5 * x[1] for x in (b, t, i)), round(P, 4)) for b, t, i, P, md in G2["correlated"]
                    if all(OPP(x[0]) for x in (b, t, i))]
# scatter for the figure (baseline, pattern-preserving, alpha = 0.5)
fig_scatter = [(sum(x[0] + 0.5 * x[1] for x in (b, t, i)), round(P, 4)) for b, t, i, P, md in G2["baseline"]
               if all(OPP(x[0]) for x in (b, t, i))]
OUT["G2_allocation"] = {"candidates": {k: list(v) for k, v in CAND.items()}, "n_configurations": len(G2["baseline"]),
                        "results": alloc, "scatter_baseline_pp_alpha0.5": fig_scatter,
                        "scatter_correlated_pp_alpha0.5": fig_scatter_corr, "robust_both_models": robust,
                        "cost_model": "C = sum_f (r_f + alpha c_f), heads cost 1, a transfer channel alpha"}
for k in ("baseline|pattern-preserving|0.50", "correlated|pattern-preserving|0.50", "baseline|all divisors|0.50"):
    print("G2", k, alloc[k]["min_cost_feasible"], "uniform B", alloc[k]["uniform_B"])

# ====================================================================== G3 discrete-event simulation
NS = 5000
IDX = np.arange(NS)
RNG = np.random.default_rng(pm.SEED + 300)


def sub(ss, idx):
    return {k: np.asarray(v)[idx] for k, v in ss.items()}


def lognorm_sampler(cv):
    sg = math.sqrt(math.log(1 + cv * cv))
    return lambda shape: RNG.lognormal(-sg * sg / 2, sg, shape)


def empirical_sampler(x):
    x = np.asarray(x, float) / np.mean(x)
    return lambda shape: x[RNG.integers(0, len(x), shape)]


def des_flange(f, s, r, c, mult, star_passes=3, k_air=None):
    n = f["n"]
    m = n // r
    d = f["d_mm"][0] + s["d_frac"] * (f["d_mm"][1] - f["d_mm"][0])
    D = n * s["k_spacing"] * d / 1000.0 / math.pi
    p = np.interp(d, sorted(pm.PITCH), [pm.PITCH[k] for k in sorted(pm.PITCH)])
    t_spin = pm.ENGAGE_LEN * d / p / s["rpm_spin"] * 60.0
    air = max(1.0, r / k_air) if k_air else 1.0
    star, circ = pm.legacy_star(n), pm.circular(n)
    ns = len(s["t_align"])
    col = lambda v: np.asarray(v)[:, None, None]

    def pass_time(seq, t_tool):
        du, mv = pm.travel_m(seq, n, 1.0, r)
        tool = col(t_tool) * air
        base = col(s["t_align"]) + col(s["t_engage"]) + col(s["t_release"]) + col(s["t_verify"])
        t = (base + tool) * mult((ns, m, r))
        t = t + (RNG.random((ns, m, r)) < col(s["p_retry"])) * (col(s["t_engage"]) + tool) * mult((ns, m, r))
        t = t + (RNG.random((ns, m, r)) < col(s["p_operator"])) * col(s["t_operator"]) * mult((ns, m, r))
        return t.max(axis=2).sum(axis=1) + du * D / s["v_carriage"] + mv * s["t_move"]

    def transfer():
        jobs = s["t_transfer"][:, None] * mult((ns, n))
        pad = (-n) % c
        if pad:
            jobs = np.concatenate([jobs, np.zeros((ns, pad))], axis=1)
        return jobs.reshape(ns, -1, c).sum(axis=1).max(axis=1)          # c channels, round robin
    t_open = pm.LOOSEN_STAR_PASSES * pass_time(star, s["t_breakout"]) + pass_time(circ, t_spin) + transfer()
    t_close = transfer() + pass_time(circ, t_spin)
    for _ in range(star_passes):
        t_close = t_close + pass_time(star, s["t_torque"])
    for k in range(3):
        t_close = t_close + (s["check_passes"] > k) * pass_time(circ, s["t_torque"])
    return t_open, t_close


def des_drum(s, r, c, mult, **kw):
    o, cl = zip(*[des_flange(f, s, r, c, mult, **kw) for f in FL.values()])
    return np.max(o, axis=0) + np.max(cl, axis=0)


def analytic_drum(s, r, c):
    return pm.cycle(s, runners=r, channels=c)["bolting_total"]


CFG = {"1 head": (1, 1), "2 heads": (2, 1), "A": (4, 1), "B": (4, 4)}
Sb = sub(S, IDX)
s_nom = {k: np.full(NS, float(np.median(v))) for k, v in S.items()}
s_nom["check_passes"] = np.full(NS, 2.0)

# West & Deuse operation times -> empirical multipliers (each scenario normalised by its control median)
ops = list(csv.DictReader(open(os.path.join(ROOT, "benchmarks", "screw_driving_ops.csv"))))
by = defaultdict(list)
for o_ in ops:
    by[(o_["scenario"], o_["class"])].append(float(o_["total_time_s"]))
X_normal, X_all = [], []
for (sc, cl), v in by.items():
    ctrl = np.median(by[(sc, "001_control-group")])
    X_all += list(np.array(v) / ctrl)
    if cl == "001_control-group":
        X_normal += list(np.array(v) / ctrl)
X_normal, X_all = np.array(X_normal), np.array(X_all)
emp = {"normal_n": len(X_normal), "normal_cv": round(float(X_normal.std() / X_normal.mean()), 3),
       "normal_p95_over_median": round(float(np.percentile(X_normal, 95) / np.median(X_normal)), 3),
       "all_n": len(X_all), "all_cv": round(float(X_all.std() / X_all.mean()), 3),
       "all_p95_over_median": round(float(np.percentile(X_all, 95) / np.median(X_all)), 3),
       "all_max_over_median": round(float(X_all.max() / np.median(X_all)), 2),
       "per_scenario_control_cv": {sc: round(float(np.std(by[(sc, "001_control-group")]) / np.mean(by[(sc, "001_control-group")])), 3)
                                   for sc in ("s01", "s02", "s04")},
       "hist_normal": np.histogram(X_normal / X_normal.mean(), bins=40, range=(0, 2.5))[0].tolist(),
       "hist_all": np.histogram(X_all / X_all.mean(), bins=40, range=(0, 2.5))[0].tolist()}

MODELS = {"M0 expected-delay model (Eqs. 5-8)": None,
          "M1 events, assumed variation (lognormal, CV 0.15)": (Sb, lognorm_sampler(0.15)),
          "M2 events, correlated inputs": (sub(SAMPLES["correlated"], IDX), lognorm_sampler(0.15)),
          "M3a events, empirical variation (normal operation)": (Sb, empirical_sampler(X_normal)),
          "M3b events, empirical variation (incl. induced anomalies)": (Sb, empirical_sampler(X_all))}
G3 = {}
for mname, spec in MODELS.items():
    res = {}
    for cname, (r, c) in CFG.items():
        T = analytic_drum(Sb, r, c) if spec is None else des_drum(spec[0], r, c, spec[1])
        res[cname] = T
    order = (res["1 head"] > res["2 heads"]) & (res["2 heads"] > res["A"]) & (res["A"] > res["B"])
    G3[mname] = {k: {"median_h": med_h(v), "p95_h": round(float(np.percentile(v, 95)) / H, 3),
                     "p_le_2.5h": round(float(np.mean(v <= 2.5 * H)), 4)} for k, v in res.items()}
    G3[mname]["ranking_holds_fraction"] = round(float(order.mean()), 4)
    G3[mname]["median_order_holds"] = bool(np.median(res["1 head"]) > np.median(res["2 heads"]) > np.median(res["A"]) > np.median(res["B"]))
    G3[mname]["P_B_faster_than_A"] = round(float(np.mean(res["B"] < res["A"])), 4)
    G3[mname]["P_A_faster_than_2heads"] = round(float(np.mean(res["A"] < res["2 heads"])), 4)
    G3[mname]["cdf_B_h"] = np.percentile(res["B"] / H, np.arange(1, 100)).round(4).tolist()
    G3[mname]["cdf_A_h"] = np.percentile(res["A"] / H, np.arange(1, 100)).round(4).tolist()
    if spec is not None:
        G3[mname]["B_ratio_to_expected_delay_median"] = round(float(np.median(res["B"])) / float(np.median(analytic_drum(spec[0], 4, 4))), 3)
# operational variability alone: every parameter at its median, 5,000 simulated cycles
nomB = des_drum(s_nom, 4, 4, lognorm_sampler(0.15))
nomA = des_drum(s_nom, 4, 1, lognorm_sampler(0.15))
nomB_emp = des_drum(s_nom, 4, 4, empirical_sampler(X_all))
air = {k: med_h(des_drum(Sb, 4, c, lognorm_sampler(0.15), k_air=2)) for k, c in (("A", 1), ("B", 4))}
airP = round(float(np.mean(des_drum(Sb, 4, 4, lognorm_sampler(0.15), k_air=2) <= 2.5 * H)), 4)
OUT["G3_des"] = {"n_samples": NS, "models": G3, "empirical_multipliers": emp,
                 "nominal_parameters_B": {"median_h": med_h(nomB), "p95_h": round(float(np.percentile(nomB, 95)) / H, 3),
                                          "cv": round(float(nomB.std() / nomB.mean()), 4),
                                          "p_le_2.5h": round(float(np.mean(nomB <= 2.5 * H)), 4)},
                 "nominal_parameters_B_empirical_anomaly": {"median_h": med_h(nomB_emp), "p95_h": round(float(np.percentile(nomB_emp, 95)) / H, 3),
                                                            "cv": round(float(nomB_emp.std() / nomB_emp.mean()), 4)},
                 "nominal_parameters_A": {"median_h": med_h(nomA), "cv": round(float(nomA.std() / nomA.mean()), 4)},
                 "shared_air_two_tools_median_h": air, "shared_air_two_tools_B_p_le_2.5h": airP}
for mname, v in G3.items():
    print("G3 %-58s B %.3f h P %.4f | A %.3f | 1h %.3f | ranking %.4f" % (
        mname, v["B"]["median_h"], v["B"]["p_le_2.5h"], v["A"]["median_h"], v["1 head"]["median_h"], v["ranking_holds_fraction"]))
print("G3 nominal B", OUT["G3_des"]["nominal_parameters_B"], "| air", air, airP, "| emp", {k: emp[k] for k in emp if not k.startswith("hist")})


# ---- G2 repeated with individual events simulated (M1): per-flange allocation under the DES
arrD = {}
for fname, rs in CAND.items():
    for r in rs:
        for c in range(1, r + 1):
            arrD[(fname, r, c)] = des_flange(FL[fname], Sb, r, c, lognorm_sampler(0.15))
keysD = {f: [k for k in arrD if k[0] == f] for f in CAND}
bestD, rowsD = None, {}
for kb in keysD["bottom head"]:
    for kt in keysD["top head"]:
        ob = np.maximum(arrD[kb][0], arrD[kt][0]); cb = np.maximum(arrD[kb][1], arrD[kt][1])
        for ki in keysD["feed inlet"]:
            tot = np.maximum(ob, arrD[ki][0]) + np.maximum(cb, arrD[ki][1])
            P = float(np.mean(tot <= 2.5 * H))
            rowsD[(kb[1:], kt[1:], ki[1:])] = (P, float(np.median(tot)) / H)
            cost = sum(x[0] + 0.5 * x[1] for x in (kb[1:], kt[1:], ki[1:]))
            if all(OPP(x[0]) for x in (kb[1:], kt[1:], ki[1:])) and P >= 0.95 and (bestD is None or (cost, -P) < (bestD[0], -bestD[1])):
                bestD = (cost, P, float(np.median(tot)) / H, kb[1:], kt[1:], ki[1:])
chk = {"uniform B": ((4, 4), (4, 4), (4, 4)),
       "analytic optimum": tuple(tuple(x) for x in (alloc["baseline|pattern-preserving|0.50"]["min_cost_feasible"][k] for k in ("bottom_rc", "top_rc", "inlet_rc"))),
       "robust optimum": tuple(tuple(x) for x in (robust["pattern-preserving|0.50"][k] for k in ("bottom_rc", "top_rc", "inlet_rc")))}
OUT["G2_allocation"]["des_M1"] = {
    "min_cost_feasible_alpha0.5": {"cost": bestD[0], "P": round(bestD[1], 4), "median_h": round(bestD[2], 3),
                                   "bottom_rc": bestD[3], "top_rc": bestD[4], "inlet_rc": bestD[5]} if bestD else None,
    "checked": {k: {"rc": v, "P": round(rowsD[v][0], 4), "median_h": round(rowsD[v][1], 3)} for k, v in chk.items()}}
print("G2 under DES M1", OUT["G2_allocation"]["des_M1"])

# ---- G2b the event-robust allocation F under every variability model
ALLOC_F = {"bottom head": tuple(bestD[3]), "top head": tuple(bestD[4]), "feed inlet": tuple(bestD[5])}


def drum_alloc(ss, mult, alloc_):
    o, cl = zip(*[des_flange(FL[f], ss, alloc_[f][0], alloc_[f][1], mult) for f in FL])
    return np.max(o, axis=0) + np.max(cl, axis=0)


def drum_alloc_analytic(ss, alloc_):
    o, cl = zip(*[pm.flange_times(FL[f], ss, runners=alloc_[f][0], channels=alloc_[f][1])[:2] for f in FL])
    return np.max(o, axis=0) + np.max(cl, axis=0)


F_eval = {}
for mname, spec in MODELS.items():
    T = drum_alloc_analytic(Sb, ALLOC_F) if spec is None else drum_alloc(spec[0], spec[1], ALLOC_F)
    F_eval[mname] = {"median_h": med_h(T), "p95_h": round(float(np.percentile(T, 95)) / H, 3),
                     "p_le_2.5h": round(float(np.mean(T <= 2.5 * H)), 4)}
Tc = drum_alloc_analytic(SAMPLES["correlated"], ALLOC_F)
F_eval["analytic, correlated inputs"] = {"median_h": med_h(Tc), "p_le_2.5h": round(float(np.mean(Tc <= 2.5 * H)), 4)}
Tfull = drum_alloc_analytic(S, ALLOC_F) + TS
F_eval["complete operation (analytic)"] = {"p05_h": round(float(np.percentile(Tfull, 5)) / H, 2), "median_h": med_h(Tfull),
                                           "p95_h": round(float(np.percentile(Tfull, 95)) / H, 2)}
OUT["G2_allocation"]["allocation_F"] = {"rc": {k: list(v) for k, v in ALLOC_F.items()},
                                        "cost_alpha0.5": bestD[0], "cost_uniform_B": 18.0, "evaluation": F_eval}
print("G2b allocation F", ALLOC_F, F_eval)

# ====================================================================== G4 elastic interaction
def kernel(N, k1, k2=0.0, g=0.0):
    """Preload change of bolt j per unit preload increase of bolt i (negative = loss):
    k1 nearest neighbours, k2 second neighbours, g spread uniformly (flange/gasket-wide)."""
    Kx = np.zeros((N, N))
    for i in range(N):
        for j in range(N):
            if i == j:
                continue
            dd = min((i - j) % N, (j - i) % N)
            Kx[i, j] = (k1 if dd == 1 else k2 if dd == 2 else 0.0) + g / (N - 1)
    return Kx


def tighten(F, stations, level, Kx, Kfac):
    """Torque-controlled pass: every bolt of a station is brought to level/Kfac (its own
    torque-to-preload ratio) if below it; simultaneous bolts end at target together; the
    others change by -sum(Kx[i, j] dF_i)."""
    for st in stations:
        st = np.asarray(st)
        tgt = level / Kfac[:, st]
        dF = np.maximum(tgt - F[:, st], 0.0)
        F = F - dF @ Kx[st, :]
        F[:, st] = np.maximum(F[:, st] + 0.0, tgt)           # tool holds until target is reached
    return F


def stations_for(seq, n, r):
    m = n // r
    seen, out = set(), []
    for b in seq:
        if b % m not in seen:
            seen.add(b % m)
            out.append([b % m + k * m for k in range(r)])
    return out


# --- benchmark: Braithwaite & Mehmanparast (2019), 28-bolt ring flange modelled as four 7-bolt
#     sectors with one bolt per sector tightened simultaneously, single pass at full load
SEQ_B = {"A (tool manufacturer)": [1, 5, 3, 7, 2, 6, 4], "B (literature)": [1, 4, 6, 2, 5, 3, 7],
         "C (clockwise)": [1, 2, 3, 4, 5, 6, 7]}
PUBLISHED = {   # % preload loss by bolt number, as stated in the paper's text (Secs. 4.1-4.2, 5)
    "A (tool manufacturer)": {"by_order": [5, 5, 5, 2.5, 0, 0, 0]},
    "C (clockwise)": {"by_bolt": [5, 2.5, 2.5, 2.5, 2.5, 2.5, 0]}}
Kb = kernel(28, 0.025)
one = np.ones((1, 28))
bench = {}
for sname, seq in SEQ_B.items():
    st = [[b - 1 + 7 * k for k in range(4)] for b in seq]
    F1 = tighten(np.zeros((1, 28)), st, 1.0, Kb, one)
    F2 = tighten(F1.copy(), st, 1.0, Kb, one)
    loss_bolt = [round(100 * (1 - F1[0, b]), 2) for b in range(7)]
    loss_order = [loss_bolt[b - 1] for b in seq]
    bench[sname] = {"loss_by_bolt_pct": loss_bolt, "loss_by_order_pct": loss_order,
                    "after_second_pass_max_loss_pct": round(100 * float(1 - F2[0].min()), 3)}
dev = max(max(abs(a - b) for a, b in zip(bench["A (tool manufacturer)"]["loss_by_order_pct"], PUBLISHED["A (tool manufacturer)"]["by_order"])),
          max(abs(a - b) for a, b in zip(bench["C (clockwise)"]["loss_by_bolt_pct"], PUBLISHED["C (clockwise)"]["by_bolt"])))
bench["max_abs_dev_from_published_pct_points"] = round(dev, 3)
bench["A_equals_B_pattern"] = sorted(bench["A (tool manufacturer)"]["loss_by_order_pct"]) == sorted(bench["B (literature)"]["loss_by_order_pct"])

# --- the 48-bolt head
N = 48
star48, circ48 = pm.legacy_star(N), pm.circular(N)
opt48 = pm.optimised_star(N, 4)
SEQS = {"1 head, legacy star (3 passes)": (stations_for(star48, N, 1), stations_for(circ48, N, 1), (0.3, 0.6, 1.0)),
        "B: 4 heads simultaneous, legacy (3 passes)": (stations_for(star48, N, 4), stations_for(circ48, N, 4), (0.3, 0.6, 1.0)),
        "C: 4 heads, 2 star passes": (stations_for(star48, N, 4), stations_for(circ48, N, 4), (0.5, 1.0)),
        "D: 4 heads, optimised sequence, 2 passes": (stations_for(opt48, N, 4), stations_for(circ48, N, 4), (0.5, 1.0)),
        "1 head, circular only (3 passes)": (stations_for(circ48, N, 1), stations_for(circ48, N, 1), (0.3, 0.6, 1.0))}
KERNELS = {"stiff ring flange (k1 = 0.025, M72 benchmark)": dict(k1=0.025),
           "moderate (k1 = 0.10)": dict(k1=0.10),
           "compliant gasketed (k1 = 0.20, k2 = 0.10)": dict(k1=0.20, k2=0.10),
           "with flange-wide coupling (k1 = 0.10, g = 0.5)": dict(k1=0.10, g=0.5)}
MC_F = 2000
rK = np.random.default_rng(pm.SEED + 400)
sgK = math.sqrt(math.log(1 + 0.10 ** 2))
Kfac = rK.lognormal(-sgK * sgK / 2, sgK, (MC_F, N))          # per-bolt torque-to-preload scatter (CV 0.10)
G4 = {}
for kname, kw in KERNELS.items():
    Kx = kernel(N, **kw)
    row = {}
    for sname, (stars, circs, levels) in SEQS.items():
        res = {}
        for label, KF in (("interaction only", np.ones((1, N))), ("with nut-factor scatter", Kfac)):
            F = np.zeros((KF.shape[0], N))
            for lv in levels:
                F = tighten(F, stars, lv, Kx, KF)
            after_star = F.copy()
            ok_pass = None
            for k in range(1, 6):
                F = tighten(F, circs, 1.0, Kx, KF)
                if label == "interaction only" and ok_pass is None and F.min() >= 0.98:
                    ok_pass = k
                if k == 2:
                    F2 = F.copy()
            res[label] = {"after_star_min": round(float(after_star.min(axis=1).mean()), 4),
                          "after_star_cv": round(float((after_star.std(axis=1) / after_star.mean(axis=1)).mean()), 4),
                          "after_2_checks_min": round(float(F2.min(axis=1).mean()), 4),
                          "after_2_checks_cv": round(float((F2.std(axis=1) / F2.mean(axis=1)).mean()), 4),
                          "after_2_checks_outside_10pct": round(float(np.mean(np.abs(F2 - 1) > 0.10)), 4)}
            if label == "interaction only":
                res[label]["check_passes_to_98pct"] = ok_pass
        row[sname] = res
    G4[kname] = row
# simultaneous versus sequential within a station: max difference of final preload
simdiff = {}
for kname, kw in KERNELS.items():
    Kx = kernel(N, **kw)
    seqF = tighten(np.zeros((1, N)), [[b] for st in stations_for(star48, N, 4) for b in st], 1.0, Kx, np.ones((1, N)))
    simF = tighten(np.zeros((1, N)), stations_for(star48, N, 4), 1.0, Kx, np.ones((1, N)))
    simdiff[kname] = round(float(np.abs(seqF - simF).max()), 4)
cp_cost = {}
for k in (1, 2, 3, 4, 5):
    s2 = dict(S); s2["check_passes"] = np.full(NM, float(k))
    cB_ = pm.cycle(s2, runners=4, channels=4)["bolting_total"]
    cp_cost[str(k)] = {"B_median_h": med_h(cB_), "B_p_le_2.5h": round(float(np.mean(cB_ <= 2.5 * H)), 4)}
OUT["G4_check_pass_cost"] = cp_cost
print("G4 check-pass cost", cp_cost)
OUT["G4_elastic"] = {"benchmark_M72": bench, "published_pattern": PUBLISHED, "flange_48": G4,
                     "sequential_vs_simultaneous_single_pass_max_diff": simdiff, "mc_flanges": MC_F,
                     "nut_factor_cv": 0.10}
print("G4 benchmark", bench)
for kname in KERNELS:
    print("G4", kname, {s_: (v["interaction only"]["after_star_min"], v["interaction only"]["check_passes_to_98pct"],
                             v["with nut-factor scatter"]["after_2_checks_cv"]) for s_, v in G4[kname].items()})
print("G4 seq vs sim", simdiff)

# ====================================================================== G5 preload
rP = np.random.default_rng(pm.SEED + 500)
n5 = 200000
dist_cmp = []
for cv in (0.05, 0.10, 0.15, 0.20):
    e_tool = rP.uniform(-0.02, 0.02, n5)
    sg = math.sqrt(math.log(1 + cv * cv))
    Ks = {"normal": 0.18 * (1 + rP.normal(0, cv, n5)),
          "lognormal": 0.18 * rP.lognormal(-sg * sg / 2, sg, n5)}
    z = rP.normal(0, cv, n5 * 2)
    z = z[np.abs(z) <= 3 * cv][:n5]
    Ks["truncated normal (+/-3 SD)"] = 0.18 * (1 + z)
    row = {"cv_K": cv}
    for nm, Kv in Ks.items():
        Fr = (1 + e_tool[:len(Kv)]) * 0.18 / Kv
        row[nm] = {"preload_cv": round(float(Fr.std() / Fr.mean()), 4),
                   "outside_10pct": round(float(np.mean(np.abs(Fr - 1) > 0.10)), 4),
                   "p_K_le_0": float(np.mean(Kv <= 0))}
    dist_cmp.append(row)
# Farias et al. measured torque and preload (M10 x 1.5, d = 10 mm)
fr = list(csv.DictReader(open(os.path.join(ROOT, "benchmarks", "farias_runs.csv"))))
for x in fr:
    x["K"] = float(x["T_Nm"]) / (float(x["P_kN"]) * 1e3 * 0.010)
    x["cell"] = (x["mu_nominal"], x["V_rad_s"], x["ktl_nut"], x["plate_HV"])
Kall = np.array([x["K"] for x in fr])
cells = defaultdict(list)
for x in fr:
    cells[x["cell"]].append(x)
rep_cv = [np.std([y["K"] for y in v], ddof=1) / np.mean([y["K"] for y in v]) for v in cells.values()]
within_mu = {mu: np.array([x["K"] for x in fr if x["mu_nominal"] == mu]) for mu in ("0.1", "0.2")}
# normality of log K vs K within a friction class (Shapiro-Wilk, centred by cell means)
from scipy import stats   # noqa: E402
resid_log = np.array([math.log(x["K"]) - np.mean([math.log(y["K"]) for y in cells[x["cell"]]]) for x in fr])
resid_lin = np.array([x["K"] / np.mean([y["K"] for y in cells[x["cell"]]]) - 1 for x in fr])
# held-out prediction: calibrate on replicates 1-2, predict replicate 3 from its torque
cal = [x for x in fr if x["replicate"] != "3"]
tst = [x for x in fr if x["replicate"] == "3"]
pred = {}
for level, keyf in (("cell (all four factors known)", lambda x: x["cell"]), ("friction class only", lambda x: x["mu_nominal"])):
    grp = defaultdict(list)
    for x in cal:
        grp[keyf(x)].append(math.log(x["K"]))
    mu_g = {k: np.mean(v) for k, v in grp.items()}
    res_ = [lv - mu_g[k] for k, v in grp.items() for lv in v]
    dof = len(res_) - len(grp)
    sw = math.sqrt(sum(e * e for e in res_) / dof)
    nper = np.mean([len(v) for v in grp.values()])
    sp = sw * math.sqrt(1 + 1 / nper)
    tq = stats.t.ppf(0.95, dof)
    P_meas = np.array([float(x["P_kN"]) for x in tst])
    P_hat = np.array([float(x["T_Nm"]) / (math.exp(mu_g[keyf(x)]) * 1e3 * 0.010) for x in tst])
    lo, hi = P_hat * math.exp(-tq * sp), P_hat * math.exp(tq * sp)
    pred[level] = {"n_test": len(tst), "MAE_kN": round(float(np.mean(np.abs(P_hat - P_meas))), 2),
                   "RMSE_kN": round(float(np.sqrt(np.mean((P_hat - P_meas) ** 2))), 2),
                   "MAPE_pct": round(float(100 * np.mean(np.abs(P_hat / P_meas - 1))), 1),
                   "PI90_coverage": round(float(np.mean((P_meas >= lo) & (P_meas <= hi))), 3),
                   "PI90_halfwidth_pct": round(100 * (math.exp(tq * sp) - 1), 1),
                   "sigma_log": round(sw, 4),
                   "points": [[round(a, 2), round(b, 2), round(l_, 2), round(h_, 2)] for a, b, l_, h_ in zip(P_meas, P_hat, lo, hi)]}


def tc_model(Kn, cv_theta=0.03, n=200000):
    """Torque control (+/-2 % tool) and torque-angle correction with an empirical nut-factor
    distribution Kn (normalised to mean 1), resampled."""
    Kd = Kn[rP.integers(0, len(Kn), n)]
    F = (1 + rP.uniform(-0.02, 0.02, n)) / Kd
    F = F / F.mean()
    Fh = F * (1 + rP.normal(0, cv_theta, n))
    flag = np.abs(Fh - 1) > 0.10
    Ff = np.where(flag, F / Fh, F)
    return {"preload_cv": round(float(F.std() / F.mean()), 4), "outside10_torque": round(float(np.mean(np.abs(F - 1) > 0.10)), 4),
            "outside10_torque_angle": round(float(np.mean(np.abs(Ff - 1) > 0.10)), 4)}


Kn_rep = np.array([x["K"] / np.mean([y["K"] for y in cells[x["cell"]]]) for x in fr])
Kn_mu = np.concatenate([v / v.mean() for v in within_mu.values()])
emp_pre = {"replicate scatter (fixed process)": tc_model(Kn_rep),
           "within friction class (process varies)": tc_model(Kn_mu)}
OUT["G5_preload"] = {
    "distribution_comparison": dist_cmp,
    "farias": {"n_runs": len(fr), "bolt": "M10 x 1.5, class 10.9, d = 10 mm",
               "K_mean": round(float(Kall.mean()), 4), "K_cv": round(float(Kall.std(ddof=1) / Kall.mean()), 3),
               "K_by_friction_class": {mu: {"mean": round(float(v.mean()), 4), "cv": round(float(v.std(ddof=1) / v.mean()), 3),
                                            "min": round(float(v.min()), 4), "max": round(float(v.max()), 4)} for mu, v in within_mu.items()},
               "replicate_cv_median": round(float(np.median(rep_cv)), 4), "replicate_cv_max": round(float(np.max(rep_cv)), 4),
               "shapiro_p_logK_resid": round(float(stats.shapiro(resid_log).pvalue), 3),
               "shapiro_p_K_resid": round(float(stats.shapiro(resid_lin).pvalue), 3),
               "cv_invK_vs_cvK_within_class": {mu: [round(float((1 / v).std(ddof=1) / (1 / v).mean()), 3), round(float(v.std(ddof=1) / v.mean()), 3)]
                                                for mu, v in within_mu.items()},
               "heldout_prediction": pred, "empirical_preload_model": emp_pre}}
print("G5 dist", [(r_["cv_K"], r_["normal"]["outside_10pct"], r_["lognormal"]["outside_10pct"]) for r_ in dist_cmp])
print("G5 farias", {k: v for k, v in OUT["G5_preload"]["farias"].items() if k not in ("heldout_prediction",)})
print("G5 heldout", {k: {kk: vv for kk, vv in v.items() if kk != "points"} for k, v in pred.items()})

# ====================================================================== G7 consistency
cB = pm.cycle(S, runners=4, channels=4)
medB = {"t_atmos": float(np.median(S["t_atmos"])) / H, "bolting_open": float(np.median(cB["bolting_open"])) / H,
        "t_head": float(np.median(S["t_head"])) / H, "t_gasket": float(np.median(S["t_gasket"])) / H,
        "bolting_close": float(np.median(cB["bolting_close"])) / H, "t_leak": float(np.median(S["t_leak"])) / H}
expB = pm.exposure(medB)
moment = [{"head_t": M, **{"e%.1fm_kNm" % e: round(M * 9.81 * e, 1) for e in (1.0, 2.0, 3.0)}} for M in (1, 2, 5, 10, 15, 20)]
OUT["G7_consistency"] = {
    "B_full_total_h": pm.pct(cB["full_total"]), "B_p_full_le_2.5h": round(float(np.mean(cB["full_total"] <= 2.5 * H)), 4),
    "B_coverage": expB["coverage"], "B_coverage_tasks": expB["tasks"],
    "head_moment": moment, "guide_reaction_per_kNm_at_1m_spacing_kN": 1.0}
print("G7 B full", OUT["G7_consistency"]["B_full_total_h"], "coverage B", expB["coverage"])

# ====================================================================== G8 controller v2 state space
OUTPUT = {"IDLE": ("off", "off", "off", "-"), "ATMOS_CHECK": ("off", "off", "off", "-"),
          "UNBOLT": ("loosen", "off", "off", "-"), "HEAD_OPEN": ("off", "lift", "off", "-"),
          "OPEN": ("off", "off", "off", "open"), "GASKET": ("off", "off", "off", "-"),
          "HEAD_CLOSE": ("off", "lower", "off", "-"), "BOLT": ("tighten", "off", "off", "-"),
          "LEAK_TEST": ("off", "off", "steam", "-"), "AWAIT_SIGNOFF": ("off", "off", "off", "-"),
          "CLOSED": ("off", "off", "off", "closed"), "HOLD": ("off", "off", "off", "-"),
          "ESD_SAFE": ("off", "off", "off", "-")}


def reachable(N):
    start = ("CLOSED", N, N, True, "IDLE")
    seen, stack, succ = {start}, [start], {}
    while stack:
        s_ = stack.pop()
        row = [pv2.step(s_, i, N, pv2.ALL_V2) for i in pv2.COMBOS]
        succ[s_] = row
        for x in row:
            if x not in seen:
                seen.add(x)
                stack.append(x)
    return seen, succ


def moore_classes(seen, succ):
    block = {s_: OUTPUT[s_[0]] for s_ in seen}
    ids = {v: k for k, v in enumerate(sorted(set(block.values())))}
    cls = {s_: ids[block[s_]] for s_ in seen}
    while True:
        sig = {s_: (cls[s_], tuple(cls[x] for x in succ[s_])) for s_ in seen}
        ids = {v: k for k, v in enumerate(sorted(set(sig.values())))}
        new = {s_: ids[sig[s_]] for s_ in seen}
        if len(set(new.values())) == len(set(cls.values())):
            return new
        cls = new


counts = {}
for n_ in range(1, 17):
    seen, _ = reachable(n_)
    per = defaultdict(int)
    for s_ in seen:
        per[s_[0]] += 1
    counts[n_] = {"total": len(seen), "per_mode": dict(per)}
Ns = np.array(list(counts))
tot = np.array([counts[n_]["total"] for n_ in Ns])
a_, b_ = np.polyfit(Ns, tot, 1)
lin_exact = bool(np.all(np.round(a_) * Ns + np.round(b_) == tot))
per_mode = {}
for m in pv2.STATES:
    y = np.array([counts[n_]["per_mode"].get(m, 0) for n_ in Ns])
    sl, ic = np.polyfit(Ns, y, 1)
    per_mode[m] = {"slope": int(round(sl)), "intercept": int(round(ic)),
                   "exact": bool(np.all(np.round(sl) * Ns + np.round(ic) == y))}
seen12, succ12 = reachable(12)
cls = moore_classes(seen12, succ12)
moc = defaultdict(set)
for s_, c_ in cls.items():
    moc[c_].add(s_[0])
OUT["G8_controller_v2"] = {
    "inputs": len(pv2.INPUTS), "input_vectors": len(pv2.COMBOS),
    "closed_form_total": {"slope": int(round(a_)), "intercept": int(round(b_)), "exact_for_N_1_to_16": lin_exact},
    "per_mode_closed_form": per_mode, "all_per_mode_exact": all(v["exact"] for v in per_mode.values()),
    "N12_states": len(seen12), "moore_classes_N12": len(set(cls.values())),
    "modes_sharing_an_equivalence_class": sorted({tuple(sorted(v)) for v in moc.values() if len(v) > 1})}
print("G8", OUT["G8_controller_v2"]["closed_form_total"], "N12", len(seen12), "classes", len(set(cls.values())),
      "merges", OUT["G8_controller_v2"]["modes_sharing_an_equivalence_class"] or "none")

json.dump(OUT, io.open(os.path.join(HERE, "revision2_results.json"), "w", encoding="utf-8"), indent=1,
          default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
print("saved revision2_results.json")
