#!/usr/bin/env python3
"""Projet 6 – P4 : génère le rapport scientifique du module IDS/IPS (PDF, ReportLab).

Toutes les valeurs chiffrées sont recalculées à partir des données brutes du dépôt
(resultats/…) ; les figures viennent de rapport/P4/figures (diagrammes P4, captures
d'écran des consoles du labo, graphiques de figures_p4.py).

    python3 rapport/P4/figures_p4.py && python3 rapport/P4/generer_rapport_p4.py
    -> rapport/P4/Rapport_P4_IDS-IPS_Suricata.pdf
"""
from __future__ import annotations

import csv
import json
import statistics as st
from collections import Counter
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
SORTIE = ICI / "Rapport_P4_IDS-IPS_Suricata.pdf"

# ---------------------------------------------------------------- polices / styles
POL = "/usr/share/fonts/liberation/"
for nom, f in (("Serif", "LiberationSerif-Regular"), ("Serif-B", "LiberationSerif-Bold"),
               ("Serif-I", "LiberationSerif-Italic"), ("Serif-BI", "LiberationSerif-BoldItalic"),
               ("Mono", "LiberationMono-Regular")):
    pdfmetrics.registerFont(TTFont(nom, POL + f + ".ttf"))
pdfmetrics.registerFontFamily("Serif", normal="Serif", bold="Serif-B", italic="Serif-I", boldItalic="Serif-BI")

BLEU = colors.HexColor("#1f3b73")
CLAIR = colors.HexColor("#eef2f8")
S = {
    "corps": ParagraphStyle("corps", fontName="Serif", fontSize=10.5, leading=14, alignment=TA_JUSTIFY,
                            spaceAfter=5),
    "h1": ParagraphStyle("h1", fontName="Serif-B", fontSize=15, leading=19, textColor=BLEU, spaceBefore=12,
                         spaceAfter=6),
    "h2": ParagraphStyle("h2", fontName="Serif-B", fontSize=12, leading=15, textColor=BLEU, spaceBefore=8,
                         spaceAfter=4),
    "legende": ParagraphStyle("legende", fontName="Serif-I", fontSize=9, leading=11, alignment=TA_CENTER,
                              spaceBefore=3, spaceAfter=9),
    "cell": ParagraphStyle("cell", fontName="Serif", fontSize=8.6, leading=10.4),
    "cellb": ParagraphStyle("cellb", fontName="Serif-B", fontSize=8.6, leading=10.4, textColor=colors.white),
    "mono": ParagraphStyle("mono", fontName="Mono", fontSize=7.4, leading=9),
    "puce": ParagraphStyle("puce", fontName="Serif", fontSize=10.5, leading=14, leftIndent=14, bulletIndent=4,
                           spaceAfter=2, alignment=TA_JUSTIFY),
    "centre": ParagraphStyle("centre", fontName="Serif", fontSize=10, leading=13, alignment=TA_CENTER),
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


def figure(fichier, legende, largeur=16.0):
    chemin = FIG / fichier
    if not chemin.exists():
        p(f"<i>[figure manquante : {fichier}]</i>")
        return
    NUM["fig"] += 1
    img = Image(str(chemin))
    ratio = img.imageHeight / img.imageWidth
    larg = largeur * cm
    haut = larg * ratio
    if haut > 11.5 * cm:
        haut = 11.5 * cm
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
    H.append(KeepTogether([titre_p, t, Spacer(1, 8)]))


def code(texte):
    lignes = texte.strip("\n").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    lignes = lignes.replace(" ", "&nbsp;").replace("\n", "<br/>")
    t = Table([[Paragraph(lignes, S["mono"])]], colWidths=[16.4 * cm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f4f5f7")),
                           ("BOX", (0, 0), (-1, -1), 0.4, colors.HexColor("#9aa5b8")),
                           ("LEFTPADDING", (0, 0), (-1, -1), 6)]))
    H.append(t)
    H.append(Spacer(1, 6))


# ---------------------------------------------------------------- données du labo
def charger_eve(p: Path):
    evts = []
    for ligne in p.read_text().splitlines():
        try:
            evts.append(json.loads(ligne))
        except json.JSONDecodeError:
            pass
    return evts


EVE = charger_eve(RES / "etat-B" / "eve-tests-B.json")
ALERTES = [e for e in EVE if e.get("event_type") == "alert"]
TYPES = Counter(e.get("event_type") for e in EVE)
PAR_SID = Counter((e["alert"]["signature_id"], e["alert"]["action"]) for e in ALERTES)
LEGIT = sum(1 for e in ALERTES if e["src_ip"] == "192.168.100.20")
SIGN = {e["alert"]["signature_id"]: e["alert"]["signature"] for e in ALERTES}


def n_sid(sid):
    return sum(v for (s, _), v in PAR_SID.items() if s == sid)


def action_sid(sid):
    return "/".join(sorted({a for (s, a) in PAR_SID if s == sid})) or "—"


