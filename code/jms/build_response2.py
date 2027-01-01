# -*- coding: utf-8 -*-
"""Point-by-point record of how the two pre-submission reviews were addressed (numbers from the
revision outputs). Writes PABHS_JMS_Response_to_Feedback.docx to the package folder.

    python jms/build_response2.py
"""
import io
import json
import os

from docx import Document
from docx.shared import Inches, Pt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.environ.get("PABHS_OUT", r"C:\Users\Leon\Downloads\PABHS_JMS")
R2 = json.load(io.open(os.path.join(HERE, "revision2_results.json"), encoding="utf-8"))
V2 = json.load(io.open(os.path.join(HERE, "plc_verify2_results.json"), encoding="utf-8"))
G1, G2, G3, G4, G5, G7, G8 = (R2[k] for k in ("G1_framework", "G2_allocation", "G3_des", "G4_elastic",
                                               "G5_preload", "G7_consistency", "G8_controller_v2"))
FA = G2["allocation_F"]["evaluation"]
GM = G3["models"]
PB = {k.split(" ")[0]: GM[k]["B"]["p_le_2.5h"] for k in GM}
PF = {k.split(" ")[0]: v["p_le_2.5h"] for k, v in FA.items() if "p_le_2.5h" in v}
CELL = G5["farias"]["heldout_prediction"]["cell (all four factors known)"]
CLS = G5["farias"]["heldout_prediction"]["friction class only"]

d = Document()
st = d.styles["Normal"]; st.font.name = "Times New Roman"; st.font.size = Pt(11)
for s in d.sections:
    s.left_margin = s.right_margin = s.top_margin = s.bottom_margin = Inches(1.0)


def P(t, bold=False, italic=False, after=6):
    p = d.add_paragraph(); p.paragraph_format.space_after = Pt(after)
    r = p.add_run(t); r.bold = bold; r.italic = italic


def item(comment, response):
    P(comment, italic=True, after=2)
    P(response, after=10)


P("Response to pre-submission feedback", bold=True)
P("Manuscript: Throughput-constrained design and formal verification of automated multi-tool "
  "assembly systems: a pressure-vessel closure case study. Every number below is produced by "
  "the released scripts (jms/revision2_analyses.py, jms/plc_verify2.py).", after=12)

P("Feedback 1", bold=True)
item("Reposition as a general manufacturing-systems methodology; new title.",
     "Title changed as suggested. Abstract, keywords, introduction (contributions i\u2013vii), "
     "related-work gap and conclusions rewritten around configuration, resource allocation, "
     "bottleneck migration and verification; the closure is presented as the case study.")
item("Generalised framework T(N, r, c, p), bottleneck migration, 20\u201330 configurations.",
     "New Sections 4.9 and 5.12, Eqs. (15)\u2013(16), Fig. 11. The bottom head migrates from "
     "bolting-bound to supporting-bound at configuration B (%.2f h vs T_s %.2f h). %d synthetic "
     "configurations (N = 16\u201364, r = 1\u20138, c \u2208 {1, r}): 13 tool-bound, 3 transfer-heavy, 19 "
     "supporting-bound; analytic surrogate within %.1f%% of Monte Carlo; transfer overtakes tool "
     "work only beyond r/c \u2248 %.1f."
     % (G1["case_bottom_head"]["B 4 heads, 4 channels"]["bottom_bolting_h"], G1["supporting_ops_median_h"],
        G1["n_synthetic"], 100 * G1["surrogate_max_abs_rel_err"],
        G1["transfer_overtakes_tool_work_when_r_over_c_exceeds"]))
item("Per-flange cost-constrained optimisation with the candidate head counts given; "
     "cost\u2013throughput trade-off in Section 8.",
     "New Sections 4.10 and 5.13, Eq. (17), Fig. 12; %s allocations evaluated with common random "
     "numbers. Expected-delay optimum costs %.1f units but attains only %.2f under the "
     "discrete-event simulation; the allocation feasible under event-level simulation (F: 8 heads "
     "+ 2 channels bottom, 4 + 1 top, 1 + 1 inlet) costs %.0f vs %.0f for uniform B (%.0f%% less). "
     "Section 8 now gives B = 12 + 12\u03b1 and F = 13 + 4\u03b1 normalised units."
     % ("{:,}".format(G2["n_configurations"]),
        G2["results"]["baseline|pattern-preserving|0.50"]["min_cost_feasible"]["cost"],
        G2["des_M1"]["checked"]["analytic optimum"]["P"], G2["allocation_F"]["cost_alpha0.5"],
        G2["allocation_F"]["cost_uniform_B"],
        100 * (1 - G2["allocation_F"]["cost_alpha0.5"] / G2["allocation_F"]["cost_uniform_B"])))
