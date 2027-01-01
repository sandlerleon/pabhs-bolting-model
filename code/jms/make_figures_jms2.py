# -*- coding: utf-8 -*-
"""New figures of the second and third revisions (revision2_results.json, revision3_results.json).

  Fig. 11  configuration framework: time decomposition and bottleneck migration; speed-up with heads
  Fig. 12  per-flange resource allocation: cost-attainment trade-off; attainment under each model
  Fig. 13  discrete-event simulation against the expected-delay model; empirical time multipliers
  Fig. 14  elastic interaction: M72 benchmark; preload after the star passes, 48-bolt head
  Fig. 15  preload benchmark on measured torque and preload (held-out replicate)

Okabe-Ito colours (colour-blind safe); every series also has its own marker or line style.

    python jms/make_figures_jms2.py
"""
import csv
import io
import json
import os

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt   # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FIG = os.path.join(ROOT, "figures")
R = json.load(io.open(os.path.join(HERE, "revision2_results.json"), encoding="utf-8"))
R3 = json.load(io.open(os.path.join(HERE, "revision3_results.json"), encoding="utf-8"))
MK6 = ["M0 expected-delay model, baseline inputs", "M0 expected-delay model, correlated inputs",
       "M1 events, assumed variation (lognormal, CV 0.15)", "M2 events, correlated inputs",
       "M3a events, empirical variation (normal operation)",
       "M3b events, empirical variation (incl. induced anomalies)"]
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "axes.linewidth": 0.6,
                     "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
                     "axes.titlesize": 8.5, "axes.titleweight": "bold", "axes.titlelocation": "left"})
BLUE, VERM, GREEN, PINK, ORNG, SKY, GREY = "#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#8C8C8C"
INK = "#222222"


def save(fig, name):
    for ext, kw in (("png", {"dpi": 300}), ("tif", {"dpi": 600, "pil_kwargs": {"compression": "tiff_lzw"}}),
                    ("pdf", {})):
        fig.savefig(os.path.join(FIG, "%s.%s" % (name, ext)), bbox_inches="tight", pad_inches=0.04, **kw)
    plt.close(fig)


# ------------------------------------------------------------------ Fig. 11
def fig11():
    g = R["G1_framework"]
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.1, 2.9), gridspec_kw={"width_ratios": [1.05, 1]})
    names = list(g["case_bottom_head"])
    lab = ["1 head", "2 heads", "A: 4 heads,\n1 channel", "B: 4 heads,\n4 channels", "C: B + 2\nstar passes"]
    comp = [("tool work", BLUE, None), ("travel", ORNG, "///"), ("transfer", VERM, "...")]
    x = np.arange(len(names))
    bottom = np.zeros(len(names))
    for key, col, hatch in comp:
        v = np.array([g["case_bottom_head"][n]["bottom_bolting_h"] * g["case_bottom_head"][n]["share_of_bolting"][key]
                      for n in names])
        a.bar(x, v, 0.62, bottom=bottom, color=col, hatch=hatch, edgecolor="white", lw=0.6, label=key)
        bottom += v
    ts = g["supporting_ops_median_h"]
    a.axhline(ts, color=INK, lw=0.9, ls="--", label="supporting operations T$_s$ = %.2f h" % ts)
    for i, n in enumerate(names):
        a.text(i, bottom[i] + 0.12, "%.2f" % bottom[i], ha="center", fontsize=7,
               bbox=dict(boxstyle="square,pad=0.1", fc="white", ec="none"))
    a.set_xticks(x); a.set_xticklabels(lab, fontsize=6.8)
    a.set_ylabel("Median bolting time, 48-bolt head (h)")
    a.set_title("(a) Bottleneck migration")
    a.legend(loc="upper right", fontsize=7)
    a.set_ylim(0, 9.2)
    a.annotate("bolting-bound", xy=(1, 5.2), fontsize=7, ha="center", color=INK)
    a.annotate("supporting-bound", xy=(3.5, 3.0), fontsize=7, ha="center", color=INK)
    cols = {16: SKY, 24: GREEN, 32: ORNG, 48: BLUE, 64: VERM}
    mk = {16: "o", 24: "s", 32: "^", 48: "D", 64: "v"}
    for N in (16, 24, 32, 48, 64):
        rows = [r for r in g["synthetic"] if r["N"] == N]
        r1 = [r for r in rows if r["c"] == 1]
        rr = [r for r in rows if r["c"] == r["r"]]
        b.plot([r["r"] for r in rr], [r["speedup_vs_1head"] for r in rr], color=cols[N], marker=mk[N], ms=3.5,
               lw=1.2, label="N = %d" % N)
        b.plot([r["r"] for r in r1], [r["speedup_vs_1head"] for r in r1], color=cols[N], marker=mk[N], ms=3.0,
               lw=0.9, ls=":", mfc="white")
    b.plot([1, 8], [1, 8], color=GREY, lw=0.8, ls="--")
    b.text(1.22, 1.62, "speed-up = r", color=GREY, fontsize=7, rotation=36)
    b.set_xscale("log", base=2); b.set_yscale("log", base=2)
    b.set_xticks([1, 2, 4, 8]); b.set_xticklabels(["1", "2", "4", "8"])
    b.set_yticks([1, 2, 4, 8]); b.set_yticklabels(["1", "2", "4", "8"])
    b.set_xlabel("Torque heads per flange r")
    b.set_ylabel("Bolting speed-up over one head")
    b.set_title("(b) Speed-up: c = r (solid), c = 1 (dotted)")
    b.legend(fontsize=6.8, loc="upper left")
    fig.tight_layout()
    save(fig, "figure11_framework")


