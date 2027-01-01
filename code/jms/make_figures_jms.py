# -*- coding: utf-8 -*-
"""Figures for the Journal of Manufacturing Systems version.

  Fig. 3   state machine of the corrected controller (plc_verify2.py); every
           transition carries its Boolean guard and counter update, as in Table B.1.
  Fig. A.1 Monte Carlo convergence of the reported estimators (from revision_results.json).

Output: figures/<name>.png (embedded), .tif (600 dpi, LZW) and .pdf (vector) for upload.

    python jms/make_figures_jms.py
"""
import io
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                      # noqa: E402
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch   # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FIG = os.path.join(ROOT, "figures")
RR = json.load(io.open(os.path.join(HERE, "revision_results.json"), encoding="utf-8"))
V = json.load(io.open(os.path.join(ROOT, "plc_verify_results.json"), encoding="utf-8"))
V2 = json.load(io.open(os.path.join(HERE, "plc_verify2_results.json"), encoding="utf-8"))

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "axes.linewidth": 0.6})
INK, MUTE = "#222222", "#555555"
C_NORM, C_DONE, C_HOLD, C_ESD = "#5B3E96", "#2E7D32", "#B26A00", "#B23B2E"


def save(fig, name):
    for ext, kw in (("png", {"dpi": 300}), ("tif", {"dpi": 600, "pil_kwargs": {"compression": "tiff_lzw"}}),
                    ("pdf", {})):
        fig.savefig(os.path.join(FIG, "%s.%s" % (name, ext)), bbox_inches="tight", pad_inches=0.04, **kw)
    plt.close(fig)


# ---------------------------------------------------------------- Fig. 3
W, H = 1.25, 0.56          # box size (data units)


def box(ax, x, y, text, col, fill):
    ax.add_patch(FancyBboxPatch((x - W / 2, y - H / 2), W, H, boxstyle="round,pad=0.0,rounding_size=0.06",
                                lw=1.1, ec=col, fc=fill, zorder=3))
    ax.text(x, y, text, ha="center", va="center", fontsize=7.6, color=INK, zorder=4, fontweight="bold")


def arrow(ax, p, q, col=INK, ls="-", rad=0.0, lw=0.9):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=8, lw=lw, color=col,
                                 linestyle=ls, connectionstyle="arc3,rad=%g" % rad, zorder=2,
                                 shrinkA=0, shrinkB=0))


def line(ax, pts, col=INK, ls="-"):
    ax.plot([p[0] for p in pts], [p[1] for p in pts], color=col, lw=0.9, ls=ls, zorder=2,
            solid_capstyle="butt")


def lab(ax, x, y, t, col=MUTE, ha="center", va="center", size=7.0):
    ax.text(x, y, t, ha=ha, va=va, fontsize=size, color=col, zorder=5, linespacing=1.15)


