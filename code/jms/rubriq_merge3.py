# -*- coding: utf-8 -*-
"""Selective merge of the Rubriq copyedit (US English) of the round-3 JMS manuscript.

The Rubriq file is the base: its spelling (US), comma and hyphenation edits are kept. Edits
that change meaning, facts, published reference titles, notation or house terms are reversed
below (each asserted to match exactly once), the few British spellings Rubriq missed are
converted, and Figs 6, 12 and 14 (axis/legend labels now in US spelling) are re-embedded.

    python jms/rubriq_merge3.py <rubriq.docx> <out.docx>
"""
import io
import os
import re
import sys
import zipfile

from docx import Document

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = next(d for d in (os.path.join(os.path.dirname(HERE), "figures"),                 # build folder
                       os.path.join(os.path.dirname(os.path.dirname(HERE)), "figures"))  # repo: code/jms
           if os.path.isdir(d))
SRC, OUT = sys.argv[1], sys.argv[2]

# (unique context in Rubriq text, replacement) -- reversals of sense-changing edits
RESTORE = [
    # house term: "multitool" reads as the gadget; keep the hyphen in the title and key term
    ("verification of automated multitool assembly systems", "verification of automated multi-tool assembly systems"),
    ("Automated multitool assembly stations", "Automated multi-tool assembly stations"),
    ("problem for automated multitool assembly stations", "problem for automated multi-tool assembly stations"),
    ("verification of automated multitool assembly stations", "verification of automated multi-tool assembly stations"),
    ("method is applied to 92-bolt", "method is applied to a 92-bolt"),          # article dropped
    ("2.6 Research Gap", "2.6 Research gap"),                                     # sentence-case headings
    ("the first eight carriages move,", "the first eight carriage moves,"),       # noun phrase, not a verb
    ("for operator review, the expected retry", "for operator review, so the expected retry"),  # comma splice
    ("Opening is a one-stage breakout pass", "Opening is one staged breakout pass"),  # meaning changed
    ("each by their own runner", "each by its own runner"),
    ("IDLE and CLOSED are the remaining states", "IDLE and CLOSED are the rest states"),  # rest = idle state
    ("its Boolean guard, and after the slash, the counter updates.",
     "its Boolean guard and, after the slash, the counter update."),            # noun, not a verb
    ("none of them validated the integrated system", "none of them validates the integrated system"),
    ("gasket work and leak tests.", "gasket work and leak test."),              # one leak test
    ("Table 5. Remove the bottlenecks", "Table 5. Removing the bottlenecks"),
    ("four with four transfer channels across all 20000 simulated samples",
     "four with four transfer channels, across all 20,000 simulated samples"),  # scope of "across"
    ("and bolts 32, 48 and 12 are all divisible", "and 32, 48 and 12 bolts are all divisible"),  # counts, not bolt ids
    ("finishes within the bottom head.", "finishes within the bottom head's."),  # its time, not the head
    ("R, with 13 tools, remains 0.95", "R, with 13 tools, keeps 0.95"),          # >= 0.95, not = 0.95
    ("are the way to make that safe savings,", "are the way to make that saving safe,"),  # garbled
    ("The FMEA scores are judged.", "The FMEA scores reflect engineering judgment."),
    ("when the supporting operations take over?", "when the supporting operations take over."),  # not a direct question
    ("r and c are the flange heads", "r and c are that flange's heads"),
    ("for N = 1\u201316 and held exactly", "for N = 1\u201316 and hold exactly"),
    # CRediT role names are fixed terms
    ("Conceptualization, methodology, software, formal analysis, investigation, visualization, "
     "writing \u2013 original draft, writing \u2013 review & editing.",
     "Conceptualization, Methodology, Software, Formal analysis, Investigation, Visualization, "
     "Writing \u2013 original draft, Writing \u2013 review & editing."),
    # published reference titles are quoted verbatim
    ("Bottom Head Flange Design Optimization.", "Bottom Head Flange Design Optimisation."),
    ("automated engagement with multidiameter bolts/nuts", "automated engagement with multi-diameter bolts/nuts"),
    ("on the harmonization of the laws", "on the harmonisation of the laws"),
    ("effects on preload behavior of offshore wind", "effects on preload behaviour of offshore wind"),
    # abstract back to <= 250 words after Rubriq's additions
    ("to fastener transfer and then supporting operations", "to fastener transfer, then supporting operations"),
    ("(eight heads and two transfer channels on the 48-bolt head", "(eight heads and two channels on the 48-bolt head"),
    # table: presenting the bolt again, not "representation"
    ("storage, representation, installation", "storage, re-presentation, installation"),
]