item("Discrete-event simulation with individual retries/operator events, per-bolt variation, "
     "synchronisation, carousel contention and shared air; compare with the expected-delay "
     "model; bootstrap intervals measure numerical uncertainty only.",
     "New Sections 4.11 and 5.14, Fig. 13. B's attainment falls from %.2f (expected-delay) to "
     "%.2f (M1) and %.2f (M2); synchronisation is the cause (no effect for one head). Shared air "
     "for two tools: B median %.2f h, P %.2f. The ranking of medians holds under every model. "
     "Bootstrap caveat added to Sections 4.4 and Appendix A."
     % (PB["M0"], PB["M1"], PB["M2"], G3["shared_air_two_tools_median_h"]["B"],
        G3["shared_air_two_tools_B_p_le_2.5h"]))
item("Elastic interaction: sequential vs simultaneous vs two-pass vs optimised; preload "
     "uniformity and cycle time; configuration B needs physical qualification.",
     "New Sections 4.12 and 5.15, Eq. (18), Fig. 14. Simultaneous heads 90\u00b0 apart equal the "
     "single-head legacy star for local kernels (difference 0); reduced-pass sequences lower the "
     "minimum preload; a compliant gasketed joint needs 4\u20135 check passes, which would push B to "
     "%.2f h (P %.2f). Qualification row added to Table 10."
     % (R2["G4_check_pass_cost"]["4"]["B_median_h"], R2["G4_check_pass_cost"]["4"]["B_p_le_2.5h"]))
item("FSM issues: HEAD CLOSE\u2192BOLT gas check; HEAD OPEN\u2192OPEN lock confirmation; ESD "
     "overwrites \u03c1; counters on commanded actions; liveness only reachability \u2014 add "
     "progress/recovery, redo mutation and exhaustive tests.",
     "All five confirmed and fixed (controller v2; Section 5.9, Fig. 3, Tables 7, B.1, B.2). New "
     "inputs head_locked and phys_ok (11 inputs, 2048 vectors), invariants I1\u2013I10, bounded "
     "progress P1 (B(N) = N + 7), recovery P2, alternation P3. The new properties also exposed a "
     "further v1 defect: after an interrupted opening, re-closing became unreachable except via "
     "an idle ESD. v2 passes everything for N = 4, 8, 12, 32, 48 (e.g. %d states / %s transitions "
     "at N = 48); all 13 mutants detected; |S| = 14N + 70 exact for N = 1\u201316."
     % (V2["v2_full"]["48"]["states"], "{:,}".format(V2["v2_full"]["48"]["transitions"])))
item("Nut factor: lognormal or truncated distribution, compare with normal.",
     "Section 5.7: fraction outside \u00b110% differs by \u2264 0.4 percentage points for CV_K \u2264 0.20; "
     "no non-positive K drawn under the normal model.")
item("B's complete operation is 3.68 h, not 3.43 h; correct abstract, discussion, conclusions.",
     "Corrected throughout: B %.2f h (90%% interval %.2f\u2013%.2f h), F %.2f h; 3.43 h is now "
     "attributed only to the unqualified configurations D/E (Section 5.5)."
     % (G7["B_full_total_h"]["median"], G7["B_full_total_h"]["p05"], G7["B_full_total_h"]["p95"],
        FA["complete operation (analytic)"]["median_h"]))
item("Make the 98%\u219292% drop under correlated inputs prominent.",
     "Section 5.6 now opens with it and states that 0.92 is below the 0.95 a design would require.")
item("Recompute coverage (5.11) for the recommended architecture.",
     "Table 9 gains a column for B; coverage is %.2f for B against %.2f for the one-head baseline."
     % (G7["B_coverage"], 0.94))