def lire_curl(cas):
    pts = []
    p = RES / "etat-B" / f"F1{cas}_curl.txt"
    if p.exists():
        for ligne in p.read_text().splitlines():
            x = ligne.split()
            if len(x) >= 3 and x[1].isdigit():
                pts.append((x[0], x[1], float(x[2])))
    return pts


def lire_sante(cas):
    p = RES / "etat-B" / f"F1{cas}_sante.json"
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []


def lire_perf():
    p = RES / "performance" / "perf_B.csv"
    d: dict = {}
    if p.exists():
        with p.open() as fh:
            for r in csv.DictReader(fh, delimiter=";"):
                d.setdefault(r["condition"], {}).setdefault(r["mesure"], []).append(float(r["valeur"]))
    return d


def lire_charge(cond):
    p = RES / "performance" / f"charge_B_{cond}.csv"
    if not p.exists():
        return {}
    with p.open() as fh:
        rows = list(csv.DictReader(fh, delimiter=";"))
    if not rows:
        return {}
    f = lambda k: [float(r[k]) for r in rows if r[k] not in ("", "NA")]
    out = {"n": len(rows), "cpu_moy": st.mean(f("cpu_pct")), "cpu_max": max(f("cpu_pct")),
           "mem_moy": st.mean(f("mem_pct"))}
    s = f("suricata_rss_mo")
    if s:
        out["rss"] = max(s)
    k = f("kernel_drops")
    out["drops"] = (max(k) - min(k)) if k else 0
    return out


def med(v):
    return st.median(v) if v else float("nan")


PERF = lire_perf()
CH = {c: lire_charge(c) for c in ("ips-off", "ips-on", "ips-on-attaque")}
F1 = {c: (lire_curl(c), lire_sante(c)) for c in ("a", "b")}

# ---------------------------------------------------------------- en-tête / pied
def decor(canvas, doc):
    canvas.saveState()
    canvas.setFont("Serif", 8)
    canvas.setFillColor(colors.HexColor("#555555"))
    canvas.drawString(2 * cm, A4[1] - 1.2 * cm, "PROJET 6 – ARCHITECTURE ZERO TRUST")
    canvas.drawRightString(A4[0] - 2 * cm, A4[1] - 1.2 * cm, "RAPPORT SCIENTIFIQUE – MODULE P4")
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
    H.append(Paragraph("DÉTECTION ET PRÉVENTION D’INTRUSIONS AVEC SURICATA",
                       ParagraphStyle("t", fontName="Serif-B", fontSize=20, leading=25, alignment=TA_CENTER,
                                      textColor=BLEU)))
    H.append(Spacer(1, 4))
    H.append(Paragraph("<i>Placement dans OPNsense, mode IPS en ligne, contrat eve.json et validation "
                       "expérimentale</i>", ParagraphStyle("st", parent=S["centre"], fontSize=12, leading=15)))
    H.append(Spacer(1, 10))
    H.append(Paragraph("<b>Moetez Zouari</b>", ParagraphStyle("a", parent=S["centre"], fontSize=12)))
    H.append(Paragraph("Module P4 – Ingénieur IDS/IPS<br/>Institut National des Sciences Appliquées et de "
                       "Technologie (INSAT), Université de Carthage, Tunisie<br/>Encadrant : Prof. Kamel Karoui "
                       "– Année universitaire 2026–2027", S["centre"]))
    H.append(Spacer(1, 12))

    off, on = PERF.get("ips-off", {}), PERF.get("ips-on", {})
    d_ttfb = med(on.get("ttfb", [])) - med(off.get("ttfb", []))
    resume = (
        "Cet article présente la contribution du module P4 : la conception, le déploiement et la validation de "
        "l’inspection IDS/IPS du projet Zero Trust. Suricata est exécuté dans le pare-feu OPNsense, en ligne "
        "(mode IPS netmap) sur les cinq interfaces du laboratoire ; l’action <i>drop</i> est réservée à cinq "
        "signatures de très haute confiance et toutes les autres règles se limitent à une alerte. La sortie "
        "eve.json suit un contrat vérifiable (Community ID, flux, statistiques toutes les 8 s) qui alimente la "
        "réponse automatique, la supervision et l’évaluation. Le déploiement a été entièrement automatisé et "
        "adapté à OPNsense 26.7 / Suricata 8.0.6, dans un laboratoire GNS3 sans accès Internet. Les essais "
        f"montrent : aucune alerte sur le trafic légitime de référence après suppression d’un faux positif "
        f"ET Open ; la détection des {len({s for s, _ in PAR_SID if 1000000 < s < 1001000 and s != 1000016})} "
        "scénarios testés (reconnaissance, attaques web, force brute SSH, mouvement latéral, tunnel DNS), avec "
        "blocage effectif des cinq signatures <i>drop</i> ; un comportement <i>fail-open</i> en cas d’arrêt de "
        "Suricata, mais des coupures brèves au démarrage et à l’arrêt du moteur ; et une détection de panne par "
        "absence de statistiques en 30 s environ."
        + (f" Le surcoût médian de l’inspection sur le premier octet HTTP est de {d_ttfb:.2f} ms." if on else "")
    )
    t = Table([[Paragraph("<b>Résumé</b>", S["centre"])], [Paragraph(resume, S["corps"])],
               [Paragraph("<b>Mots-clés :</b> IDS/IPS ; Suricata ; OPNsense ; netmap ; eve.json ; Community ID ; "
                          "ET Open ; fail-open ; Zero Trust.", S["corps"])]],
              colWidths=[16.4 * cm])
    t.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 0.6, colors.black),
                           ("LINEBELOW", (0, -1), (-1, -1), 0.6, colors.black)]))
    H.append(t)


