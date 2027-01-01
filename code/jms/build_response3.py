# -*- coding: utf-8 -*-
"""Point-by-point record of how the third pre-submission review (corrections A-E) was addressed;
numbers from revision3_results.json, revision2_results.json and plc_verify2_results.json.
Writes PABHS_JMS_Response_to_Feedback_Round3.docx to the package folder.

    python jms/build_response3.py
"""
import io
import json
import os

from docx import Document
from docx.shared import Inches, Pt

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("PABHS_OUT", r"C:\Users\Leon\Downloads\PABHS_JMS")
R2 = json.load(io.open(os.path.join(HERE, "revision2_results.json"), encoding="utf-8"))
R3 = json.load(io.open(os.path.join(HERE, "revision3_results.json"), encoding="utf-8"))
V2 = json.load(io.open(os.path.join(HERE, "plc_verify2_results.json"), encoding="utf-8"))
H1, H2, H3, H4 = (R3[k] for k in ("H1_robust_allocation", "H2_elastic", "H3_shared_air", "H4_controller"))
CF = H1["confirmation"]
F, REC = CF["F (revision 2)"], H1["recommended"]
B = CF["B (uniform)"]
RK = H2["robust_allocation_with_k_passes"]
TP = H2["throughput_vs_check_passes"]
AIR = H3["results"]
M1X, M3X = "M1 events, assumed variation (lognormal, CV 0.15)", "M3b events, empirical variation (incl. induced anomalies)"
CELL = R2["G5_preload"]["farias"]["heldout_prediction"]["cell (all four factors known)"]
CLS = R2["G5_preload"]["farias"]["heldout_prediction"]["friction class only"]
E = H2["cases"]
KS, KM, KC, KG = H2["kernels"]
e = lambda k, c, f, lab="interaction only": E[k][c][lab][f]
C8, C4, C1 = "48-bolt head, 8 heads (F)", "48-bolt head, 4 heads (B)", "48-bolt head, 1 head"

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


P("Response to pre-submission feedback, round 3 (corrections A\u2013E)", bold=True)
P("Manuscript: Throughput-constrained design and formal verification of automated multi-tool "
  "assembly systems: a pressure-vessel closure case study. New computations are in "
  "jms/revision3_analyses.py (H1\u2013H4) and jms/plc_verify2.py; every number below is read from "
  "their outputs.", after=12)

item("A. Configuration F reaches only 0.94 under M2 and M3b although Eq. (17) requires 0.95; "
     "find the lowest-cost configuration meeting 0.95 under all models, or describe F as "
     "near-robust.",
     "Both were done. The robust form of Eq. (17) (smallest attainment over six models \u2265 0.95: "
     "expected-delay model with independent and correlated inputs, and M1, M2, M3a, M3b) was "
     "solved over all %s pattern-preserving allocations on one set of draws, and the cheapest "
     "candidates were re-evaluated on %s independent parameter samples with new event draws to "
     "guard against selection bias. The solution, the same for \u03b1 = 0.25, 0.5 and 1, is "
     "allocation R: F plus a second transfer channel on the top head (bottom 8 heads + 2 "
     "channels, top 4 + 2, inlet 1 + 1), cost %.1f units (14%% below B), worst-case attainment "
     "%.3f in the search draws and %.3f on the confirmation draws. F's worst case is %.3f and %.3f, "
     "more than two Monte Carlo standard errors below 0.95, so F is now described as "
     "near-robust (Section 5.13). R replaces F as the recommendation in the abstract, Section "
     "6.1, Section 8, the conclusions, the highlights and the cover letter; Fig. 12 shows R and "
     "the worst-case Pareto front. Complete operation with R: %.2f h (90%% interval %.2f\u2013%.2f h)."
     % ("{:,}".format(H1["n_allocations"]), "{:,}".format(H1["n_samples_per_replicate"]), REC["cost"], min(REC["search"].values()),
        REC["confirmation_min"], F["search_min"], F["confirmation_min"],
        H1["recommended_complete_operation"]["median_h"], H1["recommended_complete_operation"]["p05_h"],
        H1["recommended_complete_operation"]["p95_h"]))