# ------------------------------------------------------------------ Fig. 12
def fig12():
    g = R["G2_allocation"]
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.1, 2.9), gridspec_kw={"width_ratios": [1, 1.15]})
    sc = np.array(g["scatter_baseline_pp_alpha0.5"])
    a.scatter(sc[:, 0], sc[:, 1], s=3, color=GREY, alpha=0.35, lw=0, label="all allocations (expected-delay)")
    for key, col, ls, lab in (("baseline|pattern-preserving|0.50", BLUE, "-", "Pareto front, independent inputs"),
                              ("correlated|pattern-preserving|0.50", VERM, "--", "Pareto front, correlated inputs")):
        fr = np.array(g["results"][key]["pareto"])
        a.step(fr[:, 0], fr[:, 1], where="post", color=col, lw=1.2, ls=ls, label=lab)
    fw = np.array(R3["H1_robust_allocation"]["pareto_worst_case_alpha0.5"])
    a.step(fw[:, 0], fw[:, 1], where="post", color=INK, lw=1.2, ls="-.", label="Pareto front, worst of six models")
    a.axhline(0.95, color=INK, lw=0.7, ls=":")
    a.text(3.5, 0.955, "P = 0.95", fontsize=7, va="bottom")
    cf = R3["H1_robust_allocation"]["confirmation"]
    for nm, key, m, col, dy in (("B", "B (uniform)", "s", INK, -13), ("F", "F (revision 2)", "*", GREEN, -13),
                                ("R", "search rank 1", "D", PINK, -13)):
        x_, y0, y1 = cf[key]["cost"], cf[key]["search"][MK6[0]], cf[key]["search_min"]
        a.plot([x_, x_], [y1, y0], color=col, lw=0.8, zorder=4)
        a.scatter([x_], [y0], marker=m, s=46 if m == "*" else 24, color=col, zorder=5)
        a.scatter([x_], [y1], marker=m, s=46 if m == "*" else 24, facecolor="white", edgecolor=col, lw=1.0, zorder=5)
        a.annotate(nm, (x_, y1), xytext=(-3 if nm == "F" else 3, dy), textcoords="offset points", fontsize=8,
                   fontweight="bold", ha="right" if nm == "F" else "left")
    a.scatter([], [], marker="o", s=18, color=GREY, label="filled: expected-delay; open: worst case")
    a.set_xlabel("Normalized equipment cost  \u03a3(r + 0.5c)")
    a.set_ylabel("P(bolting \u2264 2.5 h)")
    a.set_ylim(-0.02, 1.04)
    a.set_title("(a) Cost\u2013attainment trade-off")
    a.legend(fontsize=5.5, loc="lower right", handlelength=2.6)
    models = [("M0 expected-delay model (Eqs. 5-8)", "M0\nexpected\ndelay"), ("corr", "M0\ncorrelated\ninputs"),
              ("M1 events, assumed variation (lognormal, CV 0.15)", "M1\nevents"),
              ("M2 events, correlated inputs", "M2\nevents,\ncorrelated"),
              ("M3a events, empirical variation (normal operation)", "M3a\nempirical"),
              ("M3b events, empirical variation (incl. induced anomalies)", "M3b\nempirical +\nanomalies")]
    G3 = R["G3_des"]["models"]
    pB = [G3[m]["B"]["p_le_2.5h"] if m != "corr" else g["results"]["correlated|pattern-preserving|0.50"]["uniform_B"]["P"]
          for m, _ in models]
    pF = [g["allocation_F"]["evaluation"][m]["p_le_2.5h"] if m != "corr" else
          g["allocation_F"]["evaluation"]["analytic, correlated inputs"]["p_le_2.5h"] for m, _ in models]
    rec = R3["H1_robust_allocation"]["recommended"]
    pR = [rec["confirmation"][m] for m in MK6]
    x = np.arange(len(models))
    w = 0.27
    b.bar(x - w, pB, w, color=BLUE, label="B: 4 heads + 4 channels on every flange (cost 18)")
    b.bar(x, pF, w, color=GREEN, hatch="///", edgecolor="white", lw=0.5,
          label="F: 8+2 / 4+1 / 1+1 heads+channels (cost %.0f)" % g["allocation_F"]["cost_alpha0.5"])
    b.bar(x + w, pR, w, color=PINK, hatch="...", edgecolor="white", lw=0.5,
          label="R: 8+2 / 4+2 / 1+1 heads+channels (cost %.1f)" % rec["cost"])
    for i in range(len(x)):
        for dx, pv in ((-w, pB), (0, pF), (w, pR)):
            b.text(x[i] + dx, pv[i] + 0.008, "%.2f" % pv[i], ha="center", fontsize=5.2, rotation=90, va="bottom")
    b.axhline(0.95, color=INK, lw=0.7, ls=":")
    b.set_xticks(x); b.set_xticklabels([m[1] for m in models], fontsize=6.4)
    b.set_ylim(0.6, 1.22); b.set_ylabel("P(bolting \u2264 2.5 h)")
    b.set_title("(b) Attainment under each variability model")
    b.legend(fontsize=6.4, loc="upper center", ncol=1, bbox_to_anchor=(0.5, 1.02))
    fig.tight_layout()
    save(fig, "figure12_allocation")


