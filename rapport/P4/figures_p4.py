#!/usr/bin/env python3
"""Projet 6 – P4 : graphiques du rapport à partir des données brutes du labo.

Entrées (dépôt) :
  resultats/etat-B/F1a_curl.txt, F1b_curl.txt      disponibilité HTTP pendant la panne
  resultats/etat-B/F1a_evenements.txt, F1b_…       repères (T0, T1, PANNE, RETABLI, Monit)
  resultats/performance/perf_B.csv                 latence / débit (mesure_perf.sh)
  resultats/performance/charge_B_*.csv             CPU / mémoire (collecter_charge.sh)
Sorties : rapport/P4/figures/*.png

    python3 rapport/P4/figures_p4.py
"""
from __future__ import annotations

import csv
import statistics as st
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

RACINE = Path(__file__).resolve().parents[2]
RES = RACINE / "resultats"
FIG = Path(__file__).resolve().parent / "figures"
FIG.mkdir(exist_ok=True)

BLEU, ROUGE, GRIS, VERT, ORANGE = "#1f3b73", "#b8322b", "#8a8f98", "#2e7d4f", "#d9822b"
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 10, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.edgecolor": "#444", "axes.titlesize": 10})


def hms(s: str) -> float:
    t = datetime.strptime(s[:12], "%H:%M:%S.%f") if "." in s else datetime.strptime(s[:8], "%H:%M:%S")
    return t.hour * 3600 + t.minute * 60 + t.second + t.microsecond / 1e6


def lire_curl(p: Path):
    pts = []
    for ligne in p.read_text().splitlines():
        parts = ligne.split()
        if len(parts) >= 3 and parts[1].isdigit():
            pts.append((hms(parts[0]), parts[1], float(parts[2])))
    return pts


def lire_reperes(p: Path) -> dict:
    d = {}
    for ligne in p.read_text().splitlines():
        if "=" in ligne:
            k, v = ligne.split("=", 1)
            d[k.strip()] = hms(v.strip())
    return d


def figure_f1(cas: str, titre: str):
    curl = lire_curl(RES / "etat-B" / f"F1{cas}_curl.txt")
    rep = lire_reperes(RES / "etat-B" / f"F1{cas}_evenements.txt")
    t0 = rep["T0"]
    fig, ax = plt.subplots(figsize=(7.2, 2.8))
    ok = [(t - t0, d * 1000) for t, c, d in curl if c == "200"]
    ko = [(t - t0) for t, c, d in curl if c != "200"]
    ax.scatter([x for x, _ in ok], [y for _, y in ok], s=6, color=BLEU, label="HTTP 200 (latence)")
    if ko:
        ax.scatter(ko, [2000] * len(ko), s=14, marker="x", color=ROUGE, label="échec (délai 2 s)")
    ax.axvspan(0, rep["T1"] - t0, color=GRIS, alpha=0.18, label="Suricata arrêté / gelé")
    styles = {"PANNE": (ORANGE, "PANNE (stats)"), "RETABLI": (VERT, "RETABLI"),
              "MONIT_ECHEC": (ROUGE, "Monit : échec"), "DEMARRAGE": (GRIS, "moteur redémarré")}
    for k, (coul, lib) in styles.items():
        if k in rep:
            ax.axvline(rep[k] - t0, color=coul, ls="--", lw=1)
            ax.text(rep[k] - t0 - 1.5, 130, lib, rotation=90, va="center", ha="right", fontsize=7, color=coul)
    ax.set_yscale("log")
    ax.set_ylim(1, 5000)
    ax.set_xlabel("temps depuis T0 (s)")
    ax.set_ylabel("durée requête (ms)")
    ax.set_title(titre, pad=6)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.26), fontsize=7, ncol=3, frameon=False)
    fig.tight_layout()
    fig.savefig(FIG / f"F1{cas}_disponibilite.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def lire_perf():
    p = RES / "performance" / "perf_B.csv"
    data: dict = {}
    with p.open() as fh:
        for r in csv.DictReader(fh, delimiter=";"):
            data.setdefault(r["condition"], {}).setdefault(r["mesure"], []).append(float(r["valeur"]))
    return data


def figure_perf():
    data = lire_perf()
    conds = [c for c in ("ips-off", "ips-on", "ips-on-attaque") if c in data]
    lib = {"ips-off": "sans IPS", "ips-on": "IPS netmap", "ips-on-attaque": "IPS + scan"}
    mesures = [("tcp_connect", "poignée de main TCP (ms)"), ("ttfb", "premier octet HTTP (ms)"),
               ("debit", "débit 10 Mo (Mbit/s)")]
    fig, axes = plt.subplots(1, 3, figsize=(7.4, 2.6))
    for ax, (m, titre) in zip(axes, mesures):
        vals = [data[c].get(m, []) for c in conds]
        b = ax.boxplot(vals, tick_labels=[lib[c] for c in conds], showfliers=False, patch_artist=True,
                       medianprops={"color": ROUGE})
        for patch, coul in zip(b["boxes"], [GRIS, BLEU, ORANGE]):
            patch.set_facecolor(coul)
            patch.set_alpha(0.35)
        ax.set_title(titre)
        ax.tick_params(axis="x", labelsize=7)
    fig.tight_layout()
    fig.savefig(FIG / "perf_B.png", dpi=200)
    plt.close(fig)


def lire_charge(cond: str):
    p = RES / "performance" / f"charge_B_{cond}.csv"
    if not p.exists():
        return []
    with p.open() as fh:
        return list(csv.DictReader(fh, delimiter=";"))


def figure_charge():
    fig, ax = plt.subplots(figsize=(7.2, 2.4))
    for cond, coul, lib in (("ips-off", GRIS, "sans IPS"), ("ips-on", BLEU, "IPS netmap"),
                            ("ips-on-attaque", ORANGE, "IPS + scan")):
        rows = lire_charge(cond)
        if rows:
            ax.plot(range(len(rows)), [float(r["cpu_pct"]) for r in rows], color=coul, lw=1, label=lib)
    ax.axhline(80, color=ROUGE, ls=":", lw=1)
    ax.text(0.99, 0.82, "cible < 80 %", transform=ax.transAxes, ha="right", fontsize=7, color=ROUGE)
    ax.set_xlabel("temps (s)")
    ax.set_ylabel("CPU OPNsense (%)")
    ax.set_ylim(0, 102)
    ax.legend(fontsize=7, frameon=False, ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.01))
    fig.tight_layout()
    fig.savefig(FIG / "charge_B.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def resume():
    data = lire_perf()
    for c, ms in data.items():
        print(c, {m: (len(v), round(st.median(v), 3)) for m, v in ms.items()})


if __name__ == "__main__":
    for cas, titre in (("a", "F1a – arrêt propre (configctl ids stop)"),
                       ("b", "F1b – Suricata gelé (kill -STOP)")):
        if (RES / "etat-B" / f"F1{cas}_curl.txt").exists():
            figure_f1(cas, titre)
    if (RES / "performance" / "perf_B.csv").exists():
        figure_perf()
        figure_charge()
        resume()
    print("figures ->", FIG)