item("B. Test elastic interaction for configuration F (eight heads on the bottom flange): minimum "
     "final preload, preload CV, required check passes, effect of additional passes on "
     "throughput, sensitivity to shared pneumatic capacity; add the eight-head configuration to "
     "Table 10.",
     "Done (Section 5.15, two new paragraphs; Fig. 14 extended to four panels). Eight heads on "
     "the 48-bolt head give the same preload as one or four heads under the stiff and moderate "
     "kernels (lowest after the star passes %.2f and %.2f of target, one check pass to 98%%). "
     "Compliant gasketed kernel: lowest after the star passes %.2f (eight heads) vs %.2f (four), "
     "after two check passes %.2f vs %.2f, four check passes needed in both cases. Flange-wide "
     "coupling: eight heads are better (%.2f vs %.2f vs %.2f for one head; %d vs %d vs %d passes). "
     "With nut-factor scatter the preload CV after two check passes is %.3f\u2013%.3f (eight heads) "
     "vs %.3f\u2013%.3f (four heads). Throughput with k check passes on every flange (worst of six "
     "models): R %.2f/%.2f/%.2f/%.2f for k = 1\u20134, F %.2f/%.2f/%.2f/%.2f, B \u2264 %.2f. A joint "
     "needing three passes raises the cheapest robust allocation to %.0f units; four passes to "
     "%.0f units (eight heads on both head flanges; worst case %.3f search, %.3f confirmation). "
     "Shared air: with a drum-wide supply for K tools at full speed, R keeps 0.95 under M1 and "
     "M3b for K \u2265 %d (of 13), falls to %.2f (M3b) at K = 10 and %.2f at K = 8; F misses 0.95 "
     "under M3b even at full supply (%.3f); B at any supply. Table 10 gains an eight-head row, "
     "and the rows on elastic interaction, synchronisation loss, air supply and interlock logic "
     "now name B and R, the eight-head carriage and the minimum air supply."
     % (e(KS, C8, "after_star_min"), e(KM, C8, "after_star_min"), e(KC, C8, "after_star_min"),
        e(KC, C4, "after_star_min"), e(KC, C8, "after_2_checks_min"), e(KC, C4, "after_2_checks_min"),
        e(KG, C8, "after_star_min"), e(KG, C4, "after_star_min"), e(KG, C1, "after_star_min"),
        e(KG, C8, "check_passes_to_98pct"), e(KG, C4, "check_passes_to_98pct"), e(KG, C1, "check_passes_to_98pct"),
        min(e(k, C8, "after_2_checks_cv", "with nut-factor scatter") for k in H2["kernels"]),
        max(e(k, C8, "after_2_checks_cv", "with nut-factor scatter") for k in H2["kernels"]),
        min(e(k, C4, "after_2_checks_cv", "with nut-factor scatter") for k in H2["kernels"]),
        max(e(k, C4, "after_2_checks_cv", "with nut-factor scatter") for k in H2["kernels"]),
        TP["R|1"]["P_min"], TP["R|2"]["P_min"], TP["R|3"]["P_min"], TP["R|4"]["P_min"],
        TP["F|1"]["P_min"], TP["F|2"]["P_min"], TP["F|3"]["P_min"], TP["F|4"]["P_min"], TP["B|1"]["P_min"],
        RK["3"]["min_cost_robust"]["cost"], RK["4"]["min_cost_robust"]["cost"],
        RK["4"]["min_cost_robust"]["P_min_search"], RK["4"]["min_cost_robust"]["P_min_confirmation"],
        H3["min_K_for_0.95"]["R"], AIR["R|K10"][M3X]["p_le_2.5h"], AIR["R|K8"][M3X]["p_le_2.5h"],
        AIR["F|K13"][M3X]["p_le_2.5h"]))

item("C. State the 3.3% as a mean absolute percentage error and give the 15.7% friction-class "
     "result alongside it in the abstract.",
     "Done. Abstract: \u201ccalibrated nut factors predict held-out preload with %.1f%% mean "
     "absolute percentage error when process conditions are known, %.1f%% when only friction class "
     "is known\u201d. The conclusions and cover letter use the same wording; Section 5.16 already "
     "reported MAE, RMSE and MAPE for both calibrations." % (CELL["MAPE_pct"], CLS["MAPE_pct"]))

