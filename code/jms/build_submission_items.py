# -*- coding: utf-8 -*-
"""Journal of Manufacturing Systems submission items (numbers from the model outputs):
highlights, cover letter and figure files.

    python jms/build_submission_items.py
"""
import io
import json
import os
import shutil

from docx import Document
from docx.shared import Inches, Pt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.environ.get("PABHS_OUT", r"C:\Users\Leon\Downloads\PABHS_JMS")
R = json.load(io.open(os.path.join(ROOT, "pabhs_results.json"), encoding="utf-8"))
V = json.load(io.open(os.path.join(ROOT, "plc_verify_results.json"), encoding="utf-8"))
RR = json.load(io.open(os.path.join(HERE, "revision_results.json"), encoding="utf-8"))
O = R["optimisation"]
b1 = R["cycle"]["1 head, parallel flanges"]["bolting_total"]["median"]
OB = O["B + 4 transfer channels"]
TITLE = ("Throughput-constrained design and formal verification of automated multi-tool "
         "assembly systems: a pressure-vessel closure case study")
SM, MC, E5 = RR["R3_state_machine"], RR["R4_monte_carlo"], RR["R5_equations"]
MB = MC["bootstrap"]["B 4 heads + 4 channels"]
R2 = json.load(io.open(os.path.join(HERE, "revision2_results.json"), encoding="utf-8"))
V2 = json.load(io.open(os.path.join(HERE, "plc_verify2_results.json"), encoding="utf-8"))
FA = R2["G2_allocation"]["allocation_F"]
P_F = [v["p_le_2.5h"] for v in FA["evaluation"].values() if "p_le_2.5h" in v]
GM = R2["G3_des"]["models"]
P_B_DES = [GM[k]["B"]["p_le_2.5h"] for k in GM if not k.startswith("M0")]
SAVE = 1 - FA["cost_alpha0.5"] / FA["cost_uniform_B"]
PRE = R2["G5_preload"]["farias"]["heldout_prediction"]["cell (all four factors known)"]
PRE_CLS = R2["G5_preload"]["farias"]["heldout_prediction"]["friction class only"]
R3 = json.load(io.open(os.path.join(HERE, "revision3_results.json"), encoding="utf-8"))
REC = R3["H1_robust_allocation"]["recommended"]
SAVE_R = 1 - REC["cost"] / FA["cost_uniform_B"]
R_ALL = list(REC["search"].values()) + list(REC["confirmation"].values())


def new_doc():
    d = Document()
    st = d.styles["Normal"]
    st.font.name = "Times New Roman"; st.font.size = Pt(11)
    st.paragraph_format.space_after = Pt(8); st.paragraph_format.line_spacing = 1.15
    for s in d.sections:
        s.left_margin = s.right_margin = s.top_margin = s.bottom_margin = Inches(1.0)
    d.core_properties.author = "Leon Sandler"
    return d


def P(d, t, bold=False, after=8, italic=False):
    p = d.add_paragraph(); p.paragraph_format.space_after = Pt(after)
    r = p.add_run(t); r.bold = bold; r.italic = italic
    return p


os.makedirs(OUT, exist_ok=True)

# ------------------------------------------------------------------ highlights
HL = [
    "Cycle-time framework shows the bottleneck migrating as tools and feeders are added",
    "Event-level simulation: synchronized heads make expected-delay models optimistic",
    "Per-flange allocation meets the target \u226595%% of the time in every model, %.0f%% cheaper"
    % (100 * SAVE_R),
    "Public torque\u2013preload data confirm nut-factor scatter, not tool accuracy, governs",
    "Progress and recovery checks found a re-closing trap that reachability checks missed",
]
for h in HL:
    assert len(h) <= 85, (len(h), h)
d = new_doc()
P(d, "Highlights", bold=True)
for h in HL:
    d.add_paragraph(h, style="List Bullet")
d.save(os.path.join(OUT, "PABHS_JMS_Highlights.docx"))

# ------------------------------------------------------------------ cover letter
d = new_doc()
for line in ("Leon Sandler", "Independent Researcher", "Northbrook, Illinois, USA",
             "sandler.leon@gmail.com | ORCID 0009-0007-4584-808X"):
    P(d, line, after=0)
P(d, "", after=4)
P(d, "The Editor-in-Chief", after=0)
P(d, "Journal of Manufacturing Systems", after=12)
P(d, "Dear Editor,")
P(d, "I am submitting the manuscript \u201c%s\u201d for consideration as a research paper in the "
  "Journal of Manufacturing Systems." % TITLE)
P(d, "The manuscript addresses a general manufacturing-systems problem: how to configure an "
  "automated multi-tool assembly station before it exists \u2014 how many parallel tools and "
  "material-transfer channels each station needs, how they should be allocated between "
  "fixtures under a cost constraint, where the bottleneck moves as resources are added, and "
  "whether the coordinating logic is safe and live. It develops a cycle-time framework, a "
  "cost-constrained resource allocation, a discrete-event simulation and an exhaustive "
  "verification method for these questions and tests them on a 92-bolt, three-flange "
  "pressure-vessel closure.")
