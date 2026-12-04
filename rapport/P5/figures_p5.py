#!/usr/bin/env python3
"""Projet 6 – P5 : figures du rapport (PyMuPDF + matplotlib).

- sequence-attaque-bloquee.png et activite-reponse-auto.png : diagrammes du livrable de
  conception P5 (docs/pdf/P5-regles-Suricata-et-reponse-automatique.pdf), extraits en 3x ;
- mttr-labo.png : MTTR mesure en laboratoire (resultats/etat-B/P5/mttr.csv) ;
- chronologie-rejeu.png : alertes reelles du labo (eve-tests-B.json de P4) et decisions du
  rejeu de reponse_auto.py (resultats/etat-B/P5_rejeu_reponse.json).

    python rapport/P5/figures_p5.py [--eve resultats/etat-B/eve-tests-B.json]
"""
import argparse
import json
from datetime import datetime
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import pymupdf  # noqa: E402

RACINE = Path(__file__).resolve().parents[2]
FIG = Path(__file__).resolve().parent / "figures"
CONCEPTION = RACINE / "docs" / "pdf" / "P5-regles-Suricata-et-reponse-automatique.pdf"
REJEU = RACINE / "resultats" / "etat-B" / "P5_rejeu_reponse.json"

SID_QUARANTAINE = {1000001, 1000003, 1000004, 1000005, 1000006, 1000007, 1000008, 1000009, 1000010, 1000011}
SID_NOTIFICATION = {1000002, 1000012, 1000013, 1000014, 1000015, 1000016, 1000017, 1000018}

plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif", "DejaVu Serif"],
                     "font.size": 9})


def extraire_diagrammes():
    doc = pymupdf.open(CONCEPTION)
    for page, rect, nom in ((4, (42, 184, 554, 709), "sequence-attaque-bloquee.png"),
                            (7, (42, 62, 554, 504), "activite-reponse-auto.png")):
        pix = doc[page].get_pixmap(matrix=pymupdf.Matrix(3, 3), clip=pymupdf.Rect(*rect))
        pix.save(FIG / nom)
        print("ecrit", FIG / nom)


def ts(s):
    return datetime.strptime(s.replace("+0000", "+00:00"), "%Y-%m-%dT%H:%M:%S.%f%z")


def chronologie(chemin_eve):
    alertes = []
    for l in Path(chemin_eve).read_text(encoding="utf-8").splitlines():
        try:
            e = json.loads(l)
        except json.JSONDecodeError:
            continue
        if e.get("event_type") == "alert":
            alertes.append(e)
    rejeu = [json.loads(l) for l in REJEU.read_text(encoding="utf-8").splitlines()]
    quar = {l["ip"]: ts(l["t_alerte"]) for l in rejeu if l["evenement"] == "quarantaine"}

    lignes = [("192.168.100.10", "Attaquant\n192.168.100.10"), ("10.0.21.11", "PC employé 2\n10.0.21.11"),
              ("10.0.22.50", "Base de données\n10.0.22.50")]
    y = {ip: i for i, (ip, _) in enumerate(reversed(lignes))}
    styles = {"q": ("#b3261e", "o", "SID de quarantaine"), "n": ("#d98c1a", "s", "SID de notification"),
              "x": ("#7a7a7a", "^", "hors listes (ignoré)")}
    pts = {k: ([], []) for k in styles}
    for e in alertes:
        ip, sid = e["src_ip"], e["alert"]["signature_id"]
        if ip not in y:
            continue
        k = "q" if sid in SID_QUARANTAINE else "n" if sid in SID_NOTIFICATION else "x"
        pts[k][0].append(ts(e["timestamp"]))
        pts[k][1].append(y[ip])

    fig, ax = plt.subplots(figsize=(7.4, 2.7), dpi=200)
    t_fin = max(max(v[0]) for v in pts.values() if v[0])
    for ip, t in quar.items():
        ax.axvspan(t, t_fin, ymin=(y[ip]) / 3 + 0.02, ymax=(y[ip] + 1) / 3 - 0.02, color="#b3261e", alpha=0.08)
        ax.plot([t, t], [y[ip] - 0.4, y[ip] + 0.4], color="#b3261e", lw=1.4, ls="--")
        ax.annotate(f"quarantaine {t:%H:%M:%S}", (t, y[ip] + 0.42), fontsize=7.5, color="#b3261e",
                    ha="left", va="bottom")
    for k, (c, m, lab) in styles.items():
        if pts[k][0]:
            ax.scatter(pts[k][0], pts[k][1], s=14, c=c, marker=m, alpha=0.55, label=lab, linewidths=0)
    ax.set_yticks(range(3))
    ax.set_yticklabels([lab for _, lab in reversed(lignes)])
    ax.set_ylim(-0.6, 2.9)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M:%S"))
    ax.set_xlabel("heure de l'alerte (UTC, 3 décembre 2026)")
    ax.grid(axis="x", lw=0.3, alpha=0.6)
    ax.legend(loc="lower right", fontsize=7, frameon=True, ncol=3)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.tight_layout()
    fig.savefig(FIG / "chronologie-rejeu.png")
    print("ecrit", FIG / "chronologie-rejeu.png")


def mttr_labo():
    import csv
    chemin = RACINE / "resultats" / "etat-B" / "P5" / "mttr.csv"
    if not chemin.exists():
        return
    lignes = [(l["test"], float(x)) for l in csv.DictReader(chemin.open(encoding="utf-8"))
              for x in l["mttr_ms"].split(";") if x]
    noms = [t.replace("_", " ") for t, _ in lignes]
    vals = [v for _, v in lignes]
    med = sorted(vals)[len(vals) // 2]
    fig, ax = plt.subplots(figsize=(7.2, 3.0), dpi=200)
    ax.barh(noms, vals, color="#1f4e79")
    ax.axvline(med, color="#c00000", lw=1, ls="--")
    ax.text(med, len(vals) - 0.4, f" mediane {med:.0f} ms", color="#c00000", va="bottom", fontsize=8)
    for i, v in enumerate(vals):
        ax.text(v + 8, i, f"{v:.0f}", va="center", fontsize=7)
    ax.set_xlabel("MTTR (ms) : alerte Suricata -> blocage effectif")
    ax.invert_yaxis()
    ax.set_xlim(0, max(vals) * 1.15)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(FIG / "mttr-labo.png")
    print("ecrit", FIG / "mttr-labo.png")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--eve", default=str(RACINE / "resultats" / "etat-B" / "eve-tests-B.json"))
    a = ap.parse_args()
    FIG.mkdir(exist_ok=True)
    extraire_diagrammes()
    chronologie(a.eve)
    mttr_labo()