# notation: no space between coefficient and N; residual British spellings in body text
SWEEP = [
    (re.compile(r"\b(\d+) N\b(?= [+\u2212-]| \(|$|,|\))"), r"\1N"),
    (re.compile(r"\bParallelisation\b"), "Parallelization"),
    (re.compile(r"\bparallelised\b"), "parallelized"),
    (re.compile(r"\bprogramme\b"), "program"),
]


def runs_replace(p, old, new):
    """Replace `old` by `new` inside paragraph p even when `old` spans several runs; the
    replacement takes the formatting of the run where `old` begins."""
    runs = p.runs
    text = "".join(r.text for r in runs)
    i = text.find(old)
    if i < 0:
        return False
    j = i + len(old)
    pos = 0
    first = True
    for r in runs:
        a, b = pos, pos + len(r.text)
        pos = b
        if b <= i or a >= j:
            continue
        s, e = max(i, a) - a, min(j, b) - a
        if first:
            r.text = r.text[:s] + new + r.text[e:]
            first = False
        else:
            r.text = r.text[:s] + r.text[e:]
    return True


def all_paragraphs(doc):
    for p in doc.paragraphs:
        yield p
    for t in doc.tables:
        for row in t.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    yield p


doc = Document(SRC)
paras = list(all_paragraphs(doc))
ref_start = next(i for i, p in enumerate(doc.paragraphs) if p.text.strip() == "References")
body = [p for i, p in enumerate(doc.paragraphs) if i < ref_start] + \
       [p for t in doc.tables for row in t.rows for c in row.cells for p in c.paragraphs]

seen = set()
for old, new in RESTORE:
    hits = [p for p in paras if old in p.text and id(p) not in seen]
    # merged table cells repeat the same paragraph object; count distinct texts
    uniq = {id(p._p): p for p in hits}
    assert len(uniq) == 1, (old, len(uniq))
    p = list(uniq.values())[0]
    assert runs_replace(p, old, new), old

n_sweep = 0
done = set()
for p in body:
    if id(p._p) in done:
        continue
    done.add(id(p._p))
    for rx, rep in SWEEP:
        while True:
            m = rx.search(p.text)
            if not m:
                break
            runs_replace(p, m.group(0), m.expand(rep))
            n_sweep += 1
print("restored %d edits, %d sweep replacements" % (len(RESTORE), n_sweep))

buf = io.BytesIO()
doc.save(buf)
NEWMEDIA = {"word/media/image6.png": "figure6_optimisation.png",
            "word/media/image12.png": "figure12_allocation.png",
            "word/media/image14.png": "figure14_elastic.png"}
zin = zipfile.ZipFile(io.BytesIO(buf.getvalue()))
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as zout:
    for item in zin.infolist():
        data = zin.read(item.filename)
        if item.filename in NEWMEDIA:
            data = open(os.path.join(FIG, NEWMEDIA[item.filename]), "rb").read()
        zout.writestr(item, data)
ab = [p.text for p in Document(OUT).paragraphs][5]
assert len(ab.split()) <= 250, len(ab.split())
print("abstract words", len(ab.split()))
print("saved", OUT)