item("4.6 promises an overhung-moment analysis that 5.8 lacks.",
     "Section 4.6 defines M_o = M_h g e; Section 5.8 quantifies it for e = 1\u20133 m (e.g. 10 t at "
     "2 m = 196 kN\u00b7m) and states that the moment, not the lift force, likely governs the structure.")
item("Separate abstract logic properties from physical safety (5.9/6.5).",
     "Added to both sections: verified properties hold given truthful inputs; sensing coverage, "
     "diagnostics and SIL are outside the model check.")
item("Do not imply the servicing envelope justifies shortening safety checks.",
     "Section 5.5 rewritten: atmosphere confirmation and leak test keep their durations; only head "
     "handling and gasket work are design variables (2 min left with B, 16 min with C, against "
     "73 min assumed), so a 2.5 h complete operation is not a realistic target.")
item("Cover letter emphasising configuration, resource allocation, bottleneck migration.",
     "Rewritten accordingly (PABHS_JMS_Cover_Letter.docx).")
item("Verify release v1.1.0 contains the scripts.",
     "Checked (see the accompanying report); the revision scripts are staged for release v1.2.0, "
     "cited in the Data availability statement.")

P("Feedback 2", bold=True, after=6)
item("Farias torque/force benchmark: K = T/(Fd), lognormal calibration, held-out prediction, "
     "MAE/RMSE/coverage.",
     "Sections 4.13(a) and 5.16, Fig. 15. Held-out replicate 3 (n = %d): per-condition "
     "calibration MAE %.1f kN, RMSE %.1f kN, MAPE %.1f%%; per-friction-class MAE %.1f kN, RMSE "
     "%.1f kN, MAPE %.1f%%; 90%% intervals covered all tests (noted as uninformative at n = 16). "
     "Measured K (0.136 / 0.228) brackets the assumed 0.16\u20130.20."
     % (CELL["n_test"], CELL["MAE_kN"], CELL["RMSE_kN"], CELL["MAPE_pct"], CLS["MAE_kN"],
        CLS["RMSE_kN"], CLS["MAPE_pct"]))
item("West & Deuse screw-driving benchmark: multipliers t/median(normal), scenario M3 vs M1/M2, "
     "ranking stability; do not use induced fault rates as failure rates.",
     "Sections 4.13(b) and 5.14. %s operations; control-group CV %.2f, all-operations CV %.2f. "
     "B attains %.2f (M3a) and %.2f (M3b); F %.2f and %.2f. Median ranking holds under every "
     "model; per-cycle B-faster-than-A 90\u201391%%. Induced-fault rejection rates explicitly not used."
     % ("{:,}".format(G3["empirical_multipliers"]["all_n"]), G3["empirical_multipliers"]["normal_cv"],
        G3["empirical_multipliers"]["all_cv"], PB["M3a"], PB["M3b"], PF["M3a"], PF["M3b"]))
item("Al Assadi et al. (JMS 2022) for fault handling.",
     "Cited in Sections 2.3 and 4.13; no public dataset was found, so it is not used as a benchmark.")
item("M72 study (Braithwaite & Mehmanparast 2019) as elastic benchmark.",
     "Sections 4.12 and 5.15, Fig. 14a: k\u2081 fitted to the 5%% maximum reproduces the bolt-by-bolt "
     "pattern within %.2f percentage points. The study's tables were images, so the comparison "
     "uses the values stated in its text (stated in the caption)."
     % G4["benchmark_M72"]["max_abs_dev_from_published_pct_points"])
item("New Sections 4.9 (benchmark protocol), 5.12, 5.13, 6.7; keep subsystem benchmarking distinct "
     "from validation.",
     "Benchmark protocol is Section 4.13 (4.9\u20134.12 hold the framework, allocation, DES and "
     "elastic models); results 5.12\u20135.16; Section 6.7 'Generalisability and validation limits' "
     "states the benchmarks test sub-model structure only.")

d.save(os.path.join(OUT, "PABHS_JMS_Response_to_Feedback.docx"))
print("saved", os.path.join(OUT, "PABHS_JMS_Response_to_Feedback.docx"))