item("D. Appendix B sets e = N on HEAD CLOSE \u2192 BOLT from head alignment and gas clearance, "
     "which contradicts I9; clarify, align table, invariants and implementation, and repeat the "
     "verification.",
     "Correct, and it was a defect, not a documentation slip. I9 had been checked only in the "
     "tool-motion modes, so the reset in HEAD CLOSE was not seen. Changes: (1) I9 is now checked "
     "on every transition in every mode, with a counter allowed to change only with independent "
     "physical confirmation and by at most one bolt per scan (resetting the verified count to "
     "zero is an invalidation and allowed); (2) new invariant I11: a bolt is torque-verified "
     "only when all N bolts are confirmed engaged; (3) new correction engage_confirm: HEAD CLOSE "
     "\u2192 BOLT leaves e = 0, each bolt is counted as engaged in BOLT on its own phys_ok, torque "
     "verification starts only at e = N, and an interrupted bolting resumes in BOLT with both "
     "counters retained. The generalised I9 flags the old transition in v1 as well, so it is "
     "reported as a sixth v1 defect (Section 5.9). Verification repeated for N = 4, 8, 12, 32, 48: "
     "all eleven invariants and L1, L2, P1\u2013P3 hold; %d states and %s transitions at N = 12, "
     "%d and %s at N = 48; progress bound now B(N) = 2N + 7 (%d scans at N = 48); recovery from "
     "all %d HOLD/ESD states at N = 48; all %d mutants (13 earlier + engage_confirm) detected; "
     "|S|(N) = %dN + %d exact for N = 1\u201316; %d Moore classes at N = 12, no two modes "
     "mergeable. Table B.1 (new BOLT engagement row, resume-bolting row, HEAD CLOSE update), "
     "Fig. 3, Section 4.7, Table 7 and Table B.2 were regenerated from the same code."
     % (V2["v2_full"]["12"]["states"], "{:,}".format(V2["v2_full"]["12"]["transitions"]),
        V2["v2_full"]["48"]["states"], "{:,}".format(V2["v2_full"]["48"]["transitions"]),
        V2["v2_full"]["48"]["P1_bound_scans"], V2["v2_full"]["48"]["P2_states_checked"], len(V2["mutants"]),
        H4["closed_form_total"]["slope"], H4["closed_form_total"]["intercept"], H4["moore_classes_N12"]))

item("E. Section 4.13 says no public Al Assadi dataset was located, but the repository is public "
     "(CC BY 4.0).",
     "Corrected. The repository github.com/AAAipa/dataset_unfastening was checked (licence "
     "CC-BY-4.0; README; one record inspected): torque, angle and time series of M4\u2013M8 screw "
     "unfastening operations, manual and robot-based, labelled releasable or not releasable, "
     "with no preload. Section 4.13 now cites it as a dataset reference and explains that it "
     "was left outside the benchmarking scope (no preload; labels concern releasability, not "
     "tightening step-time variability) and that it suits a learned detector of seized or "
     "fouled nuts in the unbolting phase (Section 6.3).")

item("Highlights: revise the third highlight.",
     "Now: \u201cPer-flange allocation meets the target \u226595% of the time in every model, 14% "
     "cheaper\u201d (83 characters).")
item("Cover letter: minor claim corrections.",
     "The findings paragraph now states the robust allocation and its confirmation on "
     "independent draws, mentions that F falls just short, gives both MAPE values, the "
     "eight-head preload result and the compliant-joint limitation, and names the "
     "engagement-counter defect.")
item("Length: consider moving secondary engineering analyses to supplementary material.",
     "Not done in this round; the manuscript is about 18,000 words including references and "
     "tables. Candidates for an online supplement, if the editor asks, are Section 4.6/5.8 "
     "(head manipulator), Section 5.10 with Table 8 and Fig. 10 (FMEA), Appendix A and Table "
     "B.2.")
item("Verify that GitHub release v1.2.0 and the Zenodo archive contain the new scripts.",
     "Release v1.2.0 is staged locally with all scripts of rounds 2 and 3 (revision2_analyses.py, "
     "revision3_analyses.py, plc_verify2.py, benchmark preprocessing, figure and build scripts, "
     "results JSON); it is published to GitHub and Zenodo only after the author's approval, and "
     "the cover letter cites the concept DOI, which resolves to the latest version.")

os.makedirs(OUT, exist_ok=True)
path = os.path.join(OUT, "PABHS_JMS_Response_to_Feedback_Round3.docx")
d.save(path)
print("saved", path)
