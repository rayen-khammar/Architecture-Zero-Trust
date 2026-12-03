"""Contrat de sortie eve.json garanti par P4 (docs/04-ids-ips/05-contrat-eve-json.md).

Module partagé par valider_eve.py, surveiller_suricata.py et les tests.
Bibliothèque standard uniquement.
"""
from __future__ import annotations

import re
from datetime import datetime

# Champs garantis par type d'événement (chemins pointés).
CHAMPS_COMMUNS = ["timestamp", "event_type"]
CHAMPS_FLUX = ["flow_id", "src_ip", "dest_ip", "proto", "community_id"]
CHAMPS_PAR_TYPE: dict[str, list[str]] = {
    "alert": CHAMPS_FLUX + ["alert.signature_id", "alert.signature", "alert.severity",
                            "alert.action", "alert.category", "alert.rev"],
    "flow": CHAMPS_FLUX + ["flow.start", "flow.end", "flow.pkts_toserver", "flow.pkts_toclient",
                           "flow.bytes_toserver", "flow.bytes_toclient", "flow.alerted"],
    "tls": CHAMPS_FLUX + ["tls.version"],
    "stats": ["stats.uptime", "stats.capture.kernel_packets", "stats.capture.kernel_drops"],
}
PROTOS_AVEC_PORTS = {"TCP", "UDP", "SCTP"}
ACTIONS_ALERTE = {"allowed", "blocked"}
TYPES_CONNUS = {"alert", "anomaly", "flow", "netflow", "http", "dns", "tls", "ssh", "fileinfo",
                "stats", "drop", "smtp", "dhcp", "quic", "ftp", "ftp_data", "smb", "krb5", "snmp",
                "rdp", "sip", "mqtt", "ike", "nfs", "tftp", "http2", "pgsql", "engine", "frame"}
COMMUNITY_ID_RE = re.compile(r"^1:[A-Za-z0-9+/]{27}=$")
_TZ_SANS_DEUX_POINTS = re.compile(r"([+-]\d{2})(\d{2})$")


def lire_horodatage(ts: str) -> datetime:
    """Lit un horodatage Suricata (« 2026-11-30T14:00:02.987654+0100 ») ou ISO 8601
    du projet (« …+01:00 »). Lève ValueError si invalide ou sans fuseau."""
    norm = _TZ_SANS_DEUX_POINTS.sub(r"\1:\2", ts.strip())
    if norm.endswith("Z"):
        norm = norm[:-1] + "+00:00"
    d = datetime.fromisoformat(norm)
    if d.tzinfo is None:
        raise ValueError("horodatage sans fuseau horaire")
    return d


def obtenir(evt: dict, chemin: str):
    cur = evt
    for p in chemin.split("."):
        if not isinstance(cur, dict) or p not in cur:
            raise KeyError(chemin)
        cur = cur[p]
    return cur


def verifier_evenement(evt: dict) -> list[str]:
    """Retourne la liste des violations du contrat pour un événement (vide = conforme)."""
    err: list[str] = []
    if not isinstance(evt, dict):
        return ["l'événement n'est pas un objet JSON"]
    for c in CHAMPS_COMMUNS:
        if c not in evt:
            err.append(f"champ manquant : {c}")
    if err:
        return err
    try:
        lire_horodatage(evt["timestamp"])
    except (ValueError, TypeError) as e:
        err.append(f"timestamp invalide ({evt['timestamp']!r}) : {e}")
    et = evt["event_type"]
    if et not in TYPES_CONNUS:
        err.append(f"event_type inconnu : {et!r}")
    for c in CHAMPS_PAR_TYPE.get(et, []):
        try:
            obtenir(evt, c)
        except KeyError:
            err.append(f"{et}: champ manquant : {c}")
    if "proto" in evt and evt["proto"] in PROTOS_AVEC_PORTS and et in ("alert", "flow", "tls"):
        for c in ("src_port", "dest_port"):
            if not isinstance(evt.get(c), int):
                err.append(f"{et}: {c} manquant ou non entier")
    if "community_id" in evt and not COMMUNITY_ID_RE.match(str(evt["community_id"])):
        err.append(f"community_id mal formé : {evt['community_id']!r}")
    if et == "alert" and isinstance(evt.get("alert"), dict):
        a = evt["alert"]
        if a.get("severity") not in (1, 2, 3, 4):
            err.append(f"alert.severity hors 1..4 : {a.get('severity')!r}")
        if "action" in a and a["action"] not in ACTIONS_ALERTE:
            err.append(f"alert.action inattendue : {a['action']!r}")
        if "signature_id" in a and not isinstance(a["signature_id"], int):
            err.append("alert.signature_id non entier")
    if et == "flow" and isinstance(evt.get("flow"), dict):
        f = evt["flow"]
        try:
            if lire_horodatage(f["end"]) < lire_horodatage(f["start"]):
                err.append("flow.end antérieur à flow.start")
        except (KeyError, ValueError, TypeError):
            pass
    if et == "stats":
        try:
            if int(obtenir(evt, "stats.capture.kernel_drops")) < 0:
                err.append("stats.capture.kernel_drops négatif")
        except (KeyError, ValueError, TypeError):
            pass
    return err
