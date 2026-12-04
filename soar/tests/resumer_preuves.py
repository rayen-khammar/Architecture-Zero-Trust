#!/usr/bin/env python3
"""Resume les preuves de la campagne labo P5 (soar/tests/campagne_labo_p5.sh).

    python3 soar/tests/resumer_preuves.py resultats/etat-B/P5/preuves \
        --csv resultats/etat-B/P5/mttr.csv --md resultats/etat-B/P5/resume.md

Pour chaque test : SID declencheur, action Suricata, decision du script, MTTR, etats coupes,
contenu de l'alias pendant / apres levee, et la sortie de la machine attaquante.
"""
import argparse
import csv
import json
import statistics
from pathlib import Path

ORDRE = ["a1_scan", "a6_sqli", "a6_traversee", "a6_login", "a5_ssh", "a4_lateral", "liste_blanche",
         "etats", "dns_tunnel", "redemarrage", "rotation", "panne_api", "reboot"]
ATTENDU = {
    "a1_scan": "quarantaine (1000001, drop)", "a6_sqli": "quarantaine (1000008, drop)",
    "a6_traversee": "quarantaine (1000009, drop)", "a6_login": "quarantaine (1000007)",
    "a5_ssh": "quarantaine (1000006)", "a4_lateral": "quarantaine interne sans levee auto (1000003)",
    "liste_blanche": "drop Suricata, PAS de quarantaine", "etats": "quarantaine + connexion ouverte coupee",
    "dns_tunnel": "notification seule (1000018)", "redemarrage": "kill -9 : relance + quarantaine reappliquee",
    "rotation": "quarantaine apres rotation d'eve.json", "panne_api": "echec_api puis quarantaine",
    "reboot": "service au demarrage + quarantaine reappliquee",
}


def lire_json_lignes(p):
    if not p.exists():
        return []
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def lire(p):
    return p.read_text(encoding="utf-8", errors="replace").strip() if p.exists() else ""


def resumer(dossier):
    lignes = []
    for test in ORDRE:
        d = dossier / test
        if not d.is_dir():
            continue
        ev = [e for e in lire_json_lignes(d / "reponse.json") if e.get("evenement") != "battement"]
        q = [e for e in ev if e["evenement"] == "quarantaine"]
        decisions = sorted({e["evenement"] for e in ev})
        machine = " | ".join(lire(f) .replace("\n", " / ") for f in sorted(d.glob("machine_*.txt")))
        lignes.append({
            "test": test,
            "attendu": ATTENDU.get(test, ""),
            "sid": ",".join(sorted({str(e.get("sid")) for e in ev if e.get("sid")})),
            "action_suricata": ",".join(sorted({e.get("action_suricata") for e in ev if e.get("action_suricata")})),
            "decisions": ",".join(decisions),
            "mttr_ms": ";".join(str(e["mttr_ms"]) for e in q),
            "etats_supprimes": ";".join(str(e.get("etats_supprimes")) for e in q),
            "alias_pendant": " ".join(lire(d / "alias_pendant.txt").split()) or lire(d / "alias_avant.txt").strip(),
            "alias_apres": " ".join(lire(d / "alias_apres_levee.txt").split()) or lire(d / "alias_apres.txt").strip(),
            "machine": machine[:300],
        })
    return lignes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dossier", type=Path)
    ap.add_argument("--csv", type=Path)
    ap.add_argument("--md", type=Path)
    a = ap.parse_args()
    lignes = resumer(a.dossier)
    mttr = [float(x) for l in lignes for x in l["mttr_ms"].split(";") if x]
    if a.csv:
        with a.csv.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(lignes[0]))
            w.writeheader()
            w.writerows(lignes)
    out = ["| Test | Attendu | SID | Suricata | Décision(s) | MTTR (ms) | États coupés | Alias pendant | Alias après levée |",
           "|---|---|---|---|---|---|---|---|---|"]
    for l in lignes:
        out.append("| {test} | {attendu} | {sid} | {action_suricata} | {decisions} | {mttr_ms} | {etats_supprimes} | "
                   "{alias_pendant} | {alias_apres} |".format(**l))
    if mttr:
        out += ["", f"MTTR sur {len(mttr)} quarantaines : médiane {statistics.median(mttr):.0f} ms, "
                    f"min {min(mttr):.0f} ms, max {max(mttr):.0f} ms, moyenne {statistics.mean(mttr):.0f} ms."]
    texte = "\n".join(out) + "\n"
    if a.md:
        a.md.write_text(texte, encoding="utf-8")
    print(texte)


if __name__ == "__main__":
    main()
