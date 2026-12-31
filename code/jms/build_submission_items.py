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
TITLE = ("Automated bolting and head handling for multi-flange pressure-vessel closures: "
         "a simulation-based design evaluation with a delayed-coking case study")
SM, MC, E5 = RR["R3_state_machine"], RR["R4_monte_carlo"], RR["R5_equations"]
MB = MC["bootstrap"]["B 4 heads + 4 channels"]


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
    "Monte Carlo cycle-time model built on the actual star-pattern tool travel",
    "One torque head per flange cannot bolt a 92-bolt drum within 2.5 h",
    "Four heads with a bolt-transfer channel each: %.2f h, meets 2.5 h in %.0f%%"
    % (OB["bolting_total"]["median"], 100 * OB["p_bolting_le_2.5h"]),
    "Nut-factor scatter, not \u00b12% torque accuracy, governs bolt preload",
    "Exhaustive logic check finds deadlocks after ESD; a resume rule removes them",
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
P(d, "Large bolted closures on process vessels are opened and closed by hand in many plants, "
  "following multi-pass tightening procedures that make the operation a recurring assembly task "
  "in hazardous conditions. The manuscript treats an automated closure as a small assembly cell "
  "and answers its configuration questions by simulation before the cell exists: how many "
  "parallel tool stations and material-handling channels it needs, which work sequence it "
  "should follow, whether its control logic is safe and free of deadlock, and whether its "
  "handling concept is physically feasible. The case is a 92-bolt, three-flange delayed-coking "
  "drum. One torque head per flange needs a median %.1f h and cannot meet a 2.5 h target; four "
  "synchronised heads, each with its own bolt-transfer channel, give %.2f h and meet the target "
  "in %.0f%% of 20,000 samples, a ranking that holds in every sample under three input models. "
  "Exhaustive verification of the controller, carried out up to the real 32- and 48-bolt "
  "flange sizes, finds no safety violation but shows that the interlocks as first specified "
  "deadlock after an interrupted sequence, which an explicit resume rule removes."
  % (b1, OB["bolting_total"]["median"], 100 * OB["p_bolting_le_2.5h"]))
P(d, "I believe the paper fits the journal\u2019s scope in manufacturing-system design and "
  "simulation, assembly automation and the verification of manufacturing control logic. It "
  "states plainly that its results are model predictions from stated assumptions, documents the "
  "derivation and source of every equation and the convergence of the simulation, and closes "
  "with a validation plan whose acceptance criteria could overturn its predictions.")
P(d, "An earlier, non-quantitative description of the architecture was submitted by me in "
  "response to an industrial open-innovation challenge; it was not peer reviewed or published "
  "and contained none of the models or results reported here. The manuscript is original, has "
  "not been published and is not under consideration elsewhere. I am the sole author, I have no "
  "competing interests, and the work received no external funding. The models, verification "
  "scripts and figure generators are openly available at "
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
        ("figure10_fmea", "Fig10"), ("figureA1_mc_convergence", "FigA1")]
fd = os.path.join(OUT, "figures")
os.makedirs(fd, exist_ok=True)
for src, dst in FIGS:
    shutil.copy2(os.path.join(ROOT, "figures", src + ".tif"), os.path.join(fd, dst + ".tif"))
    pdf = os.path.join(ROOT, "figures", src + ".pdf")
    if os.path.exists(pdf):
        shutil.copy2(pdf, os.path.join(fd, dst + ".pdf"))
print("highlights:", [len(h) for h in HL])
print("saved items to", OUT)
