#!/usr/bin/env python3
"""Valide un fichier eve.json (une ligne JSON par événement) contre le contrat P4.

Sert à P4 après chaque changement de configuration, à P5/P7/P8 pour vérifier
leurs entrées, et à P6 pour l'analyse de la panne F1 (trous dans les « stats »).

Usage :
    python3 suricata/tools/valider_eve.py /var/log/suricata/eve.json
    python3 suricata/tools/valider_eve.py --json eve.json > rapport.json
    python3 suricata/tools/valider_eve.py --seuil-stats 30 eve.json

Code de sortie : 0 conforme · 1 violation(s) du contrat · 2 fichier illisible.
Bibliothèque standard uniquement (exécutable sur OPNsense).
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from eve_contrat import lire_horodatage, verifier_evenement  # noqa: E402


def analyser(lignes, seuil_stats: float) -> dict:
    types: Counter = Counter()
    sids: Counter = Counter()
    actions: Counter = Counter()
    violations: list[dict] = []
    trous_stats: list[dict] = []
    dernier_stats = None
    drops_prec = None
    hausse_drops = 0
    n = 0
    for n, brut in enumerate(lignes, 1):
        brut = brut.strip()
        if not brut:
            continue
        try:
            evt = json.loads(brut)
        except json.JSONDecodeError as e:
            violations.append({"ligne": n, "erreurs": [f"JSON invalide : {e.msg}"]})
            continue
        errs = verifier_evenement(evt)
        if errs:
            violations.append({"ligne": n, "event_type": evt.get("event_type"), "erreurs": errs})
        et = evt.get("event_type", "?")
        types[et] += 1
        if et == "alert" and isinstance(evt.get("alert"), dict):
            sids[evt["alert"].get("signature_id")] += 1
            actions[evt["alert"].get("action")] += 1
        if et == "stats":
            try:
                t = lire_horodatage(evt["timestamp"])
            except (ValueError, KeyError, TypeError):
                continue
            if dernier_stats is not None:
                ecart = (t - dernier_stats).total_seconds()
                if ecart > seuil_stats:
                    trous_stats.append({"debut": dernier_stats.isoformat(), "fin": t.isoformat(),
                                        "duree_s": round(ecart, 3)})
            dernier_stats = t
            try:
                d = int(evt["stats"]["capture"]["kernel_drops"])
                if drops_prec is not None and d > drops_prec:
                    hausse_drops += d - drops_prec
                drops_prec = d
            except (KeyError, TypeError, ValueError):
                pass
    return {
        "lignes": n,
        "evenements_par_type": dict(types),
        "alertes_par_sid": {str(k): v for k, v in sorted(sids.items(), key=lambda kv: str(kv[0]))},
        "alertes_par_action": dict(actions),
        "violations": violations,
        "trous_stats": trous_stats,
        "kernel_drops_ajoutes": hausse_drops,
        "conforme": not violations,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Valide eve.json contre le contrat P4")
    ap.add_argument("fichier", type=Path)
    ap.add_argument("--seuil-stats", type=float, default=30.0,
                    help="écart max (s) entre deux événements stats (défaut 30)")
    ap.add_argument("--json", action="store_true", help="sortie JSON")
    ap.add_argument("--max", type=int, default=20, help="violations affichées (texte)")
    a = ap.parse_args()
    try:
        with a.fichier.open(encoding="utf-8", errors="replace") as fh:
            r = analyser(fh, a.seuil_stats)
    except OSError as e:
        print(f"fichier illisible : {e}", file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        print(f"{a.fichier} : {r['lignes']} ligne(s)")
        print("  événements :", ", ".join(f"{k}={v}" for k, v in sorted(r["evenements_par_type"].items())))
        if r["alertes_par_sid"]:
            print("  alertes par SID :", ", ".join(f"{k}={v}" for k, v in r["alertes_par_sid"].items()))
            print("  alertes par action :", r["alertes_par_action"])
        print(f"  kernel_drops ajoutés pendant la période : {r['kernel_drops_ajoutes']}")
        for t in r["trous_stats"]:
            print(f"  TROU stats > {a.seuil_stats:g} s : {t['debut']} -> {t['fin']} ({t['duree_s']} s)")
        for v in r["violations"][: a.max]:
            print(f"  VIOLATION l.{v['ligne']} ({v.get('event_type')}) : " + " ; ".join(v["erreurs"]))
        if len(r["violations"]) > a.max:
            print(f"  … {len(r['violations']) - a.max} autre(s) violation(s)")
        print("  CONFORME" if r["conforme"] else "  NON CONFORME")
    return 0 if r["conforme"] else 1


if __name__ == "__main__":
    sys.exit(main())
