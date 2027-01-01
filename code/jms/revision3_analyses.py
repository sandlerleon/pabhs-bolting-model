# -*- coding: utf-8 -*-
"""Third-round analyses for the Journal of Manufacturing Systems version.

  H1  robust allocation: the per-flange allocation of lowest normalised cost whose attainment
      P(T_bolting <= 2.5 h) is at least 0.95 under EVERY variability model (expected-delay model
      on baseline and on correlated inputs, and the four discrete-event models M1, M2, M3a,
      M3b), searched on one set of draws and confirmed on independent parameter samples and
      independent event draws; allocation F of revision 2 evaluated the same way
  H2  elastic interaction for the recommended allocations: eight simultaneous heads on the
      48-bolt head and four on the 32-bolt head (minimum preload after the star passes, preload
      CV, circular check passes to bring every bolt to 98% of target), and the throughput cost
      of the extra check passes under every variability model
  H3  shared pneumatic capacity: a drum-wide compressed-air supply sufficient for K tools at
      full speed, all heads of all flanges working together, tool time scaled by
      max(1, R_total / K)
  H4  controller state space and Moore classes after the engagement-confirmation correction
      (plc_verify2.py, fix 'engage_confirm')

    python jms/revision3_analyses.py     (~10 min)
"""
import csv
import io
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
S = pm.sample()                                   # the published baseline sample (20,000)
assert round(float(np.median(pm.cycle(S, runners=4, channels=4)["bolting_total"])) / H, 2) == 1.82
FL = pm.FLANGES
NS = 5000
OPP = (1, 2, 4, 8)                                # heads that keep opposite-bolt pairing
CAND = {"bottom head": (1, 2, 4, 8), "top head": (1, 2, 4, 8), "feed inlet": (1, 2, 4)}
ALLOC_F = {"bottom head": (8, 2), "top head": (4, 1), "feed inlet": (1, 1)}
ALLOC_B = {f: (4, 4) for f in FL}


def med_h(x):
    return round(float(np.median(x)) / H, 3)


def sub(ss, idx):
    return {k: np.asarray(v)[idx] for k, v in ss.items()}


def cost(alloc, alpha=0.5):
    return sum(r + alpha * c for r, c in alloc.values())


# ---------------------------------------------------------------- discrete-event model (as G3)
class Events:
    def __init__(self, seed):
        self.rng = np.random.default_rng(seed)

    def lognorm(self, cv):
        sg = math.sqrt(math.log(1 + cv * cv))
        return lambda shape: self.rng.lognormal(-sg * sg / 2, sg, shape)

    def empirical(self, x):
        x = np.asarray(x, float) / np.mean(x)
        return lambda shape: x[self.rng.integers(0, len(x), shape)]


def des_flange(ev, f, s, r, c, mult, star_passes=3, air=1.0):
    """As revision2_analyses.des_flange; check passes are not capped at three and the tool
    time is multiplied by a supplied air factor."""
    n = f["n"]
    m = n // r
    d = f["d_mm"][0] + s["d_frac"] * (f["d_mm"][1] - f["d_mm"][0])
    D = n * s["k_spacing"] * d / 1000.0 / math.pi
    p = np.interp(d, sorted(pm.PITCH), [pm.PITCH[k] for k in sorted(pm.PITCH)])
    t_spin = pm.ENGAGE_LEN * d / p / s["rpm_spin"] * 60.0
    star, circ = pm.legacy_star(n), pm.circular(n)
    ns = len(s["t_align"])
    col = lambda v: np.asarray(v)[:, None, None]

    def pass_time(seq, t_tool):
        du, mv = pm.travel_m(seq, n, 1.0, r)
        tool = col(t_tool) * air
        base = col(s["t_align"]) + col(s["t_engage"]) + col(s["t_release"]) + col(s["t_verify"])
        t = (base + tool) * mult((ns, m, r))
        t = t + (ev.rng.random((ns, m, r)) < col(s["p_retry"])) * (col(s["t_engage"]) + tool) * mult((ns, m, r))
        t = t + (ev.rng.random((ns, m, r)) < col(s["p_operator"])) * col(s["t_operator"]) * mult((ns, m, r))
        return t.max(axis=2).sum(axis=1) + du * D / s["v_carriage"] + mv * s["t_move"]

    def transfer():
        jobs = s["t_transfer"][:, None] * mult((ns, n))
        pad = (-n) % c
        if pad:
            jobs = np.concatenate([jobs, np.zeros((ns, pad))], axis=1)
        return jobs.reshape(ns, -1, c).sum(axis=1).max(axis=1)
    t_open = pm.LOOSEN_STAR_PASSES * pass_time(star, s["t_breakout"]) + pass_time(circ, t_spin) + transfer()
    t_close = transfer() + pass_time(circ, t_spin)
    for _ in range(star_passes):
        t_close = t_close + pass_time(star, s["t_torque"])
    for k in range(int(np.max(s["check_passes"]))):
        t_close = t_close + (s["check_passes"] > k) * pass_time(circ, s["t_torque"])
    return t_open, t_close


