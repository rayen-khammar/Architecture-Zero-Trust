#!/usr/bin/env python3
"""Projet 6 – P5 : génère le rapport scientifique du module règles / réponse automatique (PDF, ReportLab).

Toutes les valeurs chiffrées sont recalculées à la génération :
  - alertes réelles du labo : resultats/etat-B/eve-tests-B.json (campagne de P4, 3 décembre 2026) ;
  - décisions du script : rejeu de ce fichier dans soar/reponse_auto.py (soar/tests/rejouer_eve.py),
    journal écrit dans resultats/etat-B/P5_rejeu_reponse.json ;
  - tests : soar/tests (unittest), exécutés pendant la génération ;
  - coût de traitement : mesuré pendant la génération (poste qui génère le rapport) ;
  - mesures en laboratoire : resultats/etat-B/P5/mttr.csv (campagne P5 sur OPNsense 26.7, 4 décembre 2026,
    produit par soar/tests/campagne_labo_p5.sh puis soar/tests/resumer_preuves.py).

    python rapport/P5/figures_p5.py && python rapport/P5/generer_rapport_p5.py
    -> rapport/P5/Rapport_P5_Regles-Suricata_Reponse-automatique.pdf
"""
from __future__ import annotations

import argparse
import csv
import statistics
import io
import json
import platform
import sys
import unittest
from collections import Counter
from datetime import datetime
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

RACINE = Path(__file__).resolve().parents[2]
ICI = Path(__file__).resolve().parent
FIG = ICI / "figures"
RES = RACINE / "resultats"
TESTS = RACINE / "soar" / "tests"
SORTIE = ICI / "Rapport_P5_Regles-Suricata_Reponse-automatique.pdf"

sys.path.insert(0, str(TESTS))
import rejouer_eve  # noqa: E402

# ---------------------------------------------------------------- polices / styles
POLICES = [  # Liberation (Linux, comme P4) sinon Times / Courier (Windows, mêmes métriques)
    ("/usr/share/fonts/liberation/", ("LiberationSerif-Regular", "LiberationSerif-Bold", "LiberationSerif-Italic",
                                      "LiberationSerif-BoldItalic", "LiberationMono-Regular")),
    ("/usr/share/fonts/truetype/liberation/", ("LiberationSerif-Regular", "LiberationSerif-Bold",
                                               "LiberationSerif-Italic", "LiberationSerif-BoldItalic",
                                               "LiberationMono-Regular")),
    ("C:/Windows/Fonts/", ("times", "timesbd", "timesi", "timesbi", "cour")),
]
for dossier, fichiers in POLICES:
    if all(Path(dossier, f + ".ttf").exists() for f in fichiers):
        for nom, f in zip(("Serif", "Serif-B", "Serif-I", "Serif-BI", "Mono"), fichiers):
            pdfmetrics.registerFont(TTFont(nom, str(Path(dossier, f + ".ttf"))))
        break
else:
    sys.exit("polices introuvables (Liberation ou Times New Roman)")
pdfmetrics.registerFontFamily("Serif", normal="Serif", bold="Serif-B", italic="Serif-I", boldItalic="Serif-BI")

BLEU = colors.HexColor("#1f3b73")
CLAIR = colors.HexColor("#eef2f8")
S = {
    "corps": ParagraphStyle("corps", fontName="Serif", fontSize=10.5, leading=14, alignment=TA_JUSTIFY,
                            spaceAfter=5),
    "h1": ParagraphStyle("h1", fontName="Serif-B", fontSize=15, leading=19, textColor=BLEU, spaceBefore=12,
                         spaceAfter=6, keepWithNext=1),
    "h2": ParagraphStyle("h2", fontName="Serif-B", fontSize=12, leading=15, textColor=BLEU, spaceBefore=8,
                         spaceAfter=4, keepWithNext=1),
    "legende": ParagraphStyle("legende", fontName="Serif-I", fontSize=9, leading=11, alignment=TA_CENTER,
                              spaceBefore=3, spaceAfter=9),
    "cell": ParagraphStyle("cell", fontName="Serif", fontSize=8.6, leading=10.4),
    "cellb": ParagraphStyle("cellb", fontName="Serif-B", fontSize=8.6, leading=10.4, textColor=colors.white),
    "mono": ParagraphStyle("mono", fontName="Mono", fontSize=7.4, leading=9),
    "puce": ParagraphStyle("puce", fontName="Serif", fontSize=10.5, leading=14, leftIndent=14, bulletIndent=4,
                           spaceAfter=2, alignment=TA_JUSTIFY),
    "centre": ParagraphStyle("centre", fontName="Serif", fontSize=10, leading=13, alignment=TA_CENTER),
    "encadre": ParagraphStyle("encadre", fontName="Serif", fontSize=10, leading=13.5, alignment=TA_JUSTIFY),
}

H: list = []
NUM = {"fig": 0, "tab": 0}


def p(txt, style="corps"):
    H.append(Paragraph(txt, S[style]))


def h1(txt):
    H.append(Paragraph(txt, S["h1"]))


def h2(txt):
    H.append(Paragraph(txt, S["h2"]))


def puces(items):
    for it in items:
        H.append(Paragraph(it, S["puce"], bulletText="•"))


def encadre(txt):
    t = Table([[Paragraph(txt, S["encadre"])]], colWidths=[16.4 * cm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fff7e6")),
                           ("LINEBEFORE", (0, 0), (0, -1), 3, colors.HexColor("#d98c1a")),
                           ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                           ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    H.append(t)
    H.append(Spacer(1, 8))


def figure(fichier, legende, largeur=16.0, hauteur_max=11.5):
    chemin = FIG / fichier
    if not chemin.exists():
        p(f"<i>[figure manquante : {fichier}]</i>")
        return
    NUM["fig"] += 1
    img = Image(str(chemin))
    ratio = img.imageHeight / img.imageWidth
    larg = largeur * cm
    haut = larg * ratio
    if haut > hauteur_max * cm:
        haut = hauteur_max * cm
        larg = haut / ratio
    img.drawWidth, img.drawHeight = larg, haut
    H.append(KeepTogether([img, Paragraph(f"Figure {NUM['fig']} – {legende}", S["legende"])]))


def tableau(titre, entetes, lignes, largeurs):
    NUM["tab"] += 1
    data = [[Paragraph(e, S["cellb"]) for e in entetes]]
    data += [[Paragraph(str(c), S["cell"]) for c in l] for l in lignes]
    t = Table(data, colWidths=[w * cm for w in largeurs], repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), BLEU),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, CLAIR]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#9aa5b8")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
    ]))
    titre_p = Paragraph(f"<b><i>Tableau {NUM['tab']}.</i></b> <i>{titre}</i>", S["legende"])
    if len(lignes) <= 12:
        H.append(KeepTogether([titre_p, t, Spacer(1, 8)]))
    else:
        H.extend([titre_p, t, Spacer(1, 8)])


def code(texte):
    lignes = texte.strip("\n").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    lignes = lignes.replace(" ", "&nbsp;").replace("\n", "<br/>")
    t = Table([[Paragraph(lignes, S["mono"])]], colWidths=[16.4 * cm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f4f5f7")),
                           ("BOX", (0, 0), (-1, -1), 0.4, colors.HexColor("#9aa5b8")),
                           ("LEFTPADDING", (0, 0), (-1, -1), 6)]))
    H.append(t)
    H.append(Spacer(1, 6))


