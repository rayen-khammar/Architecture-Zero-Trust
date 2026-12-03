#!/usr/bin/env python3
"""Supervision de Suricata par ses événements « stats » (P4, scénario F1).

Règle commune P4/P8 : Suricata est déclaré EN PANNE s'il n'a écrit aucun
événement « stats » depuis plus de 30 s (intervalle normal : 8 s). La hausse
de `capture.kernel_drops` est signalée à part : elle distingue une perte de
paquets d'une règle absente (demande de P7/P8).

Deux modes :
  --once   lit la fin d'eve.json, contrôle le dernier « stats » et sort
           (0 = sain, 1 = en panne, 2 = fichier illisible). Utilisable par
           Monit d'OPNsense (« check program ») ou cron.
  (défaut) suit eve.json en continu (rotation comprise) et écrit un événement
           JSON à chaque changement d'état : PANNE, RETABLI, PERTES.

Usage sur OPNsense :
    python3 surveiller_suricata.py --once
    python3 surveiller_suricata.py --sortie /var/log/suricata/sante.json --syslog

Bibliothèque standard uniquement.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from eve_contrat import lire_horodatage  # noqa: E402

EVE_DEFAUT = "/var/log/suricata/eve.json"


def maintenant() -> datetime:
    return datetime.now(timezone.utc).astimezone()


def dernier_stats(chemin: str, octets: int = 2_000_000) -> dict | None:
    """Renvoie le dernier événement stats présent dans les `octets` finaux du fichier."""
    with open(chemin, "rb") as fh:
        fh.seek(0, os.SEEK_END)
        taille = fh.tell()
        fh.seek(max(0, taille - octets))
        bloc = fh.read().decode("utf-8", errors="replace")
    for ligne in reversed(bloc.splitlines()):
        if '"event_type":"stats"' not in ligne.replace(" ", ""):
            continue
        try:
            return json.loads(ligne)
        except json.JSONDecodeError:
            continue
    return None


class Surveillant:
    def __init__(self, seuil: float, emettre):
        self.seuil = seuil
        self.emettre = emettre
        self.dernier: datetime | None = None
        self.en_panne = False
        self.debut_panne: datetime | None = None
        self.drops: int | None = None

    def sur_stats(self, evt: dict) -> None:
        try:
            t = lire_horodatage(evt["timestamp"])
        except (KeyError, ValueError, TypeError):
            return
        self.dernier = t
        if self.en_panne:
            duree = (t - self.debut_panne).total_seconds() if self.debut_panne else None
            self.emettre("RETABLI", {"dernier_stats": t.isoformat(), "duree_panne_s": duree})
            self.en_panne = False
        try:
            d = int(evt["stats"]["capture"]["kernel_drops"])
        except (KeyError, TypeError, ValueError):
            return
        if self.drops is not None and d > self.drops:
            self.emettre("PERTES", {"kernel_drops": d, "ajoutes": d - self.drops})
        self.drops = d

    def verifier(self, t: datetime) -> None:
        if self.dernier is None or self.en_panne:
            return
        ecart = (t - self.dernier).total_seconds()
        if ecart > self.seuil:
            self.en_panne = True
            self.debut_panne = self.dernier
            self.emettre("PANNE", {"dernier_stats": self.dernier.isoformat(),
                                   "ecart_s": round(ecart, 3), "seuil_s": self.seuil})


def suivre(chemin: str, surv: Surveillant, periode: float) -> None:
    fh, inode = None, None
    while True:
        try:
            st = os.stat(chemin)
            if fh is None or st.st_ino != inode or st.st_size < fh.tell():
                if fh:
                    fh.close()
                fh = open(chemin, encoding="utf-8", errors="replace")
                if inode is None:
                    fh.seek(0, os.SEEK_END)   # premier démarrage : fin de fichier
                inode = st.st_ino
            for ligne in fh:
                if '"stats"' in ligne:
                    try:
                        evt = json.loads(ligne)
                    except json.JSONDecodeError:
                        continue
                    if evt.get("event_type") == "stats":
                        surv.sur_stats(evt)
        except FileNotFoundError:
            pass
        surv.verifier(maintenant())
        time.sleep(periode)


def main() -> int:
    ap = argparse.ArgumentParser(description="Supervision de Suricata par les événements stats")
    ap.add_argument("--eve", default=EVE_DEFAUT)
    ap.add_argument("--seuil", type=float, default=30.0, help="secondes sans stats => panne (30)")
    ap.add_argument("--periode", type=float, default=2.0, help="période de contrôle en s (2)")
    ap.add_argument("--once", action="store_true", help="contrôle unique (Monit/cron)")
    ap.add_argument("--sortie", help="fichier JSON lines où ajouter les événements")
    ap.add_argument("--syslog", action="store_true", help="copie vers syslog (local6)")
    a = ap.parse_args()

    log_sys = None
    if a.syslog:
        import syslog
        syslog.openlog("surveiller_suricata", 0, syslog.LOG_LOCAL6)
        log_sys = syslog

    def emettre(etat: str, details: dict) -> None:
        evt = {"timestamp": maintenant().isoformat(timespec="milliseconds"),
               "event_type": "suricata_sante", "etat": etat, **details}
        ligne = json.dumps(evt, ensure_ascii=False)
        print(ligne, flush=True)
        if a.sortie:
            with open(a.sortie, "a", encoding="utf-8") as fh:
                fh.write(ligne + "\n")
        if log_sys:
            prio = log_sys.LOG_CRIT if etat == "PANNE" else log_sys.LOG_WARNING
            log_sys.syslog(prio, ligne)

    if a.once:
        try:
            evt = dernier_stats(a.eve)
        except OSError as e:
            print(f"eve.json illisible : {e}", file=sys.stderr)
            return 2
        if evt is None:
            emettre("PANNE", {"raison": "aucun événement stats dans eve.json"})
            return 1
        t = lire_horodatage(evt["timestamp"])
        ecart = (maintenant() - t).total_seconds()
        if ecart > a.seuil:
            emettre("PANNE", {"dernier_stats": t.isoformat(), "ecart_s": round(ecart, 3),
                              "seuil_s": a.seuil})
            return 1
        print(json.dumps({"etat": "SAIN", "dernier_stats": t.isoformat(), "ecart_s": round(ecart, 3),
                          "kernel_drops": evt.get("stats", {}).get("capture", {}).get("kernel_drops")}))
        return 0

    try:
        suivre(a.eve, Surveillant(a.seuil, emettre), a.periode)
    except KeyboardInterrupt:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