# ------------------------------------------------------------------ Fig. 13
def fig13():
    G3 = R["G3_des"]
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.1, 2.8), gridspec_kw={"width_ratios": [1.2, 1]})
    q = np.arange(1, 100) / 100
    sty = (("M0 expected-delay model (Eqs. 5-8)", INK, "-", "M0 expected-delay model"),
           ("M1 events, assumed variation (lognormal, CV 0.15)", BLUE, "--", "M1 events, assumed variation"),
           ("M2 events, correlated inputs", PINK, "-.", "M2 events, correlated inputs"),
           ("M3a events, empirical variation (normal operation)", GREEN, (0, (5, 1.5)), "M3a events, empirical (normal)"),
           ("M3b events, empirical variation (incl. induced anomalies)", VERM, ":", "M3b events, empirical (anomalies)"))
    for m, col, ls, lab in sty:
        a.plot(G3["models"][m]["cdf_B_h"], q, color=col, ls=ls, lw=1.3, label=lab)
    a.axvline(2.5, color=GREY, lw=0.7)
    a.text(2.53, 0.30, "2.5 h", fontsize=7, color=GREY)
    a.set_xlabel("Bolting time, configuration B (h)"); a.set_ylabel("Cumulative probability")
    a.set_xlim(0.4, 3.4)
    a.set_title("(a) Event-level simulation vs expected delays")
    a.legend(fontsize=6.2, loc="upper left")
    e = G3["empirical_multipliers"]
    edges = np.linspace(0, 2.5, 41)
    mids = (edges[:-1] + edges[1:]) / 2
    for key, col, ls, lab in (("hist_normal", BLUE, "-", "control groups (n = %d)" % e["normal_n"]),
                              ("hist_all", VERM, "--", "all conditions (n = %d)" % e["all_n"])):
        h = np.array(e[key], float); h = h / h.sum() / (edges[1] - edges[0])
        b.step(mids, h, where="mid", color=col, ls=ls, lw=1.2, label=lab)
    b.set_xlabel("Operation time / mean"); b.set_ylabel("Density")
    b.set_title("(b) Empirical time multipliers")
    b.text(0.98, 0.62, "CV %.2f (control)\nCV %.2f (all)" % (e["normal_cv"], e["all_cv"]), transform=b.transAxes,
           ha="right", fontsize=7)
    b.legend(fontsize=6.6, loc="upper right")
    fig.tight_layout()
    save(fig, "figure13_des")