def fr(x, d=1):
    return f"{x:.{d}f}".replace(".", ",")


# ---------------------------------------------------------------- données
ap = argparse.ArgumentParser()
ap.add_argument("--eve", default=str(RES / "etat-B" / "eve-tests-B.json"),
                help="eve.json réel de la campagne P4 (resultats/etat-B/eve-tests-B.json)")
ARGS = ap.parse_args()

SID_Q = {1000001, 1000003, 1000004, 1000005, 1000006, 1000007, 1000008, 1000009, 1000010, 1000011}
SID_N = {1000002, 1000012, 1000013, 1000014, 1000015, 1000016, 1000017, 1000018}


def ts(s):
    return datetime.strptime(s.replace("+0000", "+00:00"), "%Y-%m-%dT%H:%M:%S.%f%z")


EVE = []
for _l in Path(ARGS.eve).read_text(encoding="utf-8").splitlines():
    try:
        EVE.append(json.loads(_l))
    except json.JSONDecodeError:
        pass
ALERTES = [e for e in EVE if e.get("event_type") == "alert"]
PAR_SID = Counter(e["alert"]["signature_id"] for e in ALERTES)
SIGN = {e["alert"]["signature_id"]: e["alert"]["signature"] for e in ALERTES}
SRC_SID = {}
for e in ALERTES:
    SRC_SID.setdefault(e["alert"]["signature_id"], Counter())[e["src_ip"]] += 1
ACTION = {}
for e in ALERTES:
    ACTION.setdefault(e["alert"]["signature_id"], set()).add(e["alert"]["action"])
SEV = {e["alert"]["signature_id"]: e["alert"]["severity"] for e in ALERTES}

N_EVT, API, ETAT, JOURNAL = rejouer_eve.rejouer(ARGS.eve, RES / "etat-B" / "P5_rejeu_reponse.json")
DEC = Counter(l["evenement"] for l in JOURNAL)
N_NOTIF_BD = sum(1 for l in JOURNAL if l["evenement"] == "notification" and l.get("ip") == "10.0.22.50")
QUAR = [l for l in JOURNAL if l["evenement"] == "quarantaine"]
T_Q = {l["ip"]: ts(l["t_alerte"]) for l in QUAR}
APPELS = Counter(c for c, _ in API.appels)
N_Q_ELIG = sum(v for s, v in PAR_SID.items() if s in SID_Q)
N_N = sum(v for s, v in PAR_SID.items() if s in SID_N)
N_HORS = sum(v for s, v in PAR_SID.items() if s not in SID_Q | SID_N)
ATT, PC2, BD = "192.168.100.10", "10.0.21.11", "10.0.22.50"
N_ATT_Q = sum(1 for e in ALERTES if e["src_ip"] == ATT and e["alert"]["signature_id"] in SID_Q)


def apres(ip):
    t = T_Q.get(ip)
    return [e for e in ALERTES if e["src_ip"] == ip and t and ts(e["timestamp"]) > t]


APRES_ATT, APRES_PC2 = apres(ATT), apres(PC2)
_T = sorted(ts(e["timestamp"]) for e in EVE if e.get("timestamp"))
DUREE = (_T[-1] - _T[0]).total_seconds()
TRAV = next((e for e in APRES_ATT if e["alert"]["signature_id"] == 1000009), None)

# tests exécutés à la génération
_flux = io.StringIO()
_suite = unittest.defaultTestLoader.discover(str(TESTS))
_res = unittest.TextTestRunner(stream=_flux, verbosity=0).run(_suite)
N_TESTS = _res.testsRun
N_ECHECS = len(_res.failures) + len(_res.errors)
SAUTES = {t.id().split(".")[-1] for t, _ in _res.skipped}
ECHOUES = {t.id().split(".")[-1] for t, _ in _res.failures + _res.errors}
SYSTEME = f"{platform.system()} {platform.release()}, Python {platform.python_version()}"
PERF = rejouer_eve.mesurer(ARGS.eve)


# mesures en laboratoire (campagne P5, OPNsense 26.7)
_CSV = RES / "etat-B" / "P5" / "mttr.csv"
LABO = list(csv.DictReader(_CSV.open(encoding="utf-8"))) if _CSV.exists() else []
MTTR = [float(x) for l in LABO for x in l["mttr_ms"].split(";") if x]
LABO_STATS = ({"n": len(MTTR), "med": statistics.median(MTTR), "min": min(MTTR), "max": max(MTTR),
               "moy": statistics.mean(MTTR)} if MTTR else None)


def statut(nom):
    return "sauté" if nom in SAUTES else "échec" if nom in ECHOUES else "réussi"


# ---------------------------------------------------------------- en-tête / pied
def decor(canvas, doc):
    canvas.saveState()
    canvas.setFont("Serif", 8)
    canvas.setFillColor(colors.HexColor("#555555"))
    canvas.drawString(2 * cm, A4[1] - 1.2 * cm, "PROJET 6 – ARCHITECTURE ZERO TRUST")
    canvas.drawRightString(A4[0] - 2 * cm, A4[1] - 1.2 * cm, "RAPPORT SCIENTIFIQUE – MODULE P5")
    canvas.setStrokeColor(colors.HexColor("#999999"))
    canvas.line(2 * cm, A4[1] - 1.35 * cm, A4[0] - 2 * cm, A4[1] - 1.35 * cm)
    canvas.drawCentredString(A4[0] / 2, 1.1 * cm, str(doc.page))
    canvas.restoreState()