def fig3():
    fig, ax = plt.subplots(figsize=(7.4, 4.9))
    ax.set_xlim(-1.25, 10.25); ax.set_ylim(-2.75, 5.25); ax.axis("off")
    dx = 1.9
    xs = [i * dx for i in range(6)]
    yT, yB = 3.55, 1.45
    fills = {C_NORM: "#F1EEF8", C_DONE: "#EAF4EA"}
    top = [("IDLE", C_NORM), ("ATMOS\nCHECK\u2020", C_NORM), ("UNBOLT", C_NORM), ("HEAD\nOPEN", C_NORM),
           ("OPEN", C_DONE)]
    bot = [("CLOSED", C_DONE), ("AWAIT\nSIGN-OFF", C_NORM), ("LEAK\nTEST", C_NORM), ("BOLT", C_NORM),
           ("HEAD\nCLOSE", C_NORM), ("GASKET", C_NORM)]
    for x, (t, c) in zip(xs, top):
        box(ax, x, yT, t, c, fills[c])
    for x, (t, c) in zip(xs, bot):
        box(ax, x, yB, t, c, fills[c])
    up = H / 2 + 0.24
    g_top = ["start", "gas_ok \u2227\ne > 0", "e = 0 \u2227\nconfirm", "head_locked\n/ \u03c1 \u2190 \u2205"]
    for i, g in enumerate(g_top):
        arrow(ax, (xs[i] + W / 2 + 0.04, yT), (xs[i + 1] - W / 2 - 0.04, yT))
        lab(ax, (xs[i] + xs[i + 1]) / 2, yT + up, g)
    g_bot = {5: "confirm", 4: "head_aligned \u2227 gas_ok\n/ v \u2190 0, \u2113 \u2190 0", 3: "v = N",
             2: "leak_ok /\n\u2113 \u2190 1", 1: "confirm\n/ \u03c1 \u2190 \u2205"}
    for i in (5, 4, 3, 2, 1):
        arrow(ax, (xs[i] - W / 2 - 0.04, yB), (xs[i - 1] + W / 2 + 0.04, yB))
        lab(ax, (xs[i] + xs[i - 1]) / 2, yB + up, g_bot[i])
    # counter self-loops
    arrow(ax, (xs[2] - 0.28, yT + H / 2), (xs[2] + 0.28, yT + H / 2), rad=-1.6)
    lab(ax, xs[2], yT + H / 2 + 0.62, "torque_ok \u2227 phys_ok / e \u2190 e \u2212 1")
    arrow(ax, (xs[3] - 0.28, yB - H / 2), (xs[3] + 0.28, yB - H / 2), rad=1.6)
    lab(ax, xs[3], yB - H / 2 - 0.70, "e < N \u2227 phys_ok / e \u2190 e + 1\n"
        "e = N \u2227 torque_ok \u2227 angle_ok \u2227 phys_ok / v \u2190 v + 1")
    # ATMOS CHECK -> GASKET when the drum is already open (e = 0): lane above the top row
    yL1, yL2 = yT + 1.12, yT + 1.42
    line(ax, [(xs[1] + 0.30, yT + H / 2), (xs[1] + 0.30, yL2), (xs[5], yL2)])
    arrow(ax, (xs[5], yL2), (xs[5], yB + H / 2 + 0.04))
    lab(ax, xs[4] - 0.1, yL2 + 0.17, "e = 0 (drum open)")
    # CLOSED -> ATMOS CHECK for the next cycle: lane round the left side
    line(ax, [(xs[0] - W / 2, yB), (xs[0] - 1.0, yB), (xs[0] - 1.0, yL1), (xs[1] - 0.30, yL1)])
    arrow(ax, (xs[1] - 0.30, yL1), (xs[1] - 0.30, yT + H / 2 + 0.04))
    ax.text(xs[0] - 1.0, (yB + yT) / 2, "start (next cycle)", rotation=90, ha="center", va="center", fontsize=7.0,
            color=MUTE, zorder=5, bbox=dict(fc="white", ec="none", pad=1.0))
    # OPEN -> IDLE after decoking: lane between the rows
    yM = (yT + yB) / 2 + 0.08
    line(ax, [(xs[4], yT - H / 2), (xs[4], yM), (xs[0], yM)])
    arrow(ax, (xs[0], yM), (xs[0], yT - H / 2 - 0.04))
    lab(ax, (xs[1] + xs[2]) / 2 + 0.25, yM + 0.17, "start (after decoking)")
    # interlock modes
    yH, yE = -0.25, -0.98
    box(ax, xs[2], yH, "HOLD", C_HOLD, "#FBF1E3")
    box(ax, xs[2], yE, "ESD SAFE", C_ESD, "#F8E9E7")
    for y, col, lin, lout in ((yH, C_HOLD, "\u00acgas_ok in UNBOLT or BOLT",
                               "gas_ok \u2227 confirm: back to the interrupted mode \u03c1"),
                              (yE, C_ESD, "esd in any mode",
                               "reset \u2227 \u00acesd: to IDLE (resume via ATMOS CHECK)")):
        arrow(ax, (xs[2] - W / 2 - 0.85, y), (xs[2] - W / 2 - 0.04, y), col=col, ls="--")
        lab(ax, xs[2] - W / 2 - 0.92, y, lin, col=col, ha="right")
        arrow(ax, (xs[2] + W / 2 + 0.04, y), (xs[2] + W / 2 + 0.85, y), col=col, ls="--")
        lab(ax, xs[2] + W / 2 + 0.92, y, lout, col=col, ha="left")
    fd = V2["v2_full"]["12"]; asp = V2["v2_as_specified"]["12"]
    lab(ax, -1.2, -1.42,
        "e = bolts engaged, v = bolts verified, \u2113 = leak test passed, \u03c1 = interrupted operating mode (never a rest or abnormal mode).\n"
        "\u2020 After an interruption ATMOS CHECK routes to UNBOLT, HEAD OPEN, BOLT, LEAK TEST or AWAIT SIGN-OFF (Table B.1).  "
        "phys_ok = independent\nconfirmation of bolt engagement or removal.  Exhaustive check, N = 12: %d reachable states, %d transitions, all invariants, "
        "progress and recovery\nproperties hold; without the resume rule %d of %d states deadlock."
        % (fd["states"], fd["transitions"], asp["L1_failing_states"], asp["states"]),
        ha="left", va="top", size=6.2)
    save(fig, "figure3_state_machine")