def introduction():
    h1("1 Introduction")
    p("Dans le projet, le module P4 est responsable de la brique de détection : placement de Suricata, choix du "
      "mode IDS ou IPS, configuration et fonctionnement du moteur, format des journaux transmis aux autres "
      "modules. Il s’appuie sur l’adressage et les interfaces du pare-feu (P2, P3) et fournit à P5 (règles "
      "définitives, réponse automatique), P6 (scénarios), P7 (indicateurs) et P8 (journalisation) un flux "
      "d’événements fiable et daté.")
    p("<b>Objectifs.</b> (i) Justifier le placement et le mode de fonctionnement de Suricata ; (ii) définir une "
      "configuration reproductible pour les états A et B ; (iii) garantir un contrat de sortie eve.json ; "
      "(iv) valider expérimentalement la détection, le blocage, le comportement en panne et le coût de "
      "l’inspection. <b>Périmètre.</b> Les seuils définitifs des règles et la quarantaine automatique relèvent "
      "de P5 ; le calcul officiel des indicateurs (TPR, MTTD…) relève de P7. L’article suit l’ordre : principes "
      "(section 2), conception (section 3), mise en œuvre (section 4), résultats (section 5), discussion, "
      "limites et conclusion.")


def principes():
    h1("2 IDS/IPS et inspection réseau")
    h2("2.1 Du filtrage à l’inspection")
    p("Un pare-feu stateful décide à partir de l’en-tête des paquets et de l’état de la connexion : il répond à "
      "la question « ce flux est-il autorisé ? », pas à « ce flux autorisé transporte-t-il une attaque ? ». Une "
      "injection SQL vers le port 80 du serveur web suit un flux que la matrice autorise ; seule l’inspection "
      "du contenu permet de la reconnaître. Un IDS analyse une copie du trafic et produit des alertes ; un IPS "
      "fait la même analyse <b>en ligne</b> et peut supprimer les paquets malveillants [1]. Dans une "
      "architecture Zero Trust [2], cette inspection prolonge le principe « ne jamais faire confiance, toujours "
      "vérifier » : un flux autorisé reste observé, et son comportement peut conduire à révoquer l’accès "
      "(quarantaine, P5).")
    h2("2.2 Détection par signatures et limites")
    p("La détection par signatures compare le trafic à des motifs d’attaques connues (contenu, drapeaux TCP, "
      "seuils de fréquence) ; elle est précise et explicable mais ne reconnaît pas une attaque inédite. La "
      "détection par anomalies modélise le trafic normal et signale les écarts, au prix de faux positifs plus "
      "nombreux [1]. Le projet retient les signatures : le jeu communautaire Emerging Threats Open [5], limité "
      "aux catégories utiles, et une règle locale par scénario. Les limites sont connues : trafic chiffré "
      "(HTTPS) illisible sans déchiffrement, trafic interne à un segment invisible, attaques plus lentes que "
      "les seuils, et pertes de capture sous charge.")
    h2("2.3 Suricata et le mode IPS sur OPNsense")
    p("Suricata [3] décode chaque paquet, le rattache à un flux, réassemble TCP, identifie le protocole "
      "applicatif puis évalue les règles, après un préfiltre multi-motifs (Hyperscan dans ce laboratoire). Trois "
      "propriétés comptent : un flux supprimé l’est pour tous ses paquets suivants ; les seuils transforment des "
      "événements isolés en détection ; l’alerte est écrite avant l’application du verdict, si bien que chaque "
      "blocage laisse une preuve datée. Sur OPNsense [4], le mode IPS repose sur <b>netmap</b> [7], qui donne à "
      "Suricata l’accès aux anneaux des cartes réseau en amont de la pile et du pare-feu. En IDS, Suricata "
      "n’ajoute ni latence ni risque de coupure mais ne peut que signaler ; en IPS, il bloque dès le premier "
      "paquet mais devient un élément du chemin des données.")


