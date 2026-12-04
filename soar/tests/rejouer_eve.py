#!/usr/bin/env python3
"""Rejoue un eve.json reel dans reponse_auto.py, hors d'OPNsense.

Chaque ligne passe par traiter(), exactement comme sur le pare-feu. L'horloge suit
l'horodatage des evenements (disjoncteur, silence du journal, TTL et maintenance toutes
les 30 s se comportent comme en direct) et l'API OPNsense est simulee : le rejeu montre
les DECISIONS du script, pas son temps de reponse (MTTR) ni l'effet reel sur pf.

    python soar/tests/rejouer_eve.py resultats/etat-B/eve-tests-B.json \
        --sortie resultats/etat-B/P5_rejeu_reponse.json

--perf mesure en plus le temps de traitement par ligne (horloge reelle, API simulee).
"""
import argparse
import json
import sys
import tempfile
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commun import ApiSimulee, charger_module  # noqa: E402


class HorlogeSimulee:
    """Remplace le module time et la fonction maintenant() de reponse_auto."""

    def __init__(self):
        self.t = None

    def regler(self, dt):
        self.t = dt

    def time(self):
        return self.t.timestamp()

    def monotonic(self):
        return self.t.timestamp()

    def sleep(self, _):
        pass

    def maintenant(self):
        return self.t


def lire(chemin):
    for ligne in Path(chemin).read_text(encoding="utf-8").splitlines():
        try:
            yield ligne, json.loads(ligne)
        except json.JSONDecodeError:
            continue


def rejouer(chemin_eve, sortie=None):
    with tempfile.TemporaryDirectory() as tmp:
        ra = charger_module(tmp)
        api = ApiSimulee()
        ra.api = api
        h = HorlogeSimulee()
        ra.time, ra.maintenant = h, h.maintenant
        etat, recents = {}, []
        prochaine = None
        n = 0
        for _, e in lire(chemin_eve):
            ts = e.get("timestamp")
            if not ts:
                continue
            h.regler(ra.lire_ts_suricata(ts))
            if prochaine is None:
                prochaine = h.monotonic() + ra.PERIODE_MAINTENANCE
            n += 1
            ra.traiter(e, etat, recents)
            if h.monotonic() >= prochaine:
                ra.maintenance(etat)
                prochaine = h.monotonic() + ra.PERIODE_MAINTENANCE
        journal = [json.loads(l) for l in Path(ra.JOURNAL).read_text(encoding="utf-8").splitlines()] \
            if Path(ra.JOURNAL).exists() else []
    for l in journal:                     # valeurs sans objet hors labo
        if l["evenement"] == "quarantaine":
            l["mttr_ms"] = l["t_blocage"] = l["etats_supprimes"] = None
            l["rejeu"] = True
    if sortie:
        Path(sortie).write_text("".join(json.dumps(l, ensure_ascii=False) + "\n" for l in journal),
                                encoding="utf-8", newline="\n")
    return n, api, etat, journal


def mesurer(chemin_eve, repetitions=5):
    """Temps de traitement reel d'une ligne d'eve.json (journal ecrit sur disque, API simulee)."""
    lignes = [e for _, e in lire(chemin_eve)]
    durees = []
    for _ in range(repetitions):
        with tempfile.TemporaryDirectory() as tmp:
            ra = charger_module(tmp)
            ra.api = ApiSimulee()
            etat, recents = {}, []
            for e in lignes:
                t0 = time.perf_counter()
                ra.traiter(e, etat, recents)
                durees.append(time.perf_counter() - t0)
    durees.sort()
    q = lambda x: durees[min(len(durees) - 1, int(x * len(durees)))] * 1e6
    return {"lignes": len(lignes), "repetitions": repetitions, "mediane_us": round(q(0.5), 1),
            "p99_us": round(q(0.99), 1), "max_us": round(durees[-1] * 1e6, 1)}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("eve")
    ap.add_argument("--sortie", help="journal des decisions (JSON, une ligne par evenement)")
    ap.add_argument("--perf", action="store_true")
    a = ap.parse_args()
    n, api, etat, journal = rejouer(a.eve, a.sortie)
    print(f"{n} evenements rejoues")
    print("decisions :", dict(Counter(l["evenement"] for l in journal)))
    print("appels API :", dict(Counter(c for c, _ in api.appels)))
    for l in journal:
        if l["evenement"] in ("quarantaine", "notification", "ignore_liste_blanche", "disjoncteur", "levee"):
            print(f"  {l.get('t_alerte') or l['timestamp']}  {l['evenement']:<22} {l.get('ip')}  "
                  f"sid={l.get('sid')}  {l.get('signature') or l.get('raison') or ''}")
    print("quarantaines actives en fin de rejeu :", {ip: q["expire"] is not None for ip, q in etat.items()},
          "(True = levee auto apres 30 min)")
    if a.perf:
        print("traitement d'une ligne :", mesurer(a.eve))


if __name__ == "__main__":
    main()