# ================================================================ CONTENU
def page_de_titre():
    logo_g = Image(str(FIG / "logo-insat.png"), 2.3 * cm, 2.3 * cm)
    logo_d = Image(str(FIG / "logo-ucar.png"), 2.3 * cm, 2.3 * cm)
    centre = Paragraph("UNIVERSITÉ DE CARTHAGE<br/><b>Institut National des Sciences Appliquées et de "
                       "Technologie</b><br/>Département / Filière : Génie logiciel", S["centre"])
    t = Table([[logo_g, centre, logo_d]], colWidths=[3 * cm, 11 * cm, 3 * cm])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("ALIGN", (0, 0), (-1, -1), "CENTER")]))
    H.append(t)
    H.append(Spacer(1, 14))
    H.append(Paragraph("PROJET 6 – ARCHITECTURE ZERO TRUST ET DÉFENSE RÉSEAU",
                       ParagraphStyle("x", parent=S["centre"], fontSize=9, textColor=colors.HexColor("#555"))))
    H.append(Spacer(1, 6))
    H.append(Paragraph("RÈGLES SURICATA ET RÉPONSE AUTOMATIQUE PAR QUARANTAINE",
                       ParagraphStyle("t", fontName="Serif-B", fontSize=20, leading=25, alignment=TA_CENTER,
                                      textColor=BLEU)))
    H.append(Spacer(1, 4))
    H.append(Paragraph("<i>Une règle par attaque, isolement de la source via l’API OPNsense et validation par "
                       "rejeu des alertes du laboratoire</i>",
                       ParagraphStyle("st", parent=S["centre"], fontSize=12, leading=15)))
    H.append(Spacer(1, 10))
    H.append(Paragraph("<b>Rayen Khammar</b>", ParagraphStyle("a", parent=S["centre"], fontSize=12)))
    H.append(Paragraph("Module P5 – Ingénieur IDS/IPS (règles, réponse automatique, quarantaine)<br/>Institut "
                       "National des Sciences Appliquées et de Technologie (INSAT), Université de Carthage, Tunisie"
                       "<br/>Encadrant : Prof. Kamel Karoui – Année universitaire 2026–2027", S["centre"]))
    H.append(Spacer(1, 12))
    resume = (
        "Cet article présente la contribution du module P5 : les règles Suricata propres au projet et la réponse "
        "automatique qui met en quarantaine la source d’une attaque. Dix-huit règles locales couvrent quinze "
        "attaques, de la reconnaissance depuis le WAN au mouvement latéral et aux flux interdits initiés par les "
        "serveurs ; cinq seulement sont en <i>drop</i>. Un script Python, limité à la bibliothèque standard et "
        "exécuté dans OPNsense, lit eve.json en direct et isole la source par deux appels à l’API (alias externe "
        "QUARANTAINE, suppression des états), protégé par cinq garde-fous : liste blanche, aucune quarantaine "
        "sur une source usurpable, disjoncteur, idempotence et levée automatique des sources du WAN. La "
        f"validation combine {N_TESTS} tests, le rejeu des {N_EVT} événements réels de la campagne de P4 avec "
        f"une API simulée, puis une campagne de {len(LABO)} tests sur OPNsense 26.7 avec la quarantaine active. Sur les {len(ALERTES)} alertes réelles, le script décide {DEC['quarantaine']} "
        f"quarantaines (l’attaquant dès l’injection SQL, le PC employé 2 dès sa première tentative vers la base "
        f"de données) au prix de {sum(APPELS.values())} appels d’API, résume {PAR_SID.get(1000016, 0)} alertes "
        f"de la base de données en {N_NOTIF_BD} notifications et n’isole aucune machine vitale. Le "
        f"traitement d’une ligne prend moins de {PERF['p99_us']:.0f} µs (99<super>e</super> centile). "
        + (f"En laboratoire, le MTTR mesuré, de l’alerte au blocage effectif, a une médiane de "
           f"{LABO_STATS['med']:.0f} ms ({LABO_STATS['min']:.0f} à {LABO_STATS['max']:.0f} ms sur "
           f"{LABO_STATS['n']} quarantaines) ; le script résiste à son arrêt brutal, à la rotation d’eve.json, à "
           "une panne de l’API et au redémarrage du pare-feu." if LABO_STATS else
           "Le MTTR réel reste à mesurer dans le laboratoire.")
    )
    t = Table([[Paragraph("<b>Résumé</b>", S["centre"])], [Paragraph(resume, S["corps"])],
               [Paragraph("<b>Mots-clés :</b> Suricata ; règles de détection ; réponse automatique ; SOAR ; "
                          "quarantaine ; OPNsense ; MTTR ; Zero Trust.", S["corps"])]],
              colWidths=[16.4 * cm])
    t.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 0.6, colors.black),
                           ("LINEBELOW", (0, -1), (-1, -1), 0.6, colors.black)]))
    H.append(t)


def introduction():
    h1("1 Introduction")
    p("Dans le projet, le module P5 transforme la détection en réaction. Il écrit les règles Suricata "
      "propres au projet (<font face='Mono' size='9'>suricata/rules/p5-local.rules</font>), décide quelles "
      "alertes justifient un blocage automatique et fournit la réponse automatique qui isole la source "
      "(<font face='Mono' size='9'>soar/reponse_auto.py</font>). Il s’appuie sur l’adressage de P2, la "
      "matrice des flux de P3 et le contrat eve.json de P4 ; il fournit à P6 les résultats attendus des "
      "scénarios T1 à T16, à P7 le journal des actions qui sert au calcul du MTTR, et à P8 les événements de "
      "quarantaine pour la supervision et l’analyse.")
    p("<b>Objectifs.</b> (i) Associer à chaque attaque une ou deux signatures, avec un seuil et une action "
      "justifiés ; (ii) décider, pour chaque signature, entre quarantaine et simple notification ; "
      "(iii) concevoir une réponse automatique rapide qui ne puisse pas se retourner contre le réseau ; "
      "(iv) valider ses décisions et ses garde-fous. <b>Périmètre.</b> Le placement et le mode de Suricata "
      "relèvent de P4 ; le calcul officiel des indicateurs relève de P7 ; la campagne d’essais répétée relève "
      "de P6. L’article suit l’ordre : principes (section 2), conception (section 3), mise en œuvre "
      "(section 4), résultats (section 5), discussion, limites et conclusion.")


def principes():
    h1("2 De la détection à la réponse")
    h2("2.1 Bloquer le flux ou bloquer la source")
    p("En mode IPS, Suricata supprime les paquets d’un flux reconnu comme malveillant [1] : le flux est "
      "bloqué, mais la source garde tous ses autres accès. Un attaquant dont le balayage est supprimé peut "
      "encore ouvrir une connexion vers le port 80, qui lui est autorisé, et y tenter une injection. La "
      "<b>quarantaine</b> agit sur la source : toutes ses connexions, présentes et futures, sont refusées "
      "jusqu’à la levée. C’est la phase de <i>confinement</i> du traitement d’incident [3]. Faite à la main, "
      "elle demande qu’un analyste lise l’alerte, décide et modifie le pare-feu : plusieurs minutes au mieux. "
      "L’automatiser, sur le modèle des plateformes SOAR (orchestration, automatisation et réponse), ramène ce "
      "délai à quelques secondes. L’indicateur suivi est le <b>MTTR</b> : l’écart entre l’alerte et le blocage "
      "effectif de la source.")
    h2("2.2 Quarantaine et Zero Trust")
    p("L’architecture Zero Trust [2] réévalue la confiance en continu : un accès accordé peut être retiré "
      "dès que le comportement de son titulaire change. Elle distingue un moteur de décision (<i>policy "
      "engine</i>), un administrateur qui applique la décision (<i>policy administrator</i>) et un point "
      "d’application (<i>policy enforcement point</i>). Dans le projet, Suricata fournit le signal, la réponse "
      "automatique décide et commande, et le moteur de règles d’OPNsense applique. La quarantaine est donc la "
      "traduction directe, dans le réseau, du principe « ne jamais faire confiance, toujours vérifier ».")
    h2("2.3 Les risques d’une réponse automatique")
    p("Une réponse automatique est aussi une surface d’attaque. Un faux positif devient un déni de service "
      "infligé par le réseau à lui-même. Un attaquant qui usurpe l’adresse d’une machine légitime peut la "
      "faire isoler. Une rafale d’alertes peut provoquer une rafale d’appels d’API, et l’isolement d’une "
      "machine vitale (serveur web, base de données, poste admin) couperait le service ou l’administration. "
      "La conception de P5 part de ces risques : chacun reçoit un garde-fou (section 3.5).")


