# -*- coding: utf-8 -*-
"""Extract the variables used in the benchmarks from the downloaded public datasets.

  Farias et al. (Mendeley Data, 10.17632/jffwrb4pcd.4; Ferreira et al., Data in Brief 52 (2024)
  110022): M10 x 1.5 class 10.9 screws, 2^4 factorial x 3 replicates; final torque T [N m] and
  preload P [kN] per run (DOE table 2)  ->  farias_runs.csv
  West & Deuse (Zenodo 10.5281/zenodo.23853641, v1.2.4): automated screw driving, scenarios s01, s02,
  s04; per operation: class, total time [s], result  ->  screw_driving_ops.csv

    python -I benchmarks/preprocess_benchmarks.py
"""
import csv
import io
import json
import os
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

# ---- Farias DOE table
z = zipfile.ZipFile(os.path.join(DATA, "farias", "farias_v4.zip"))
name = [n for n in z.namelist() if n.endswith("4-DOE_tables/table_2.csv")][0]
rows = list(csv.reader(io.TextIOWrapper(z.open(name), encoding="utf-8-sig"), delimiter=";"))
out = []
for r in rows[2:]:
    if not r or not r[0].strip().isdigit():
        continue
    run, rep, mu, V, ktl, h, fss, P, T = [x.strip() for x in r[:9]]
    out.append({"run": int(run), "replicate": int(rep), "mu_nominal": float(mu), "V_rad_s": float(V),
                "ktl_nut": int(ktl), "plate_HV": int(h), "stick_slip": float(fss),
                "P_kN": float(P), "T_Nm": float(T)})
with open(os.path.join(HERE, "farias_runs.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(out[0]))
    w.writeheader()
    w.writerows(out)
print("farias runs:", len(out))

# ---- West & Deuse operations
ops = []
for scen in ("s01_variations-in-thread-degradation", "s02_variations-in-surface-friction",
             "s04_variations-in-assembly-conditions-2"):
    z = zipfile.ZipFile(os.path.join(DATA, "west_deuse", scen + ".zip"))
    lab = [n for n in z.namelist() if n.endswith("labels.csv")][0]
    labels = {r["file_name"]: r for r in csv.DictReader(io.TextIOWrapper(z.open(lab), encoding="utf-8"))}
    for n in z.namelist():
        if not n.endswith(".json"):
            continue
        d = json.loads(z.read(n))
        L = labels.get(os.path.basename(n), {})
        ops.append({"scenario": scen[:3], "class": L.get("class_value", n.split("/")[1]),
                    "workpiece_usage": L.get("workpiece_usage", ""),
                    "result": L.get("workpiece_result", d.get("result")),
                    "total_time_s": d.get("total time"), "nominal_torque_Nm": d.get("nominal torque")})
with open(os.path.join(HERE, "screw_driving_ops.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(ops[0]))
    w.writeheader()
    w.writerows(ops)
print("screw-driving operations:", len(ops))