def drum(per_flange):
    o, cl = zip(*per_flange)
    return np.max(o, axis=0) + np.max(cl, axis=0)


def drum_des(ev, ss, mult, alloc, air=1.0):
    return drum([des_flange(ev, FL[f], ss, alloc[f][0], alloc[f][1], mult, air=air) for f in FL])


def drum_analytic(ss, alloc):
    return drum([pm.flange_times(FL[f], ss, runners=alloc[f][0], channels=alloc[f][1])[:2] for f in FL])


# empirical multipliers from the West & Deuse screw-driving operations (as G3)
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

MODEL_KEYS = ["M0 expected-delay model, baseline inputs", "M0 expected-delay model, correlated inputs",
              "M1 events, assumed variation (lognormal, CV 0.15)", "M2 events, correlated inputs",
              "M3a events, empirical variation (normal operation)",
              "M3b events, empirical variation (incl. induced anomalies)"]


def model_set(idx, corr_seed, ev_seed):
    """Parameter samples and event generators for one replicate of the six models."""
    ev = Events(ev_seed)
    Sb = sub(S, idx)
    Sc = sub(pm.sample_alt("correlated", corr_seed), np.arange(len(idx)))
    return ev, {MODEL_KEYS[0]: ("analytic", Sb, None), MODEL_KEYS[1]: ("analytic", Sc, None),
                MODEL_KEYS[2]: ("des", Sb, ev.lognorm(0.15)), MODEL_KEYS[3]: ("des", Sc, ev.lognorm(0.15)),
                MODEL_KEYS[4]: ("des", Sb, ev.empirical(X_normal)), MODEL_KEYS[5]: ("des", Sb, ev.empirical(X_all))}


def flange_table(ev, models):
    """Opening and closing times of every candidate (flange, heads, channels) under every model."""
    tab = {}
    for mk, (kind, ss, mult) in models.items():
        for f, rs in CAND.items():
            for r in rs:
                for c in range(1, r + 1):
                    if kind == "analytic":
                        tab[(mk, f, r, c)] = pm.flange_times(FL[f], ss, runners=r, channels=c)[:2]
                    else:
                        tab[(mk, f, r, c)] = des_flange(ev, FL[f], ss, r, c, mult)
    return tab


def attainment(tab, mk, alloc):
    T = drum([tab[(mk, f, alloc[f][0], alloc[f][1])] for f in FL])
    return float(np.mean(T <= 2.5 * H)), float(np.median(T)) / H


def all_allocs():
    opts = {f: [(r, c) for r in rs for c in range(1, r + 1)] for f, rs in CAND.items()}
    for b in opts["bottom head"]:
        for t in opts["top head"]:
            for i in opts["feed inlet"]:
                yield {"bottom head": b, "top head": t, "feed inlet": i}