# ------------------------------------------------------------------ Fig. 14
def fig14():
    G = R["G4_elastic"]
    E3 = R3["H2_elastic"]
    fig, ((a, b), (c, d)) = plt.subplots(2, 2, figsize=(7.1, 5.7), gridspec_kw={"width_ratios": [1, 1.35]})
    bm = G["benchmark_M72"]
    order = np.arange(1, 8)
    a.plot(order, G["published_pattern"]["A (tool manufacturer)"]["by_order"], "s", color=BLUE, mfc="white", ms=6,
           label="Seq. A, published FE (text)")
    a.plot(order, bm["A (tool manufacturer)"]["loss_by_order_pct"], "-", color=BLUE, lw=1.1, marker=".",
           label="Seq. A, interaction model")
    pubC = G["published_pattern"]["C (clockwise)"]["by_bolt"]
    a.plot(order, pubC, "o", color=VERM, mfc="white", ms=6, label="Seq. C, published FE (text)")
    a.plot(order, bm["C (clockwise)"]["loss_by_bolt_pct"], "--", color=VERM, lw=1.1, marker=".",
           label="Seq. C, interaction model")
    a.set_xlabel("Bolt (A: tightening order; C: bolt number)")
    a.set_ylabel("Preload loss after one pass (%)")
    a.set_ylim(-0.5, 7.2)
    a.set_title("(a) M72 ring-flange benchmark")
    a.legend(fontsize=6.3, loc="upper right")
    ks = list(G["flange_48"])
    klab = ["stiff ring\n(k\u2081 = 0.025)", "moderate\n(k\u2081 = 0.10)", "compliant gasket\n(k\u2081 = 0.2, k\u2082 = 0.1)",
            "flange-wide\ncoupling"]
    series = [("1 head, 3 star passes", GREY, None, lambda k: E3["cases"][k]["48-bolt head, 1 head"]),
              ("B: 4 heads, 3 star passes", BLUE, None, lambda k: E3["cases"][k]["48-bolt head, 4 heads (B)"]),
              ("F, R: 8 heads, 3 star passes", PINK, "xxx", lambda k: E3["cases"][k]["48-bolt head, 8 heads (F)"]),
              ("C: 4 heads, 2 star passes", ORNG, "///", lambda k: G["flange_48"][k]["C: 4 heads, 2 star passes"]),
              ("D: optimized, 2 passes", VERM, "...",
               lambda k: G["flange_48"][k]["D: 4 heads, optimised sequence, 2 passes"])]
    x = np.arange(len(ks)); w = 0.16
    for j, (lab, col, hat, get) in enumerate(series):
        v = [get(k)["interaction only"]["after_star_min"] for k in ks]
        n = [get(k)["interaction only"]["check_passes_to_98pct"] for k in ks]
        b.bar(x + (j - 2) * w, v, w, color=col, hatch=hat, edgecolor="white", lw=0.5, label=lab)
        for i in range(len(ks)):
            b.text(x[i] + (j - 2) * w, v[i] + 0.02, str(n[i]) if n[i] else ">5", ha="center", fontsize=5.6)
    b.set_xticks(x); b.set_xticklabels(klab, fontsize=6.4)
    b.set_ylabel("Lowest preload after star passes / target")
    b.set_ylim(0, 1.3)
    b.set_title("(b) 48-bolt head (labels: check passes to reach 98 %)")
    b.legend(fontsize=5.9, loc="upper right", ncol=2)
    tp = E3["throughput_vs_check_passes"]
    ks_ = [1, 2, 3, 4, 5]
    for an, col, mk, ls in (("B", BLUE, "s", "-"), ("F", GREEN, "*", "--"), ("R", PINK, "D", "-.")):
        if "%s|1" % an not in tp:
            continue
        c.plot(ks_, [tp["%s|%d" % (an, k)]["P_min"] for k in ks_], color=col, marker=mk, ls=ls, lw=1.1, ms=4.5, label=an)
    c.axhline(0.95, color=INK, lw=0.7, ls=":")
    c.axvspan(3.6, 4.4, color=GREY, alpha=0.15, lw=0)
    c.text(4.0, 0.08, "compliant\ngasketed\njoint", ha="center", fontsize=6.2, color=INK)
    c.set_xticks(ks_)
    c.set_xlabel("Circular check passes on every flange")
    c.set_ylabel("Worst-case P(bolting \u2264 2.5 h), six models")
    c.set_ylim(0, 1.04)
    c.set_title("(c) Throughput cost of check passes")
    c.legend(fontsize=6.4, loc="lower left")
    air = R3["H3_shared_air"]["results"]
    Ks = [4, 6, 8, 10, 12, 13, 16]
    for an, col, mk in (("B", BLUE, "s"), ("F", GREEN, "*"), ("R", PINK, "D")):
        if "%s|K4" % an not in air:
            continue
        for mkey, ls, suf in ((MK6[2], "-", "M1"), (MK6[5], "--", "M3b")):
            d.plot(Ks, [air["%s|K%d" % (an, K)][mkey]["p_le_2.5h"] for K in Ks], color=col, ls=ls, marker=mk,
                   ms=3.5, lw=1.0, label="%s, %s" % (an, suf))
    d.axhline(0.95, color=INK, lw=0.7, ls=":")
    d.set_xlabel("Compressed-air supply (tools at full speed, drum-wide)")
    d.set_ylabel("P(bolting \u2264 2.5 h)")
    d.set_ylim(0, 1.04)
    d.set_title("(d) Shared pneumatic capacity")
    d.legend(fontsize=5.9, loc="lower right", ncol=2)
    fig.tight_layout()
    save(fig, "figure14_elastic")