def conception():
    h1("3 Conception")
    h2("3.1 Une règle par attaque")
    p("Le fichier de règles locales est chargé à côté d’ET Open. Il utilise les variables d’adresses de P4 "
      "(HOME_NET, HTTP_SERVERS, SQL_SERVERS, DMZ_NET, EMP_NET, SRV_NET, ADM_NET, WG_NET) : le même fichier "
      "sert aux états A et B, seules les variables changent. Le tableau 1 donne, pour chaque attaque, la "
      "signature, l’action de Suricata et la réponse automatique : <b>Q</b> pour la quarantaine de la source, "
      "<b>N</b> pour une notification seule.")
    tableau("Attaques couvertes, règles locales et réponse (SID 1000001–1000018).",
            ["#", "Attaque (outil)", "SID", "Action Suricata", "Rép.", "ATT&CK [6]"],
            [["1", "Scan SYN depuis le WAN (nmap -sS)", "1000001", "drop dès 20 SYN en 5 s", "Q", "T1046"],
             ["2", "Scans NULL / Xmas (nmap -sN / -sX)", "1000004–05", "drop au 1<super>er</super> paquet", "Q",
              "T1046"],
             ["3", "Inondation SYN (hping3 --flood)", "1000002", "alert, 500 SYN/s", "N", "T1498"],
             ["4", "Force brute SSH depuis le WAN (hydra)", "1000006", "alert, 5 SYN en 60 s", "Q", "T1110"],
             ["5", "Force brute du formulaire web", "1000007", "alert, 10 POST /login en 60 s", "Q", "T1110"],
             ["6", "Injection SQL UNION SELECT", "1000008", "drop", "Q", "T1190"],
             ["7", "Traversée de répertoire (../)", "1000009", "drop", "Q", "T1190"],
             ["8", "PC employé → base de données (règle 10)", "1000003", "alert au 1<super>er</super> SYN", "Q",
              "T1021, T1046"],
             ["9", "Employé → poste admin ou DMZ (règle 11)", "1000010", "alert au 1<super>er</super> SYN", "Q",
              "T1021"],
             ["10", "Balayage ICMP depuis les Employés", "1000011", "alert, 3 pings en 10 s", "Q", "T1018"],
             ["11", "Serveur web compromis vers l’interne", "1000012–13", "alert (règle 12)", "N", "T1021"],
             ["12", "Reverse shell depuis la DMZ", "1000014", "alert", "N", "T1071"],
             ["13", "La base de données initie un flux", "1000015–16", "alert (règle 13)", "N", "T1041"],
             ["14", "Tunnel WireGuard détourné", "1000017", "alert (règle 9)", "N", "T1133"],
             ["15", "Tunnel DNS depuis les Employés (repris de P4)", "1000018", "alert, 10 requêtes en 60 s",
              "N", "T1071.004"]],
            [0.8, 5.5, 2.0, 3.9, 1.1, 2.9])
    p("L’action <i>drop</i> est réservée à cinq signatures qui ne correspondent jamais à du trafic légitime "
      "(1000001, 1000004, 1000005, 1000008, 1000009), choix partagé avec P4. Les violations de la matrice "
      "des flux restent en <i>alert</i> : le pare-feu les refuse déjà, et l’alerte suffit à déclencher la "
      "quarantaine. Le mot-clé <font face='Mono' size='9'>priority:1</font> donne "
      "<font face='Mono' size='9'>alert.severity = 1</font> dans eve.json, ce que le script vérifie.")
    encadre("<b>Pourquoi pas de quarantaine pour les lignes 3 et 11 à 14 ?</b> Les sources d’une inondation "
            "SYN sont usurpables : un attaquant qui se fait passer pour le client externe ferait isoler le "
            "client légitime. Pour les lignes 11 à 14, la source est le serveur web, la base de données ou "
            "l’admin distant : les isoler couperait le service ou l’administration, alors que le pare-feu "
            "bloque déjà ces flux. La décision revient à un humain, prévenu par le dashboard.")
    h2("3.2 Seuils")
    tableau("Seuils des règles à comptage et justification.",
            ["SID", "Seuil", "Justification"],
            [["1000001", "20 SYN en 5 s par source, hors 80/443",
              "Depuis le WAN, un client légitime ne vise que 80 ou 443 ; nmap -sS sonde 1000 ports en "
              "quelques secondes, le seuil est atteint en moins d’une seconde."],
             ["1000002", "500 SYN/s vers la cible",
              "hping3 --flood dépasse 10 000 SYN/s, le trafic du labo reste sous 10/s ; <i>type both</i> "
              "limite à une alerte par seconde."],
             ["1000006", "5 SYN vers 22 en 60 s",
              "Aucun admin ne passe par le WAN (WireGuard) ; tolère une erreur isolée, détecte hydra "
              "(16 tâches parallèles)."],
             ["1000007", "10 POST /login en 60 s", "Un humain se trompe 2 ou 3 fois ; l’URL est à adapter au site."],
             ["1000011", "3 pings en 10 s", "Sépare un ping isolé d’un balayage."],
             ["1000003, 1000010, 1000012–17", "1 SYN", "Flux jamais autorisés par la matrice : toute tentative "
                                                         "est anormale."]],
            [2.6, 4.0, 9.6])
    p("Une règle ne passe en <i>drop</i> qu’après une phase de référence (trafic légitime seul) sans aucune "
      "alerte ; si elle provoque un faux positif, elle redescend en <i>alert</i>.")
    h2("3.3 Mécanisme de quarantaine dans OPNsense")
    p("La quarantaine repose sur un alias <font face='Mono' size='9'>QUARANTAINE</font> de type <i>External "
      "(advanced)</i> : son contenu n’est géré que par l’API <font face='Mono' size='9'>alias_util</font>, et "
      "une adresse ajoutée entre directement dans la table pf, sans rechargement des règles [5]. Deux règles "
      "flottantes, placées avant la matrice des flux sur toutes les interfaces, bloquent tout trafic dont la "
      "source (règle 0a) ou la destination (règle 0b) appartient à l’alias. Comme pf laisse passer les "
      "connexions déjà établies, le script supprime aussi les états de l’adresse "
      "(<font face='Mono' size='9'>kill_states</font>). L’API est appelée en HTTPS sur 127.0.0.1, avec "
      "vérification de l’autorité de certification, par un utilisateur dédié dont les droits se limitent aux "
      "alias et aux états : la clé ne quitte jamais le pare-feu et la matrice des flux n’a besoin d’aucun flux "
      "supplémentaire. En état B, un PC employé isolé n’atteint plus aucun segment ; en état A, son trafic "
      "vers la base de données reste dans le LAN et ne traverse jamais le pare-feu : la quarantaine n’y peut "
      "rien, ce qui est un résultat de la comparaison avant/après.")
    h2("3.4 Séquence « attaque détectée et bloquée »")
    p("La figure 1 suit un balayage nmap -sS de l’attaquant contre le serveur web. Suricata supprime le flux "
      "dès le seuil (t2) ; environ une seconde plus tard (t3), la quarantaine coupe toute la source, y compris "
      "vers le port 80 qui lui était ouvert (t4). Le MTTR est l’écart entre t2 et t3 ; Suricata et le script "
      "tournant sur la même machine, les deux instants sont lus sur la même horloge.")
    figure("sequence-attaque-bloquee.png", "Attaque détectée (Suricata), bloquée en ligne (drop), puis source "
                                           "mise en quarantaine (API OPNsense).", 15.0, 17.0)
    h2("3.5 Algorithme et garde-fous")
    p("Pour chaque ligne d’eve.json, le script applique une suite de filtres (figure 2) ; chaque décision, y "
      "compris un refus d’agir, est journalisée. Le tableau 3 associe à chaque risque de la section 2.3 son "
      "garde-fou.")
    figure("activite-reponse-auto.png", "Décision de la réponse automatique pour chaque ligne d’eve.json.",
           14.5, 13.0)
    tableau("Garde-fous de la réponse automatique.",
            ["Risque", "Garde-fou"],
            [["Isoler une machine vitale", "Liste blanche : pare-feu (.1 de chaque zone), serveur web, base de "
                                           "données, poste admin, admin distant, client externe (qui porte le "
                                           "tunnel d’administration), adresses de l’état A."],
             ["Usurpation d’adresse", "Aucune quarantaine sur 1000002 ; les règles HTTP 1000007–1000009 portent "
                                      "sur des connexions établies, dont la source ne peut pas être usurpée."],
             ["Usurpation massive", "Disjoncteur : au-delà de 5 quarantaines en une minute, notification sans "
                                    "blocage."],
             ["Rafale d’alertes", "Idempotence : une adresse isolée ne déclenche plus d’appel d’API ; une ligne "
                                  "de journal au plus par minute et par couple (adresse, SID)."],
             ["Blocage permanent", "Levée automatique après 30 min pour une source du WAN ; une machine interne "
                                   "n’est libérée qu’après analyse (<font face='Mono' size='8'>--liberer</font>)."],
             ["API indisponible", "3 essais (0,5, 1 et 2 s), puis événement echec_api ; nouvel essai à l’alerte "
                                  "suivante. Le drop de Suricata et la matrice restent actifs."]],
            [3.6, 12.6])