# ====================================================================== H1 robust allocation
print("H1 search replicate ...", flush=True)
ev_s, models_s = model_set(np.arange(NS), pm.SEED + 12, pm.SEED + 500)
tab_s = flange_table(ev_s, models_s)
print("H1 confirmation replicate ...", flush=True)
ev_c, models_c = model_set(np.arange(NS, 2 * NS), pm.SEED + 512, pm.SEED + 600)
tab_c = flange_table(ev_c, models_c)

rows = []
for a in all_allocs():
    Ps = {mk: attainment(tab_s, mk, a)[0] for mk in MODEL_KEYS}
    rows.append((a, Ps))
robust = {}
for alpha in (0.25, 0.5, 1.0):
    feas = [(cost(a, alpha), -min(P.values()), a, P) for a, P in rows if min(P.values()) >= 0.95]
    feas.sort(key=lambda x: (x[0], x[1]))
    robust["%.2f" % alpha] = [{"alloc": {f: list(v) for f, v in x[2].items()}, "cost": x[0],
                               "P_min": round(-x[1], 4)} for x in feas[:5]]
# Pareto front on the worst-case attainment (alpha = 0.5) for the figure
fr = {}
for a, P in rows:
    c_ = cost(a)
    fr[c_] = max(fr.get(c_, 0.0), min(P.values()))
pareto, best = [], -1.0
for c_ in sorted(fr):
    if fr[c_] > best:
        pareto.append((c_, round(fr[c_], 4)))
        best = fr[c_]
scatter_worst = [(cost(a), round(min(P.values()), 4)) for a, P in rows]

ALLOC_R = {f: tuple(v) for f, v in robust["0.50"][0]["alloc"].items()}
# the cheapest allocations that are robust in the search replicate, re-evaluated on independent
# samples and events (selection among many candidates on one set of draws is optimistic)
confirm = {}
cands = [("B (uniform)", ALLOC_B), ("F (revision 2)", ALLOC_F)] + \
        [("search rank %d" % (k + 1), {f: tuple(v) for f, v in x["alloc"].items()})
         for k, x in enumerate(robust["0.50"][:5])]
for name, a in cands:
    confirm[name] = {"alloc": {f: list(v) for f, v in a.items()}, "cost": cost(a),
                     "search": {mk: round(attainment(tab_s, mk, a)[0], 4) for mk in MODEL_KEYS},
                     "confirmation": {mk: round(attainment(tab_c, mk, a)[0], 4) for mk in MODEL_KEYS},
                     "median_h_confirmation": {mk: round(attainment(tab_c, mk, a)[1], 3) for mk in MODEL_KEYS}}
    for k in ("search", "confirmation"):
        confirm[name][k + "_min"] = min(confirm[name][k].values())
# choose the recommended robust allocation: lowest cost whose attainment is >= 0.95 under every
# model in BOTH replicates
ok = [x for x in confirm.values() if x["search_min"] >= 0.95 and x["confirmation_min"] >= 0.95 and x["cost"] < 18]
ok.sort(key=lambda x: (x["cost"], -x["confirmation_min"]))
REC = ok[0] if ok else None
# complete operation of the recommended allocation (analytic, full baseline sample)
TS = S["t_atmos"] + 2 * S["t_head"] + S["t_gasket"] + S["t_leak"]
if REC:
    ALLOC_R = {f: tuple(v) for f, v in REC["alloc"].items()}
    Tfull = drum_analytic(S, ALLOC_R) + TS
    REC_full = {"p05_h": round(float(np.percentile(Tfull, 5)) / H, 2), "median_h": med_h(Tfull),
                "p95_h": round(float(np.percentile(Tfull, 95)) / H, 2)}
else:
    REC_full = None