# ------------------------------------------------------------------ Fig. 15
def fig15():
    G = R["G5_preload"]["farias"]
    runs = list(csv.DictReader(open(os.path.join(ROOT, "benchmarks", "farias_runs.csv"))))
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.1, 3.3), gridspec_kw={"width_ratios": [1, 1.1]})
    rng = np.random.default_rng(1)
    for mu, col, m in (("0.1", BLUE, "o"), ("0.2", VERM, "s")):
        k = [float(r["T_Nm"]) / (float(r["P_kN"]) * 10) for r in runs if r["mu_nominal"] == mu]
        xs = float(mu) * 10 + rng.uniform(-0.15, 0.15, len(k))
        a.scatter(xs, k, s=12, marker=m, facecolor="white", edgecolor=col, lw=0.9,
                  label="\u03bc = %s: mean %.3f, CV %.2f" % (mu, G["K_by_friction_class"][mu]["mean"], G["K_by_friction_class"][mu]["cv"]))
    a.axhspan(0.16, 0.20, color=GREEN, alpha=0.15, lw=0)
    a.text(1.5, 0.181, "model assumption\nK = 0.16\u20130.20", ha="center", va="center", fontsize=6.8, color=INK)
    a.set_xticks([1, 2]); a.set_xticklabels(["nominal \u03bc = 0.10", "nominal \u03bc = 0.20"])
    a.set_xlim(0.5, 2.5); a.set_ylabel("Measured nut factor K = T/(F d)")
    a.set_title("(a) Nut factor, 48 runs (M10, class 10.9)")
    a.legend(fontsize=6.4, loc="upper left")
    for lvl, col, m, off in (("cell (all four factors known)", GREEN, "o", -0.25), ("friction class only", ORNG, "s", 0.25)):
        pts = np.array(G["heldout_prediction"][lvl]["points"])
        b.errorbar(pts[:, 0] + off, pts[:, 1], yerr=[pts[:, 1] - pts[:, 2], pts[:, 3] - pts[:, 1]], fmt=m, ms=3.5,
                   color=col, mfc="white", elinewidth=0.7, capsize=1.5,
                   label="%s: MAPE %.1f %%" % ("process conditions known" if lvl.startswith("cell") else "friction class only",
                                                G["heldout_prediction"][lvl]["MAPE_pct"]))
    lim = [36, 64]
    b.plot(lim, lim, color=GREY, lw=0.8, ls="--")
    b.set_xlim(lim); b.set_ylim(20, 92)
    b.set_xlabel("Measured preload, held-out replicate (kN)")
    b.set_ylabel("Predicted preload with 90 % interval (kN)")
    b.set_title("(b) Held-out preload prediction")
    b.legend(fontsize=6.6, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=1)
    fig.tight_layout()
    save(fig, "figure15_preload_benchmark")


if __name__ == "__main__":
    fig11(); fig12(); fig13(); fig14(); fig15()
    print("figures 11-15 written")