# ---------------------------------------------------------------- Fig. A.1
def figA1():
    M = RR["R4_monte_carlo"]
    run, boot, seeds = M["running"], M["bootstrap"], M["seed_replicates"]["summary"]
    cols = {"1 head": "#7B5EA7", "A 4 heads": "#D08A2E", "B 4 heads + 4 channels": "#2E7D6E"}
    fig, axs = plt.subplots(1, 3, figsize=(7.4, 2.55))
    nF = M["n"]
    for c, col in cols.items():
        n = run[c]["n"]
        for ax, key, cik in ((axs[0], "median", "median_ci95"), (axs[1], "p95", "p95_ci95")):
            ref = boot[c][key]
            ax.plot(n, [100 * (v / ref - 1) for v in run[c][key]], color=col, lw=1.1, label=c)
            lo, hi = boot[c][cik]
            ax.fill_between([n[0], nF], 100 * (lo / ref - 1), 100 * (hi / ref - 1), color=col, alpha=0.18, lw=0)
            sm = seeds[c][key]
            ax.errorbar([nF * 1.25], [100 * (sm["mean"] / ref - 1)],
                        yerr=[[100 * (sm["mean"] - sm["min"]) / ref], [100 * (sm["max"] - sm["mean"]) / ref]],
                        fmt="o", ms=2.5, color=col, lw=0.9, capsize=2)
        if c != "1 head":
            axs[2].plot(n, run[c]["p_le_2.5h"], color=col, lw=1.1, label=c)
            lo, hi = boot[c]["p_ci95"]
            axs[2].fill_between([n[0], nF], lo, hi, color=col, alpha=0.18, lw=0)
            sm = seeds[c]["p_le_2.5h"]
            axs[2].errorbar([nF * 1.25], [sm["mean"]], yerr=[[sm["mean"] - sm["min"]], [sm["max"] - sm["mean"]]],
                            fmt="o", ms=2.5, color=col, lw=0.9, capsize=2)
    for ax, t, yl in ((axs[0], "(a) median bolting time", "deviation from n = 20,000 (%)"),
                      (axs[1], "(b) 95th percentile", "deviation from n = 20,000 (%)"),
                      (axs[2], "(c) P(bolting \u2264 2.5 h)", "probability")):
        ax.set_xscale("log"); ax.set_xlabel("number of samples n"); ax.set_ylabel(yl, fontsize=7)
        ax.set_title(t, fontsize=8, loc="left"); ax.grid(alpha=0.25, lw=0.4)
        ax.axvline(nF, color=MUTE, lw=0.6, ls=":")
        ax.set_xlim(80, nF * 1.6)
    for ax in axs[:2]:
        ax.axhline(0, color=MUTE, lw=0.5)
        ax.set_ylim(-6, 12)
    axs[2].set_ylim(0.68, 1.01)
    axs[0].legend(fontsize=6.2, frameon=False, loc="upper right")
    fig.tight_layout(w_pad=1.0)
    save(fig, "figureA1_mc_convergence")


if __name__ == "__main__":
    fig3()
    figA1()
    print("saved figure3_state_machine, figureA1_mc_convergence")