def mise_en_oeuvre():
    lignes_script = len((RACINE / "soar" / "reponse_auto.py").read_text(encoding="utf-8").splitlines())
    h1("4 Mise en œuvre")
    h2("4.1 Le script reponse_auto.py")
    p(f"Le script ({lignes_script} lignes) n’utilise que la bibliothèque standard de Python, car on ne peut "
      "pas installer de paquets pip sur OPNsense. Il est lancé au démarrage par un script rc, avec "
      "<font face='Mono' size='9'>daemon -r</font> pour être relancé s’il s’arrête. Ses fonctions suivent "
      "l’algorithme : <font face='Mono' size='9'>suivre()</font> lit eve.json toutes les 50 ms à partir de la "
      "fin du fichier et suit sa rotation (nouvel inode ou fichier tronqué) ; "
      "<font face='Mono' size='9'>traiter()</font> applique les filtres ; "
      "<font face='Mono' size='9'>isoler()</font> enchaîne <font face='Mono' size='9'>alias_util/add</font> "
      "et la suppression des états ouverts (<font face='Mono' size='9'>query_states</font> puis "
      "<font face='Mono' size='9'>del_state</font>, sur correspondance exacte de l’adresse : sur OPNsense "
      "26.7, le filtre de <font face='Mono' size='9'>kill_states</font> prévu à la conception est nettoyé par "
      "l’API et devient une recherche de texte) ; <font face='Mono' size='9'>maintenance()</font>, "
      "toutes les 30 s, lève les quarantaines expirées ou demandées par l’admin et écrit un battement de cœur. "
      "Les quarantaines en cours sont enregistrées dans <font face='Mono' size='9'>/var/db/reponse_auto/"
      "quarantaines.json</font> et réappliquées au démarrage, car la table pf de l’alias est vidée au "
      "redémarrage d’OPNsense. La clé d’API n’est lue qu’au premier appel : l’option "
      "<font face='Mono' size='9'>--liberer</font> et les tests n’en ont pas besoin.")
    h2("4.2 Journal des actions")
    p("Chaque décision produit une ligne JSON dans <font face='Mono' size='9'>/var/log/reponse_auto/"
      "reponse.json</font>, doublée vers syslog (local5) pour la collecte de P8. Le champ "
      "<font face='Mono' size='9'>evenement</font> prend les valeurs quarantaine, notification, "
      "ignore_liste_blanche, disjoncteur, echec_api, levee, demarrage et battement. Une quarantaine porte "
      "<font face='Mono' size='9'>t_alerte</font> (horodatage de Suricata), <font face='Mono' size='9'>t_lue"
      "</font>, <font face='Mono' size='9'>t_blocage</font> (réponse de l’API) et "
      "<font face='Mono' size='9'>mttr_ms</font>, ainsi que le <font face='Mono' size='9'>community_id</font> "
      "qui la relie à l’alerte et à la capture. La figure 3 montre la ligne produite par le rejeu de la "
      "section 5 : les champs qui dépendent du vrai pare-feu y valent <font face='Mono' size='9'>null</font> ; "
      "en laboratoire, ils sont renseignés (section 5.5).")
    if QUAR:
        l = dict(QUAR[0])
        l.pop("timestamp", None)
        texte = json.dumps(l, ensure_ascii=False, indent=1)
        H.append(KeepTogether([Spacer(1, 2)]))
        code(texte)
        NUM["fig"] += 1
        p(f"Figure {NUM['fig']} – Événement « quarantaine » produit par le rejeu pour l’injection SQL du labo "
          "(SID 1000008).", "legende")
    h2("4.3 Outils de validation")
    p("Deux outils, dans <font face='Mono' size='9'>soar/tests/</font>, chargent le vrai script hors "
      "d’OPNsense en remplaçant l’API par une simulation qui enregistre chaque appel : "
      f"<font face='Mono' size='9'>test_reponse_auto.py</font> ({N_TESTS} tests, unittest) reprend chaque "
      "garde-fou et les scénarios T1 à T16 qui ne dépendent pas du réseau ; "
      "<font face='Mono' size='9'>rejouer_eve.py</font> fait passer un eve.json réel dans "
      "<font face='Mono' size='9'>traiter()</font>, ligne par ligne, avec une horloge qui suit l’horodatage des "
      "événements : le disjoncteur, le silence du journal, les TTL et la maintenance se comportent comme en "
      "direct.")
    code("python -m unittest discover -s soar/tests -v\n"
         "python soar/tests/rejouer_eve.py resultats/etat-B/eve-tests-B.json \\\n"
         "       --sortie resultats/etat-B/P5_rejeu_reponse.json --perf")
    h2("4.4 Cohérence avec les règles déployées par P4")
    p("Les essais de P4 ont été faits avec son fichier de règles proposé "
      "(<font face='Mono' size='9'>docs/04-ids-ips/regles-proposees.rules</font>, 18 SID), écrit avant la "
      "version de P5. Les deux fichiers concordent sur les attaques et les actions, mais diffèrent sur quatre "
      "points (tableau 4). Aucun ne change une décision du script, qui décide d’abord par SID ; ils doivent "
      "néanmoins être alignés avant la campagne de P6, faute de quoi les catalogues et les tableaux de bord "
      "ne parleraient pas des mêmes règles.")
    tableau("Écarts entre le fichier de P4 (déployé) et celui de P5.",
            ["Point", "P4 (labo)", "P5", "Effet sur la réponse automatique"],
            [["SID 1000010 / 1000011", "1000010 = balayage ICMP ; 1000011 = Employés → Admin/DMZ",
              "1000010 = Employés → DMZ/Admin ; 1000011 = balayage ICMP",
              "Aucun : les deux SID sont dans la liste de quarantaine."],
             ["SID 1000018", "Tunnel DNS (étiquette longue), priorité 2", "absent",
              "Ignoré sans trace : à ajouter aux SID de notification."],
             ["Priorité des règles N", "priority:2", "priority:1",
              "Aucun : les SID de notification ne sont jamais mis en quarantaine."],
             ["SID 1000008", "union…select ou ' or 1=1", "union…select",
              "Aucun ; la variante ' or 1=1 de P4 est à reprendre."]],
            [3.0, 4.5, 4.2, 4.5])
    p("Ces écarts ont été résolus le 4 décembre 2026 : le fichier de P5 est désormais celui que Suricata "
      "charge dans le laboratoire, et la règle 1000018 de P4 y a été reprise comme règle de notification "
      "(18 SID au total).")