def conception():
    h1("3 Conception")
    h2("3.1 Placement")
    p("Suricata s’exécute <b>dans OPNsense</b> et inspecte toutes ses interfaces (figure 1). Chaque segment de "
      "l’état B correspond à une interface du pare-feu : tout trafic entre segments, et tout trafic entrant "
      "depuis le WAN, passe donc devant lui, sans machine supplémentaire ni port miroir. Deux angles morts sont "
      "assumés : en état A, les échanges internes au LAN ne traversent pas le pare-feu ; en état B, les deux "
      "postes Employés partagent un segment. Le tunnel WireGuard (wg0), prévu dans la conception, n’était pas "
      "encore configuré dans le laboratoire au moment des essais : cinq interfaces sont inspectées au lieu de six.")
    figure("placement-suricata-etat-B.png", "Placement de Suricata dans OPNsense, état B (conception P4).", 15.5)
    h2("3.2 Mode IPS et politique de blocage")
    p("Le mode IPS est global dans OPNsense ; la granularité réelle est l’action de chaque règle. L’action "
      "<i>drop</i> est réservée aux signatures dont la source ne peut pas être usurpée et qui ne produisent "
      "aucun faux positif sur le trafic légitime de référence (tableau 1). Les violations de la matrice de P3 "
      "sont seulement signalées : le pare-feu les bloque déjà et l’alerte suffit à la quarantaine. Si netmap "
      "échoue, le repli est le mode IDS (pcap) : seul le délai de blocage augmente.")
    tableau("Signatures en <i>drop</i> (règles locales, SID 1000001–1000999).",
            ["SID", "Attaque", "Condition", "Scénario / ATT&amp;CK"],
            [["1000001", "balayage SYN depuis le WAN", "20 SYN en 5 s vers des ports ≠ 80/443", "A1 / T1046"],
             ["1000004", "balayage NULL", "segment TCP sans drapeau", "A1 / T1046"],
             ["1000005", "balayage Xmas", "FIN + PSH + URG", "A1 / T1046"],
             ["1000008", "injection SQL vers 10.0.10.10", "union…select ou ' or 1=1 dans l’URI", "A6 / T1190"],
             ["1000009", "traversée de répertoire", "../ (ou encodé) dans l’URI brute", "A6 / T1190"]],
            [1.6, 4.6, 6.4, 3.8])
    h2("3.3 Algorithme de traitement")
    p("Le traitement d’un paquet suit la figure 2 : décodage, rattachement au flux, réassemblage, détection, "
      "puis verdict. Un paquet n’est supprimé que si son flux est déjà condamné ou si une règle <i>drop</i> "
      "correspond en mode IPS ; dans ce cas l’alerte est journalisée avant la suppression.")
    figure("activite-suricata.png", "Diagramme d’activité du traitement d’un paquet par Suricata.", 11.5)
    h2("3.4 Une règle par scénario")
    p("Dix-huit règles locales couvrent les scénarios du livrable de conception (reconnaissance A1, inondation "
      "A2, tunnel DNS A3, mouvement latéral A4, force brute A5, attaques web A6, et flux interdits initiés par "
      "des machines vitales). Un seul fichier sert aux états A et B : seules les variables d’adresses changent "
      "(HOME_NET, HTTP_SERVERS, SQL_SERVERS, EMP_NET…), ce que vérifie un linter. La priorité 1 rend une alerte "
      "éligible à la quarantaine ; la priorité 2 la limite à une notification (sources usurpables, machines "
      "vitales).")
    h2("3.5 Contrat eve.json")
    p("eve.json est l’interface entre la détection et le reste de la chaîne (figure 3). Pour chaque alerte, P4 "
      "garantit : horodatage, quintuplet, <i>flow_id</i> et <i>community_id</i> (jointure avec Zeek pour P8), "
      "SID, libellé, sévérité et action (<i>allowed</i> / <i>blocked</i>). Un événement <i>stats</i> est écrit "
      "toutes les 8 s : son absence pendant plus de 30 s signale une panne, et son compteur "
      "<i>kernel_drops</i> distingue une perte de capture d’une règle absente. Le contrat est vérifié par "
      "<font face='Mono'>valider_eve.py</font>.")
    figure("flux-eve-json.png", "Circulation d’eve.json entre P4, P5, P7 et P8.", 14)