P(d, "The main findings are these. As torque heads are added, the bottleneck migrates from tool "
  "work to fastener transfer and then to supporting operations; the framework reproduces this "
  "migration across 35 synthetic configurations. One head per flange needs a median %.1f h "
  "against a 2.5 h bolting target. Four heads with a transfer channel each meet the target in "
  "%.0f%% of samples under an expected-delay model but in only %.0f\u2013%.0f%% once retries, "
  "reviews and per-bolt variation are simulated as individual events, because each station "
  "waits for its slowest head. The cheapest per-flange allocation that meets it in at least "
  "95%% of samples under every variability model attains %.0f\u2013%.0f%%, confirmed on "
  "independent draws, at %.0f%% lower equipment cost; an allocation half a unit cheaper falls "
  "just short in the two most pessimistic models, and the paper reports it as such. On public "
  "data, calibrated nut factors predict held-out bolt preload with a mean absolute percentage "
  "error of %.1f%% when process conditions are known and %.1f%% when only the friction class is "
  "known, and a bolt-interaction model reproduces a published flange study; in that model "
  "eight simultaneous heads preserve preload uniformity, but a compliant gasketed joint would "
  "need check passes that no allocation of the recommended size absorbs. Verification with progress and recovery properties found and "
  "removed defects that a reachability check had missed, including a trap that made re-closing "
  "unreachable after an interrupted opening and a transition that recorded all bolts as engaged "
  "before any was inserted; the corrected controller satisfies all its properties for flanges "
  "of 4 to 48 bolts."
  % (b1, 100 * OB["p_bolting_le_2.5h"], 100 * min(P_B_DES), 100 * max(P_B_DES),
     100 * min(R_ALL), 100 * max(R_ALL), 100 * SAVE_R, PRE["MAPE_pct"], PRE_CLS["MAPE_pct"]))
P(d, "I believe the paper fits the journal\u2019s scope in manufacturing-system configuration, "
  "resource allocation and bottleneck analysis, discrete-event simulation, assembly automation "
  "and the verification of manufacturing control logic. It "
  "states plainly that its results are model predictions from stated assumptions, documents the "
  "derivation and source of every equation and the convergence of the simulation, and closes "
  "with a validation plan whose acceptance criteria could overturn its predictions. Its "
  "external benchmarks are presented as subsystem benchmarks, not as validation of the "
  "integrated system.")
P(d, "An earlier, non-quantitative description of the architecture was submitted by me in "
  "response to an industrial open-innovation challenge; it was not peer reviewed or published "
  "and contained none of the models or results reported here. The manuscript is original, has "
  "not been published and is not under consideration elsewhere. I am the sole author, I have no "
  "competing interests, and the work received no external funding. The models, verification "
  "and benchmark scripts and figure generators are openly available at "
  "https://github.com/sandlerleon/pabhs-bolting-model and archived at "
  "https://doi.org/10.5281/zenodo.22969547. Generative AI (Claude, Anthropic) assisted with "
  "literature search, model implementation and drafting; I reviewed and edited all content, "
  "verified every reference against its source and take full responsibility for the "
  "manuscript, as stated in its declarations.")
P(d, "Thank you for your consideration.", after=12)
P(d, "Sincerely,", after=0)
P(d, "Leon Sandler")
d.save(os.path.join(OUT, "PABHS_JMS_Cover_Letter.docx"))

# ------------------------------------------------------------------ figure files for upload
FIGS = [("figure1_architecture", "Fig1"), ("figure2_sequence", "Fig2"), ("figure3_state_machine", "Fig3"),
        ("figure4_cycle_time", "Fig4"), ("figure5_sensitivity", "Fig5"), ("figure6_optimisation", "Fig6"),
        ("figure7_feasibility", "Fig7"), ("figure8_preload", "Fig8"), ("figure9_manipulator", "Fig9"),
        ("figure10_fmea", "Fig10"), ("figure11_framework", "Fig11"), ("figure12_allocation", "Fig12"),
        ("figure13_des", "Fig13"), ("figure14_elastic", "Fig14"),
        ("figure15_preload_benchmark", "Fig15"), ("figureA1_mc_convergence", "FigA1")]
fd = os.path.join(OUT, "figures")
os.makedirs(fd, exist_ok=True)
for src, dst in FIGS:
    shutil.copy2(os.path.join(ROOT, "figures", src + ".tif"), os.path.join(fd, dst + ".tif"))
    pdf = os.path.join(ROOT, "figures", src + ".pdf")
    if os.path.exists(pdf):
        shutil.copy2(pdf, os.path.join(fd, dst + ".pdf"))
print("highlights:", [len(h) for h in HL])
print("saved items to", OUT)