def resultats():
    h1("5 Résultats de validation")
    t_trav = ts(TRAV["timestamp"]) if TRAV else None
    ecart = (t_trav - T_Q[ATT]).total_seconds() if TRAV and ATT in T_Q else None
    encadre(
        "<b>Ce qui a été mesuré, et ce qui ne l’a pas été.</b> La réponse automatique n’était pas active "
        "pendant la campagne de P4 : son eve.json le montre, puisque l’attaquant a encore établi une connexion "
        "HTTP vers le serveur web (traversée de répertoire, SID 1000009, règle qui exige une connexion établie) "
        + (f"{fr(ecart)} s après l’injection SQL qui l’aurait isolé. " if ecart else ". ")
        + "Les résultats ci-dessous portent donc sur les <b>décisions</b> du script, à partir des alertes "
        "réelles du laboratoire, et sur ses garde-fous. L’effet réel sur pf, les appels d’API sur OPNsense 26.7 "
        "et le MTTR ont ensuite été mesurés en laboratoire avec la quarantaine active (section 5.5).")
    h2("5.1 Garde-fous et scénarios (tests)")
    tests = [
        ("test_t1_quarantaine_source_wan", "T1", "Scan SYN : alias_util/add puis query_states, levée après 30 min"),
        ("test_t9_machine_interne_jamais_liberee_automatiquement", "T9", "PC employé 2 → BD : quarantaine sans TTL"),
        ("test_toutes_les_regles_de_quarantaine", "T1–T10", "Les 10 SID de quarantaine isolent leur source"),
        ("test_t3_t4_inondation_syn_usurpee_notification_seule", "T3, T4",
         "1000002 avec la source du client externe : notification seule"),
        ("test_t11_t12_machines_vitales_notification_seule", "T11–T13", "Serveur web, BD, tunnel : notification"),
        ("test_severite_differente_de_1_notification_seule", "—", "Sévérité ≠ 1 : notification"),
        ("test_liste_blanche", "—", "6 machines vitales sur une règle de quarantaine : aucun appel d’API"),
        ("test_sid_inconnus_et_autres_evenements_ignores", "—", "ET Open, SID hors listes, flow, stats : ignorés"),
        ("test_idempotence_rafale_meme_ip", "T1", "178 alertes de la même source : 1 seul alias_util/add"),
        ("test_idempotence_prolonge_le_ttl", "—", "Alerte sur une source isolée : TTL prolongé"),
        ("test_t15_disjoncteur", "T15", "6 sources en 1 min : 5 quarantaines puis disjoncteur"),
        ("test_disjoncteur_se_rearme_apres_une_minute", "T15", "Disjoncteur réarmé après 60 s"),
        ("test_silence_du_journal", "—", "56 notifications identiques : 1 ligne de journal"),
        ("test_api_indisponible_trois_essais_puis_echec", "—", "API en panne : 3 essais puis echec_api"),
        ("test_api_indisponible_nouvel_essai_a_l_alerte_suivante", "—", "Nouvel essai à l’alerte suivante"),
        ("test_api_retablie_au_deuxieme_essai", "—", "API rétablie au 2<super>e</super> essai : quarantaine"),
        ("test_etat_persistant_pour_le_redemarrage", "—", "Quarantaines relues après redémarrage"),
        ("test_etat_corrompu", "—", "Fichier d’état corrompu : démarrage à vide"),
        ("test_levee_ttl", "T1", "Source du WAN expirée : alias_util/delete et levee"),
        ("test_machine_interne_pas_levee_par_le_ttl", "T9", "Machine interne non libérée par la maintenance"),
        ("test_levee_manuelle", "—", "--liberer : levée au cycle suivant"),
        ("test_battement", "T16", "Battement de cœur écrit à chaque cycle"),
        ("test_suivre_ignore_l_historique_et_assemble_les_lignes_partielles", "—",
         "Pas de rejeu des anciennes alertes ; lignes partielles assemblées"),
        ("test_suivre_fichier_tronque", "—", "Rotation par troncature : relecture depuis le début"),
        ("test_suivre_rotation_nouvel_inode", "—", "Rotation par renommage (nouvel inode)"),
    ]
    tableau(f"Tests de reponse_auto.py ({N_TESTS} tests, exécutés à la génération du rapport : {SYSTEME}).",
            ["Scén.", "Vérification", "Résultat"],
            [[s, v, statut(n)] for n, s, v in tests],
            [1.8, 12.2, 2.2])
    reussis = N_TESTS - N_ECHECS - len(SAUTES)
    p(f"{reussis} tests sur {N_TESTS} réussissent"
      + (f", {len(SAUTES)} est sauté sur ce système (Windows refuse de renommer un fichier ouvert) ; il "
         "réussit sous Linux, plus proche de FreeBSD." if SAUTES else ".")
      + (f" <b>{N_ECHECS} échec(s)</b>." if N_ECHECS else " Aucun échec."))
    h2("5.2 Rejeu des alertes réelles du laboratoire")
    p(f"Le fichier eve.json de la campagne de P4 (état B, 3 décembre 2026) contient {N_EVT} événements "
      f"écrits en {DUREE:.0f} s, dont {len(ALERTES)} alertes. Le tableau 6 les répartit par signature, avec la réponse que la conception "
      "prévoit et celle que le script a effectivement décidée au rejeu.")
    lignes = []
    for sid in sorted(PAR_SID):
        srcs = ", ".join(SRC_SID[sid])
        if sid in SID_Q:
            prevue = "Q"
        elif sid in SID_N:
            prevue = "N"
        else:
            prevue = "—"
        dec = [l["evenement"] for l in JOURNAL if l.get("sid") == sid]
        if "quarantaine" in dec:
            obtenue = "quarantaine"
        elif dec:
            obtenue = f"notification ({len(dec)} lignes)" if len(dec) > 1 else dec[0]
        elif sid in SID_Q:
            obtenue = "source déjà isolée"
        else:
            obtenue = "ignorée"
        sig = SIGN[sid][3:] if SIGN[sid].startswith("P4 ") else SIGN[sid]
        lignes.append([str(sid), sig, srcs, str(PAR_SID[sid]), "/".join(sorted(ACTION[sid])), prevue, obtenue])
    tableau(f"Alertes réelles de la campagne P4 ({len(ALERTES)}) et décision du script au rejeu.",
            ["SID", "Signature (fichier de P4)", "Source", "Nb", "Action", "Prévu", "Décision"],
            lignes, [1.65, 4.55, 2.75, 0.85, 1.4, 1.3, 3.6])
    figure("chronologie-rejeu.png", "Alertes réelles par source et instant de la quarantaine décidée au rejeu "
                                    "(zone rouge : source isolée).", 16.4)
    n_att = sum(1 for e in ALERTES if e["src_ip"] == ATT)
    p(f"Sur les {len(ALERTES)} alertes, {N_Q_ELIG} portent un SID de quarantaine, {N_N} un SID de notification "
      f"et {N_HORS} aucun des deux. Le script en tire <b>{DEC['quarantaine']} quarantaines</b> et "
      f"<b>{sum(APPELS.values())} appels d’API</b> ({APPELS.get('/firewall/alias_util/add/QUARANTAINE', 0)} "
      f"alias_util/add, {APPELS.get('/diagnostics/firewall/kill_states', 0)} kill_states) :")
    puces([
        f"l’attaquant (192.168.100.10) est isolé à {T_Q[ATT]:%H:%M:%S} UTC, dès sa première alerte éligible "
        f"(injection SQL, 1000008) ; ses {N_ATT_Q - 1} alertes éligibles suivantes, dont {PAR_SID.get(1000001, 0)} "
        "alertes de balayage SYN, ne provoquent aucun nouvel appel (idempotence) et prolongent seulement son "
        "TTL de 30 min ;" if ATT in T_Q else "l’attaquant n’est pas isolé ;",
        f"le PC employé 2 (10.0.21.11) est isolé à {T_Q[PC2]:%H:%M:%S} UTC, dès sa première tentative vers la base "
        "de données (1000003) ; machine interne, il ne sera libéré qu’après analyse ;"
        if PC2 in T_Q else "le PC employé 2 n’est pas isolé ;",
        f"les {PAR_SID.get(1000016, 0)} alertes de la base de données (1000016, UDP hors NTP) donnent "
        f"{N_NOTIF_BD} lignes de notification, une par minute : la machine vitale n’est pas isolée et "
        "le journal n’est pas inondé ;",
        "les alertes ET Open (2049400) sont ignorées ; la règle 1000018 (tunnel DNS) donne une notification ;",
        f"aucun événement ignore_liste_blanche, disjoncteur ni echec_api ; {DEC['battement']} battements de "
        f"cœur sont écrits pendant les {DUREE:.0f} s rejouées.",
    ])
    h2("5.3 Ce que la quarantaine aurait changé")
    n_apres = Counter(e["alert"]["signature_id"] for e in APRES_ATT)
    p(f"Après {T_Q[ATT]:%H:%M:%S}, l’attaquant a encore produit {len(APRES_ATT)} alertes dans la campagne de P4 "
      f"({', '.join(f'{v} × {s}' for s, v in sorted(n_apres.items()))}). Avec la quarantaine, d’après la "
      "conception (figure 1), ses paquets resteraient visibles par Suricata, placé en amont du moteur de "
      "règles, mais seraient tous refusés par la règle flottante 0a : les balayages produiraient toujours des "
      "alertes, mais aucune connexion n’aboutirait, et les signatures qui exigent une connexion établie "
      "(traversée de répertoire 1000009, ET 2049400) ne se déclencheraient plus. De même, les "
      f"{len(APRES_PC2)} alertes du PC employé 2 postérieures à son isolement "
      f"({', '.join(f'{v} × {s}' for s, v in sorted(Counter(e['alert']['signature_id'] for e in APRES_PC2).items()))}"
      ") correspondraient à des paquets refusés. Ces effets restent à vérifier par les captures de T1 et T9.")
    h2("5.4 Coût du traitement et budget du MTTR")
    p(f"Le temps de traitement d’une ligne d’eve.json a été mesuré sur les {PERF['lignes']} lignes de la "
      f"campagne, {PERF['repetitions']} fois, API simulée et journal écrit sur disque ({SYSTEME}) : médiane "
      f"{fr(PERF['mediane_us'])} µs (la plupart des lignes ne sont pas des alertes), 99<super>e</super> "
      f"centile {fr(PERF['p99_us'])} µs, maximum {fr(PERF['max_us'] / 1000, 2)} ms (écriture du journal). Le "
      "script n’est donc pas le facteur limitant : le MTTR dépend de la scrutation d’eve.json et des deux "
      "appels d’API (tableau 7).")
    tableau("Budget du MTTR (estimations de la conception, à mesurer en laboratoire).",
            ["Étape", "Estimation", "Commentaire"],
            [["Écriture de l’alerte → lecture par le script", "≤ 50 ms", "Scrutation d’eve.json toutes les 50 ms"],
             ["Décision du script", f"&lt; {PERF['p99_us'] / 1000:.2f} ms".replace(".", ","),
              "Mesuré (99<super>e</super> centile, ci-dessus)"],
             ["Appel alias_util/add", "50 à 300 ms", "Table pf mise à jour sans rechargement des règles"],
             ["Suppression des états", "50 à 300 ms", "Dépend du nombre d’états ouverts"],
             ["<b>Total (MTTR)</b>", "<b>&lt; 1 s</b>", "Objectif de la conception : &lt; 5 s"]],
            [6.0, 2.6, 7.6])
    if LABO:
        resultats_labo()