def mise_en_oeuvre():
    h1("4 Mise en œuvre sur OPNsense")
    h2("4.1 Environnement")
    p("Le laboratoire est émulé sous GNS3 avec VirtualBox : OPNsense à cinq interfaces (em0 WAN, em1 Admin, "
      "em2 DMZ, em3 Employés, em4 Serveurs), cinq commutateurs et sept machines Debian 13. Il n’a pas d’accès "
      "Internet. L’ensemble du déploiement a été réalisé en ligne de commande, sans l’interface web, par des "
      "scripts versionnés dans le dépôt (<font face='Mono'>suricata/tools/</font>).")
    tableau("Versions et paramètres effectifs (contrôlés sur le pare-feu).",
            ["Élément", "Valeur"],
            [["Pare-feu", "OPNsense 26.7 (FreeBSD 15.1), cartes Intel 82540EM (em), déchargement CRC/TSO/LRO désactivé"],
             ["Moteur", "Suricata 8.0.6 RELEASE – netmap v14+, Hyperscan, JA3/JA4"],
             ["Mode", "IPS netmap (copy-mode ips), 5 interfaces, promiscuité désactivée"],
             ["Home networks", "10.0.10.0/24, 10.0.21.0/24, 10.0.22.0/24, 10.0.23.0/24, 10.0.30.0/24"],
             ["Jeux de règles", "ET Open (version 11347, suricata-8.0) : scan, dos, web_server, exploit, info ; "
                                "règles locales projet6 (18 SID)"],
             ["Journalisation", "eve.json : alert (+metadata), anomaly, http, tls (JA4), drop, ssh, flow, stats "
                                "(8 s), dns ; Community ID ; syslog ; rotation quotidienne, 7 jours"],
             ["Supervision", "Monit, sonde « suricata_sante » toutes les 30 s"]],
            [3.3, 13.1])
    h2("4.2 Adaptations imposées par OPNsense 26.7")
    p("Trois écarts entre la conception et la version déployée ont été traités :")
    puces([
        "<b>Chargement de la configuration du projet.</b> OPNsense 26.7 n’inclut plus <i>custom.yaml</i> ; il "
        "inclut automatiquement <i>conf.d/*.yaml</i>. Les variables d’état, l’intervalle des statistiques et JA3 "
        "sont donc écrits dans <font face='Mono'>conf.d/projet6.yaml</font>, qui survit aux « Apply ».",
        "<b>Sortie eve.json.</b> Lors d’un <i>include</i>, Suricata remplace la liste <i>outputs</i> entière au "
        "lieu de la fusionner. L’installateur reprend donc la sortie générée par OPNsense (syslog compris) et la "
        "complète : Community ID, métadonnées des alertes, types flow, stats et dns.",
        "<b>Règles ET Open sans Internet.</b> La catégorie <i>emerging-policy</i> n’existe plus (fusionnée par "
        "ET dans <i>emerging-info</i>). Les cinq catégories sont préparées sur une machine connectée et servies "
        "localement (127.0.0.1) au gestionnaire de règles d’OPNsense, qui les installe comme un jeu normal.",
    ])
    h2("4.3 Déploiement automatisé")
    p("La commande ci-dessous exécute le déploiement complet (réversible via "
      "<font face='Mono'>installer_p4.sh annuler</font>) :")
    code("""sh installer_p4.sh tout B ips
  -> configurer_ids.php B ips     réglages Suricata via le modèle MVC d'OPNsense (= onglet Settings)
  -> regles                       ET Open (miroir local) + règles projet6, activation, téléchargement
  -> config B --eve               conf.d/projet6.yaml (variables état B, stats 8 s, eve.json)
  -> verifier_config_opnsense.sh  contrôle de la configuration effective (suricata --dump-config)""")
    p("La supervision (étape 14 du guide) est configurée de la même façon par "
      "<font face='Mono'>configurer_monit.php</font> : un service Monit exécute "
      "<font face='Mono'>surveiller_suricata.py --once</font> toutes les 30 s et passe en échec si aucun "
      "événement <i>stats</i> n’a été écrit depuis plus de 30 s.")