# how far F falls short, with its Monte Carlo standard error
F_se = {mk: round(math.sqrt(max(p, 1e-9) * (1 - p) / NS), 4) for mk, p in confirm["F (revision 2)"]["confirmation"].items()}
OUT["H1_robust_allocation"] = {
    "scope": "heads per flange from {1,2,4,8} (inlet {1,2,4}), channels 1..r; cost sum(r + alpha c)",
    "n_allocations": len(rows), "models": MODEL_KEYS, "n_samples_per_replicate": NS,
    "robust_min_cost_search": robust, "pareto_worst_case_alpha0.5": pareto,
    "scatter_worst_case_alpha0.5": scatter_worst, "confirmation": confirm,
    "recommended": REC, "recommended_complete_operation": REC_full, "F_mc_standard_error": F_se,
    "n_feasible_search_alpha0.5": sum(1 for a, P in rows if min(P.values()) >= 0.95)}
print("H1 robust (search, alpha 0.5):", robust["0.50"][:3])
for k, v in confirm.items():
    print("H1 %-16s cost %5.2f  search min %.4f  confirm min %.4f  %s" % (
        k, v["cost"], v["search_min"], v["confirmation_min"], v["alloc"]))
print("H1 recommended:", REC and REC["alloc"], REC and REC["cost"], REC_full)

# ====================================================================== H2 elastic interaction for F / R
# interaction model of revision2_analyses.py (G4), unchanged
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


KERNELS = {"stiff ring flange (k1 = 0.025, M72 benchmark)": dict(k1=0.025),
           "moderate (k1 = 0.10)": dict(k1=0.10),
           "compliant gasketed (k1 = 0.20, k2 = 0.10)": dict(k1=0.20, k2=0.10),
           "with flange-wide coupling (k1 = 0.10, g = 0.5)": dict(k1=0.10, g=0.5)}

rK = np.random.default_rng(pm.SEED + 400)
sgK = math.sqrt(math.log(1 + 0.10 ** 2))
MC_F = 2000


def elastic_case(N, r, kw, Kfac):
    star, circ = pm.legacy_star(N), pm.circular(N)
    stars, circs = stations_for(star, N, r), stations_for(circ, N, r)
    Kx = kernel(N, **kw)
    res = {}
    for label, KF in (("interaction only", np.ones((1, N))), ("with nut-factor scatter", Kfac)):
        F = np.zeros((KF.shape[0], N))
        for lv in (0.3, 0.6, 1.0):
            F = tighten(F, stars, lv, Kx, KF)
        after_star = F.copy()
        ok_pass, per = None, {}
        for k in range(1, 7):
            F = tighten(F, circs, 1.0, Kx, KF)
            per[k] = F.copy()
            if label == "interaction only" and ok_pass is None and F.min() >= 0.98:
                ok_pass = k
        row = {"after_star_min": round(float(after_star.min(axis=1).mean()), 4),
               "after_star_cv": round(float((after_star.std(axis=1) / after_star.mean(axis=1)).mean()), 4)}
        for k in (2, 3, 4, 5):
            row["after_%d_checks_min" % k] = round(float(per[k].min(axis=1).mean()), 4)
            row["after_%d_checks_cv" % k] = round(float((per[k].std(axis=1) / per[k].mean(axis=1)).mean()), 4)
        row["after_2_checks_outside_10pct"] = round(float(np.mean(np.abs(per[2] - 1) > 0.10)), 4)
        if label == "interaction only":
            row["check_passes_to_98pct"] = ok_pass
        res[label] = row
    return res


CASES = {"48-bolt head, 1 head": (48, 1), "48-bolt head, 4 heads (B)": (48, 4),
         "48-bolt head, 8 heads (F)": (48, 8), "32-bolt head, 1 head": (32, 1),
         "32-bolt head, 4 heads (B, F)": (32, 4), "32-bolt head, 8 heads": (32, 8)}
Kf = {48: rK.lognormal(-sgK * sgK / 2, sgK, (MC_F, 48)), 32: rK.lognormal(-sgK * sgK / 2, sgK, (MC_F, 32))}
H2 = {kname: {cname: elastic_case(N, r, kw, Kf[N]) for cname, (N, r) in CASES.items()}
      for kname, kw in KERNELS.items()}