NOMS = {"a1_scan": "Scan SYN depuis le WAN (T1)", "a6_sqli": "Injection SQL (T7)",
        "a6_traversee": "Traversée de répertoire (T8)", "a6_login": "Force brute /login, 12 POST (T6)",
        "a5_ssh": "Tentatives SSH, 8 SYN (T5)", "a4_lateral": "PC employé 2 → BD 3306 (T9)",
        "liste_blanche": "Client légitime : injection SQL (T13)", "etats": "Connexion ouverte avant l’attaque (T2)",
        "dns_tunnel": "Tunnel DNS depuis PC employé 2 (T10)", "inondation": "Inondation SYN, source WAN (T3)",
        "serveur_compromis": "Serveur web / BD qui initient un flux (T11, T12)",
        "redemarrage": "kill -9 du script, table pf vidée", "rotation": "Rotation d’eve.json",
        "panne_api": "Interface web (API) arrêtée", "reboot": "Redémarrage complet d’OPNsense"}
DECISION = {"quarantaine": "quarantaine", "notification": "notification", "ignore_liste_blanche": "liste blanche",
            "echec_api": "échec API", "demarrage": "redémarrage", "disjoncteur": "disjoncteur"}


def resultats_labo():
    h2("5.5 Mesures en laboratoire")
    p("La quarantaine a été installée sur le pare-feu du laboratoire (OPNsense 26.7, Suricata 8.0 en IPS netmap, "
      "état B) par <font face='Mono' size='9'>soar/opnsense/installer_p5.sh</font> : alias externe "
      "QUARANTAINE, règles flottantes 0a/0b placées avant la matrice des flux (vérifié dans "
      "<font face='Mono' size='9'>pfctl -sr</font>), utilisateur d’API aux deux privilèges nécessaires, service "
      "rc avec <font face='Mono' size='9'>daemon -r</font>. La campagne "
      "<font face='Mono' size='9'>soar/tests/campagne_labo_p5.sh</font> lance chaque attaque depuis les "
      "machines du labo et conserve le journal du script, les alertes, le contenu de l’alias pendant et après la "
      "levée, et ce que voit la machine attaquante (accès au site avant et après). Le MTTR est mesuré par le "
      "script sur une seule horloge, celle d’OPNsense : de l’horodatage de l’alerte écrit par Suricata à la fin "
      "du blocage (alias mis à jour et états existants supprimés).")
    lignes = []
    for l in LABO:
        dec = ", ".join(DECISION.get(d, d) for d in l["decisions"].split(",") if d)
        lignes.append([NOMS.get(l["test"], l["test"]), l["sid"].replace(",", ", "),
                       {"blocked": "drop", "allowed": "alert"}.get(l["action_suricata"], l["action_suricata"]
                                                                     .replace("blocked", "drop").replace("allowed", "alert")),
                       dec, l["mttr_ms"].replace(";", " ; ").replace(".", ",") or "—",
                       l["etats_supprimes"].replace(";", " ; ") or "—"])
    tableau("Campagne de laboratoire (resultats/etat-B/P5/).",
            ["Test", "SID", "Suricata", "Décision", "MTTR (ms)", "États coupés"], lignes,
            [5.6, 1.9, 1.6, 3.4, 2.0, 1.7])
    st = LABO_STATS
    p(f"Sur {st['n']} quarantaines, le MTTR a une <b>médiane de {st['med']:.0f} ms</b> (minimum "
      f"{st['min']:.0f} ms, maximum {st['max']:.0f} ms, moyenne {st['moy']:.0f} ms), loin sous l’objectif de "
      "5 s de la conception et conforme au budget du tableau précédent. La valeur la plus haute correspond "
      "au test qui a dû supprimer le plus d’états (un appel d’API par état). Côté attaquant, "
      "le site répond (HTTP 200) avant chaque attaque et n’est plus joignable juste après ; la connexion HTTP "
      "ouverte avant l’attaque est coupée en cours d’échange, ce qui confirme l’utilité de la suppression des "
      "états. Le client légitime, en liste blanche, voit sa requête malveillante supprimée par Suricata mais "
      "garde l’accès au site. Les quatre derniers tests valident la robustesse : relance par "
      "<font face='Mono' size='9'>daemon -r</font> et réapplication de la quarantaine en cours, suivi du "
      "nouveau fichier après rotation, trois essais puis <i>echec_api</i> quand l’API est arrêtée et "
      "quarantaine normale à l’alerte suivante, et démarrage du service avec réapplication de la quarantaine "
      "après un redémarrage complet d’OPNsense.")
    if (FIG / "mttr-labo.png").exists():
        figure("mttr-labo.png", "MTTR mesuré en laboratoire pour chaque quarantaine (OPNsense 26.7).",
               largeur=15.0, hauteur_max=7.0)