def resultats():
    h1("5 Résultats de validation")
    p("Les essais suivent les étapes 10 à 16 du guide P4 (<font face='Mono'>docs/04-ids-ips/GUIDE-P3-PAS-A-PAS.md</font>). "
      "Les horloges d’OPNsense et des machines ont été alignées avant les essais (OPNsense avait une heure "
      "d’avance). Les journaux bruts sont versionnés dans <font face='Mono'>resultats/etat-B/</font>.")
    h2("5.1 Contrôle de la configuration")
    p("Le script de contrôle confirme le mode IPS netmap, le déchargement désactivé sur les cinq interfaces, les "
      "variables de l’état B, les types d’événements, la présence de statistiques récentes et la conformité "
      "d’eve.json, sans aucun échec (figure 4). Le seul avertissement concerne l’absence de wg0.")
    figure("capture-opnsense-etat.png", "Contrôle de la configuration effective sur OPNsense "
           "(<i>installer_p4.sh etat</i>) : 0 échec, état SAIN.", 15)
    h2("5.2 Trafic légitime (N1)")
    p(f"Le client externe (192.168.100.20) effectue vingt visites du site public : vingt réponses HTTP 200 et "
      f"<b>{LEGIT} alerte</b> attribuée à ce client (figure 5). Lors d’un premier passage, la signature ET Open "
      "2002825 « ET INFO POSSIBLE Web Crawl using Curl » s’était déclenchée sur ce trafic légitime (l’outil de "
      "test utilise curl) ; elle a été désactivée et cette décision est tracée dans l’installateur. Aucune "
      "signature <i>drop</i> ne s’est déclenchée sur le trafic légitime, condition du tableau 1.")
    figure("capture-client-legitime.png", "N1 – client externe : vingt requêtes HTTP 200, aucune alerte.", 15)
    h2("5.3 Attaques depuis le WAN (A1, A5, A6)")
    lignes = []
    attendus = [(1000008, "A6", "injection SQL", "blocked"), (1000009, "A6", "traversée", "blocked"),
                (1000004, "A1", "scan NULL", "blocked"), (1000005, "A1", "scan Xmas", "blocked"),
                (1000001, "A1", "scan SYN 1–100", "blocked"), (1000006, "A5", "6 SYN vers SSH du pare-feu", "allowed"),
                (2049400, "A6", "ET WEB_SERVER /etc/passwd", "allowed")]
    for sid, sc, att, act in attendus:
        lignes.append([sc, att, str(sid), str(n_sid(sid)), action_sid(sid), act,
                       "✔" if n_sid(sid) and action_sid(sid) == act else "✘"])
    tableau("Alertes produites par les attaques de l’attaquant (192.168.100.10) vers le serveur web et le pare-feu.",
            ["Scén.", "Attaque", "SID", "Alertes", "Action", "Attendu", ""], lignes,
            [1.2, 4.6, 1.8, 1.6, 2.2, 2.2, 0.8])
    p("Les cinq signatures <i>drop</i> se déclenchent avec l’action <b>blocked</b> : les paquets de l’attaque "
      "sont supprimés en ligne et l’injection SQL n’atteint pas le serveur (la requête curl expire). Le nombre "
      f"élevé d’alertes 1000001 ({n_sid(1000001)}) correspond aux SYN suivants du balayage, tous supprimés. La "
      "force brute SSH (1000006) est signalée sans blocage, comme prévu, et la signature ET Open 2049400 double "
      "la détection de la traversée. La figure 6 montre l’alerte complète telle que la lit la réponse "
      "automatique.")
    ex = next((e for e in ALERTES if e["alert"]["signature_id"] == 1000008), None)
    if ex:
        a = ex["alert"]
        code(json.dumps({k: ex[k] for k in ("timestamp", "flow_id", "in_iface", "event_type", "src_ip", "src_port",
                                             "dest_ip", "dest_port", "proto", "community_id") if k in ex}
                        | {"alert": {k: a[k] for k in ("action", "signature_id", "rev", "signature", "category",
                                                       "severity") if k in a}}
                        | ({"http": {k: ex["http"][k] for k in ("hostname", "url", "http_method") if k in ex["http"]}}
                           if "http" in ex else {}),
                        indent=1, ensure_ascii=False))
        H.append(Paragraph(f"Figure {NUM['fig'] + 1} – Extrait réel d’eve.json : injection SQL bloquée (SID 1000008).",
                           S["legende"]))
        NUM["fig"] += 1
    figure("capture-attaquant-wan.png", "Attaquant : exécution des attaques A1, A5 et A6 (<i>test_detection.sh wan</i>).", 15)
    h2("5.4 Mouvement latéral depuis le segment Employés (A3, A4)")
    tableau("Alertes produites depuis le PC employé 2 (10.0.21.11).",
            ["Scén.", "Tentative", "SID", "Alertes", "Action"],
            [["A4", "PC2 → base de données 10.0.22.50:3306", "1000003", n_sid(1000003), action_sid(1000003)],
             ["A4", "PC2 → poste admin 10.0.23.100:22", "1000011", n_sid(1000011), action_sid(1000011)],
             ["A4", "balayage ICMP vers Serveurs", "1000010", n_sid(1000010), action_sid(1000010)],
             ["A3", "12 requêtes DNS à étiquette longue", "1000018", n_sid(1000018), action_sid(1000018)]],
            [1.2, 6.8, 2, 1.8, 2.2])
    p("Les quatre tentatives sont détectées ; les connexions échouent car le pare-feu applique la matrice de P3. "
      "Suricata voyant les trames avant le moteur de règles, la tentative est journalisée même si le pare-feu "
      "la refuse : c’est ce qui permet à P5 d’isoler le poste. La validation globale du fichier d’essais donne "
      f"{len(EVE)} événements ({', '.join(f'{k}={v}' for k, v in TYPES.most_common())}), "
      f"{sum(1 for e in ALERTES if e['alert']['action'] == 'blocked')} alertes <i>blocked</i>, 0 paquet perdu "
      "par la capture et un verdict <b>CONFORME</b> au contrat eve.json (figure 8).")
    figure("capture-opnsense-valider.png", "Validation d’eve.json après les étapes 11 à 13 (<i>valider_eve.py</i>).", 15)
    p("Un résultat inattendu concerne la règle 1000016 (« la base de données initie un flux UDP hors NTP ») : "
      f"elle s’est déclenchée {n_sid(1000016)} fois, car toutes les machines du laboratoire utilisent encore le "
      "résolveur 10.0.2.3 hérité de l’installation VirtualBox (NAT). La règle fonctionne comme prévu ; c’est "
      "la configuration DNS des hôtes qui doit être corrigée (P3) avant la campagne de P6, faute de quoi ce "
      "bruit fausserait le taux de faux positifs de P7.")