# simultaneous versus one-at-a-time within a station, single full-load pass (as G4)
simdiff = {}
for kname, kw in KERNELS.items():
    for N, r in ((48, 8), (32, 4)):
        Kx = kernel(N, **kw)
        st = stations_for(pm.legacy_star(N), N, r)
        seqF = tighten(np.zeros((1, N)), [[b] for s_ in st for b in s_], 1.0, Kx, np.ones((1, N)))
        simF = tighten(np.zeros((1, N)), st, 1.0, Kx, np.ones((1, N)))
        simdiff["%s|N%d r%d" % (kname, N, r)] = round(float(np.abs(seqF - simF).max()), 4)
# passes needed per allocation and kernel: the larger of its bottom- and top-head requirements
need = {}
for kname in KERNELS:
    need[kname] = {"B": max(H2[kname]["48-bolt head, 4 heads (B)"]["interaction only"]["check_passes_to_98pct"] or 99,
                            H2[kname]["32-bolt head, 4 heads (B, F)"]["interaction only"]["check_passes_to_98pct"] or 99),
                   "F": max(H2[kname]["48-bolt head, 8 heads (F)"]["interaction only"]["check_passes_to_98pct"] or 99,
                            H2[kname]["32-bolt head, 4 heads (B, F)"]["interaction only"]["check_passes_to_98pct"] or 99)}
print("H2 passes needed", need)
for kname in KERNELS:
    print("H2", kname, {c: (v["interaction only"]["after_star_min"], v["interaction only"]["check_passes_to_98pct"],
                            v["with nut-factor scatter"]["after_2_checks_cv"]) for c, v in H2[kname].items()})
print("H2 seq vs sim", simdiff)

# throughput with k check passes on every flange, all six models (confirmation replicate draws)
ev_k, models_k = model_set(np.arange(NS, 2 * NS), pm.SEED + 512, pm.SEED + 700)
passes = {}
ALLOCS_K = {"B": ALLOC_B, "F": ALLOC_F}
if REC and ALLOC_R != ALLOC_F:
    ALLOCS_K["R"] = ALLOC_R
for k in (1, 2, 3, 4, 5):
    for an, a in ALLOCS_K.items():
        row = {}
        for mk, (kind, ss, mult) in models_k.items():
            s2 = dict(ss)
            s2["check_passes"] = np.full(len(ss["t_align"]), float(k))
            T = drum_analytic(s2, a) if kind == "analytic" else drum_des(ev_k, s2, mult, a)
            row[mk] = {"median_h": med_h(T), "p_le_2.5h": round(float(np.mean(T <= 2.5 * H)), 4)}
        row["P_min"] = min(v["p_le_2.5h"] for v in row.values() if isinstance(v, dict))
        passes["%s|%d" % (an, k)] = row
        print("H2 passes %s k=%d  P_min %.4f  M1 median %.3f" % (an, k, row["P_min"], row[MODEL_KEYS[2]]["median_h"]))
# robust allocation when the joint needs k check passes on every flange (k = 3, 4): searched on
# the search replicate, confirmed on the confirmation replicate
def with_passes(models, k):
    out = {}
    for mk, (kind, ss, mult) in models.items():
        s2 = dict(ss)
        s2["check_passes"] = np.full(len(ss["t_align"]), float(k))
        out[mk] = (kind, s2, mult)
    return out


robust_k = {}
for k in (3, 4):
    ts_ = flange_table(ev_s, with_passes(models_s, k))
    tc_ = flange_table(ev_c, with_passes(models_c, k))
    best_k, top_k = None, []
    for a in all_allocs():
        pm_ = min(attainment(ts_, mk, a)[0] for mk in MODEL_KEYS)
        top_k.append((pm_, -cost(a), a))
        if pm_ >= 0.95 and (best_k is None or (cost(a), -pm_) < (best_k[0], -best_k[1])):
            best_k = (cost(a), pm_, a)
    top_k.sort(key=lambda x: (x[0], x[1]), reverse=True)
    mx = top_k[0]
    robust_k[str(k)] = {
        "min_cost_robust": None if best_k is None else {
            "alloc": {f: list(v) for f, v in best_k[2].items()}, "cost": cost(best_k[2]),
            "P_min_search": round(best_k[1], 4),
            "P_min_confirmation": round(min(attainment(tc_, mk, best_k[2])[0] for mk in MODEL_KEYS), 4)},
        "highest_worst_case": {"alloc": {f: list(v) for f, v in mx[2].items()}, "cost": cost(mx[2]),
                               "P_min_search": round(mx[0], 4)},
        "R_P_min_confirmation": round(min(attainment(tc_, mk, ALLOC_R)[0] for mk in MODEL_KEYS), 4)}
    print("H2 robust with %d check passes:" % k, robust_k[str(k)])