def discussion():
    h1("6 Discussion")
    p("Le rejeu confirme la complémentarité des deux niveaux de blocage. Le <i>drop</i> de P4 arrête le flux "
      "dès le premier paquet ; la quarantaine de P5 arrête la source, ce que les données du laboratoire "
      "rendent concret : sans elle, l’attaquant a enchaîné injection SQL, traversée de répertoire, balayages "
      "et force brute SSH pendant plus d’une minute. Le script a été sélectif : sur trois sources en alerte, "
      "il a isolé les deux sources d’attaque et seulement notifié la base de données, machine vitale dont les "
      "alertes venaient d’un problème de configuration DNS (signalé par P4). Les garde-fous jouent aussi "
      "sur des données réelles : la rafale de balayage n’a coûté qu’un appel d’API, et le bruit de la base de "
      "données n’a pas inondé le journal. Enfin, l’ordre « alerte écrite, puis verdict, puis quarantaine » "
      "garantit qu’aucun blocage n’a lieu sans preuve datée, reliée à la capture par le community_id, ce dont "
      "ont besoin P7 pour le MTTR et P8 pour l’analyse.")
    p("Le choix de ne jamais libérer automatiquement une machine interne est volontairement asymétrique : une "
      "source du WAN isolée à tort retrouve l’accès en 30 min, alors qu’un poste interne compromis doit être "
      "examiné avant de revenir sur le réseau. Ce choix déplace une partie de la charge vers l’administrateur, "
      "mais c’est précisément la décision qu’un humain doit prendre.")


def limites():
    h1("7 Limites")
    puces([
        "La campagne de laboratoire ne comporte qu’un passage par scénario, en état B seulement : le MTTR est "
        "une mesure sur un pare-feu peu chargé, pas une distribution sous charge. L’état A n’a pas été mesuré.",
        "Les scénarios d’usurpation (T15) et de disjoncteur ne sont couverts que par les tests unitaires"
        + ("." if any(l["test"] == "inondation" for l in LABO) else
           " ; l’inondation SYN (T3–T4) aussi, faute d’outil d’inondation sur les machines du labo."),
        "Les règles de balayage (1000001, 1000004, 1000005) et de violation de la matrice sont sans état : leur "
        "source peut être usurpée. Un attaquant peut donc faire isoler jusqu’à cinq adresses du WAN par minute "
        "pendant 30 min (le disjoncteur et la liste blanche limitent l’effet), ou, depuis le segment Employés, "
        "faire isoler un autre poste sans levée automatique.",
        "Le privilège OPNsense qui autorise la suppression d’états (page-diagnostics-showstates) autorise aussi "
        "leur purge complète : il n’existe pas de privilège plus fin ; la clé ne quitte pas le pare-feu.",
        "HTTPS n’est pas déchiffré : les règles web ne couvrent que HTTP ; wg0 n’était pas configuré, la règle "
        "1000017 n’a pas pu être observée.",
    ])


def conclusion():
    h1("8 Conclusion et perspectives")
    p("Le module P5 a livré les règles de détection du projet, une par attaque avec des seuils justifiés, et "
      "une réponse automatique qui isole la source d’une attaque par l’API d’OPNsense sans sortir du pare-feu. "
      "Le script tient en un fichier sans dépendance, ses garde-fous sont couverts par des tests et, sur les "
      "alertes réelles du laboratoire, il prend les décisions attendues : isoler l’attaquant et le poste "
      "compromis dès leur première alerte grave, épargner les machines vitales et résister aux rafales. Activée "
      "dans le laboratoire, la quarantaine isole la source en moins d’une seconde"
      + (f" (MTTR médian {LABO_STATS['med']:.0f} ms)" if LABO_STATS else "") +
      " et survit aux pannes testées. Les perspectives sont : mesurer l’état A pour la comparaison A/B ; "
      "reprendre la variante ' or 1=1 de P4 dans la règle 1000008 ; et, contre l’usurpation, n’isoler une "
      "source du WAN sur une règle sans état que si elle a aussi une connexion établie.")


def references():
    h1("Références")
    for r in [
        "[1] K. Scarfone et P. Mell, <i>Guide to Intrusion Detection and Prevention Systems (IDPS)</i>, NIST SP "
        "800-94, 2007.",
        "[2] S. Rose, O. Borchert, S. Mitchell et S. Connelly, <i>Zero Trust Architecture</i>, NIST SP 800-207, "
        "2020.",
        "[3] P. Cichonski, T. Millar, T. Grance et K. Scarfone, <i>Computer Security Incident Handling Guide</i>, "
        "NIST SP 800-61 Rev. 2, 2012.",
        "[4] Open Information Security Foundation, <i>Suricata User Guide</i> (règles, eve.json), "
        "https://docs.suricata.io/.",
        "[5] Deciso B.V., <i>OPNsense Documentation – Aliases, API</i>, https://docs.opnsense.org/.",
        "[6] MITRE, <i>MITRE ATT&amp;CK Knowledge Base</i>, https://attack.mitre.org/.",
        "[7] Corelight, <i>Community ID Flow Hashing</i>, https://github.com/corelight/community-id-spec.",
    ]:
        p(r)


def construire():
    page_de_titre()
    introduction()
    principes()
    conception()
    mise_en_oeuvre()
    resultats()
    discussion()
    limites()
    conclusion()
    references()
    doc = SimpleDocTemplate(str(SORTIE), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.9 * cm,
                            bottomMargin=1.8 * cm, title="Rapport P5 – Règles Suricata et réponse automatique",
                            author="Rayen Khammar")
    doc.build(H, onFirstPage=decor, onLaterPages=decor)
    print("écrit", SORTIE)
    print(f"tests : {N_TESTS} (échecs {N_ECHECS}, sautés {len(SAUTES)}) ; rejeu : {dict(DEC)} ; perf : {PERF}")


if __name__ == "__main__":
    construire()