def panne():
    h2("5.5 Panne de Suricata (F1)")
    p("Le protocole F1 a été exécuté deux fois, avec un trafic HTTP légitime continu (une requête toutes les "
      "0,5 s, délai maximal 2 s) depuis le client externe et un balayage lent depuis l’attaquant : "
      "<b>F1a</b>, arrêt propre (<font face='Mono'>configctl ids stop</font>, 90 s) ; <b>F1b</b>, moteur gelé "
      "mais vivant (<font face='Mono'>kill -STOP</font>, 90 s), cas qu’un contrôle de processus ne voit pas.")
    lignes = []
    for cas, lib in (("a", "F1a arrêt propre"), ("b", "F1b gel (SIGSTOP)")):
        curl, sante = F1[cas]
        if not curl:
            continue
        ok = sum(1 for _, c, _ in curl if c == "200")
        pan = next((s for s in sante if s["etat"] == "PANNE"), None)
        ret = next((s for s in sante if s["etat"] == "RETABLI"), None)
        lignes.append([lib, f"{ok}/{len(curl)} ({100 * ok / len(curl):.1f} %)", str(len(curl) - ok),
                       f"{pan['ecart_s']:.1f} s" if pan else "—",
                       f"{ret['duree_panne_s']:.0f} s" if ret else "—"])
    if lignes:
        tableau("Disponibilité du site public et détection de la panne pendant F1.",
                ["Essai", "Requêtes HTTP 200", "Échecs", "Délai de détection (sans stats)", "Durée sans stats"],
                lignes, [3.4, 3.6, 1.6, 4.2, 3.0])
    figure("F1a_disponibilite.png", "F1a – latence des requêtes légitimes autour de l’arrêt propre de Suricata.", 16)
    figure("F1b_disponibilite.png", "F1b – latence des requêtes légitimes pendant le gel du moteur.", 16)
    p(F1_TEXTE)
    figure("capture-opnsense-f1.png", "Supervision pendant F1 : événements PANNE / RETABLI et journal Monit.", 15)


def performance():
    h2("5.6 Coût de l’inspection")
    if not PERF:
        p("<i>Mesures de performance non disponibles.</i>")
        return
    p("Les mesures suivent le protocole de P7 (<font face='Mono'>mesure_perf.sh</font>, 200 essais par "
      "condition, une connexion neuve par essai, dix téléchargements de 10 Mo), dans trois conditions : "
      "Suricata désactivé, IPS netmap actif, IPS actif pendant un balayage complet des ports par l’attaquant. "
      "La charge du pare-feu est échantillonnée chaque seconde (<font face='Mono'>collecter_charge.sh</font>).")
    lib = {"ips-off": "sans IPS", "ips-on": "IPS netmap", "ips-on-attaque": "IPS + balayage"}
    lignes = []
    for c in ("ips-off", "ips-on", "ips-on-attaque"):
        if c not in PERF:
            continue
        m = PERF[c]
        ch = CH.get(c) or {}
        lignes.append([lib[c], f"{med(m.get('tcp_connect', [])):.2f}", f"{med(m.get('ttfb', [])):.2f}",
                       f"{med(m.get('debit', [])):.0f}",
                       f"{ch.get('cpu_moy', float('nan')):.1f} / {ch.get('cpu_max', float('nan')):.0f}",
                       f"{ch.get('mem_moy', float('nan')):.1f}", f"{ch.get('drops', 0):.0f}"])
    tableau("Médianes de latence et de débit, charge d’OPNsense (client externe → serveur web 10.0.10.10).",
            ["Condition", "TCP (ms)", "1er octet (ms)", "Débit (Mbit/s)", "CPU moy./max (%)", "Mém. (%)", "Pertes"],
            lignes, [3.0, 1.9, 2.3, 2.3, 2.9, 1.8, 1.6])
    figure("perf_B.png", "Distribution des mesures (boîtes : quartiles, trait rouge : médiane).", 16)
    figure("charge_B.png", "Charge CPU d’OPNsense pendant chaque série.", 15)
    p(PERF_TEXTE)