OUT["H2_elastic"] = {"cases": H2, "kernels": list(KERNELS), "passes_needed_98pct": need,
                     "sequential_vs_simultaneous_single_pass_max_diff": simdiff,
                     "throughput_vs_check_passes": passes, "robust_allocation_with_k_passes": robust_k, "mc_flanges": MC_F, "nut_factor_cv": 0.10,
                     "note": "sampled check passes (1-3) replaced by a fixed count k on every flange"}

# ====================================================================== H3 shared pneumatic capacity
ev_a, models_a = model_set(np.arange(NS, 2 * NS), pm.SEED + 512, pm.SEED + 800)
air = {}
for an, a in ALLOCS_K.items():
    R_tot = sum(r for r, c in a.values())
    for K in (4, 6, 8, 10, 12, 13, 16):
        fac = max(1.0, R_tot / K)
        row = {"R_total": R_tot, "factor": round(fac, 3)}
        for mk in (MODEL_KEYS[2], MODEL_KEYS[5]):
            kind, ss, mult = models_a[mk]
            T = drum_des(ev_a, ss, mult, a, air=fac)
            row[mk] = {"median_h": med_h(T), "p_le_2.5h": round(float(np.mean(T <= 2.5 * H)), 4)}
        air["%s|K%d" % (an, K)] = row
        print("H3 %s K=%2d factor %.2f  M1 %.3f h P %.4f | M3b P %.4f" % (
            an, K, fac, row[MODEL_KEYS[2]]["median_h"], row[MODEL_KEYS[2]]["p_le_2.5h"], row[MODEL_KEYS[5]]["p_le_2.5h"]))
# smallest K that keeps P >= 0.95 under M1 and M3b
kmin = {}
for an in ALLOCS_K:
    for K in (4, 6, 8, 10, 12, 13, 16):
        r_ = air["%s|K%d" % (an, K)]
        if min(r_[MODEL_KEYS[2]]["p_le_2.5h"], r_[MODEL_KEYS[5]]["p_le_2.5h"]) >= 0.95:
            kmin[an] = K
            break
OUT["H3_shared_air"] = {"model": "drum-wide supply for K tools at full speed; all heads work together; "
                                 "tool time x max(1, R_total/K)", "results": air, "min_K_for_0.95": kmin}

# ====================================================================== H4 controller state space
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
OUT["H4_controller"] = {
    "inputs": len(pv2.INPUTS), "input_vectors": len(pv2.COMBOS),
    "closed_form_total": {"slope": int(round(a_)), "intercept": int(round(b_)), "exact_for_N_1_to_16": lin_exact},
    "per_mode_closed_form": per_mode, "all_per_mode_exact": all(v["exact"] for v in per_mode.values()),
    "N12_states": len(seen12), "moore_classes_N12": len(set(cls.values())),
    "modes_sharing_an_equivalence_class": sorted({tuple(sorted(v)) for v in moc.values() if len(v) > 1})}
print("H4", OUT["H4_controller"]["closed_form_total"], "N12", len(seen12), "classes", len(set(cls.values())),
      "merges", OUT["H4_controller"]["modes_sharing_an_equivalence_class"] or "none")

json.dump(OUT, io.open(os.path.join(HERE, "revision3_results.json"), "w", encoding="utf-8"), indent=1,
          default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
print("saved revision3_results.json")