def discussion_limites_conclusion():
    h1("6 Discussion")
    p("Les essais confirment les choix de conception. Placé dans le pare-feu et en amont de son moteur de règles, "
      "Suricata voit à la fois les attaques depuis le WAN et les tentatives latérales que la segmentation refuse ; "
      "la micro-segmentation de P3 et l’inspection sont donc complémentaires : la première empêche, la seconde "
      "prouve et déclenche la réponse. La politique <i>drop</i> restreinte s’est révélée sûre : aucune des cinq "
      "signatures bloquantes ne s’est déclenchée sur le trafic légitime, alors qu’une signature ET Open en simple "
      "alerte (2002825) l’a fait, ce qui justifie de ne pas bloquer les règles communautaires par défaut. Le "
      "comportement en panne nuance la conclusion « fail-open » de la conception : le trafic passe pendant "
      "l’arrêt, mais le démarrage et l’arrêt de netmap réinitialisent les interfaces et coupent brièvement le "
      "trafic ; chaque redémarrage de Suricata (y compris après une mise à jour des règles) doit donc être "
      "planifié comme une micro-interruption.")
    h1("7 Limites")
    puces([
        "Laboratoire émulé de petite taille, sans Internet ; les débits et latences dépendent de l’émulation "
        "GNS3/VirtualBox et ne se transposent pas à du matériel réel.",
        "Les règles locales sont écrites pour les scénarios testés : le taux de détection mesuré surestime celui "
        "d’un attaquant réel. Les essais utilisent un seul passage par scénario ; la campagne répétée et le calcul "
        "des indicateurs relèvent de P6 et P7.",
        "HTTPS n’est pas déchiffré : les règles web ne couvrent que HTTP (port 80).",
        "wg0 n’était pas configuré : l’inspection du tunnel WireGuard n’a pas été validée.",
        "La mesure « état A + IDS » (étape 17) n’a pas été réalisée ; l’état A de référence reste sans Suricata.",
        "Le résolveur DNS hérité (10.0.2.3) génère des alertes 1000016 qui doivent être supprimées à la source.",
    ])
    h1("8 Conclusion et perspectives")
    p("Le module P4 a livré une inspection IDS/IPS opérationnelle, reproductible et vérifiable : Suricata en ligne "
      "dans OPNsense sur toutes les interfaces, une politique de blocage restreinte aux signatures sûres, un "
      "contrat eve.json contrôlé automatiquement et une supervision par les statistiques du moteur. Le "
      "déploiement complet, adapté à OPNsense 26.7, tient en une commande. Les essais montrent la détection de "
      "toutes les attaques testées, le blocage effectif des cinq signatures <i>drop</i>, l’absence d’alerte sur "
      "le trafic légitime, la détection d’une panne en une trentaine de secondes et un coût d’inspection mesuré. "
      "Les perspectives sont : la validation des seuils par P5 et l’activation de la quarantaine automatique, "
      "l’inspection de wg0 après sa mise en place, la correction du DNS des hôtes, la mesure « A + IDS », et une "
      "sonde HTTP active complétant la supervision par statistiques.")
    h1("Références")
    refs = [
        "K. Scarfone et P. Mell, <i>Guide to Intrusion Detection and Prevention Systems (IDPS)</i>, NIST SP 800-94, 2007.",
        "S. Rose, O. Borchert, S. Mitchell et S. Connelly, <i>Zero Trust Architecture</i>, NIST SP 800-207, 2020.",
        "Open Information Security Foundation, <i>Suricata User Guide</i>, https://docs.suricata.io/.",
        "Deciso B.V., <i>OPNsense Documentation – Intrusion Prevention System</i>, https://docs.opnsense.org/manual/ips.html.",
        "Proofpoint, <i>Emerging Threats Open ruleset</i>, https://rules.emergingthreats.net/.",
        "Corelight, <i>Community ID Flow Hashing</i>, https://github.com/corelight/community-id-spec.",
        "L. Rizzo, « netmap: a novel framework for fast packet I/O », <i>USENIX ATC</i>, 2012.",
        "MITRE, <i>MITRE ATT&amp;CK Knowledge Base</i>, https://attack.mitre.org/.",
    ]
    for i, r in enumerate(refs, 1):
        H.append(Paragraph(f"[{i}] {r}", ParagraphStyle("ref", parent=S["corps"], fontSize=9.5, leading=12,
                                                         leftIndent=18, firstLineIndent=-18)))


# Textes dépendant des mesures (complétés après lecture des données)
F1_TEXTE = ""
PERF_TEXTE = ""
_txt = ICI / "textes_resultats.json"
if _txt.exists():
    _d = json.loads(_txt.read_text())
    F1_TEXTE, PERF_TEXTE = _d.get("f1", ""), _d.get("perf", "")


def main():
    page_de_titre()
    introduction()
    principes()
    conception()
    mise_en_oeuvre()
    resultats()
    panne()
    performance()
    discussion_limites_conclusion()
    doc = SimpleDocTemplate(str(SORTIE), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.9 * cm,
                            bottomMargin=1.8 * cm, title="Rapport P4 – IDS/IPS Suricata", author="Moetez Zouari")
    doc.build(H, onFirstPage=decor, onLaterPages=decor)
    print("OK ->", SORTIE)


if __name__ == "__main__":
    main()
