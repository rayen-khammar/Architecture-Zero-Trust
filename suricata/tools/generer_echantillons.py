#!/usr/bin/env python3
"""Génère les échantillons eve.json SYNTHÉTIQUES de suricata/samples/.

Format : celui de Suricata 7 (eve-log, community-id activé). Adresses, SID et
scénarios : ceux du projet. Les community_id sont calculés réellement, donc
utilisables par P8 pour tester la jointure avec Zeek.

Ces fichiers servent de contrat exécutable pour P5/P7/P8 en attendant les
extraits réels du labo. Ils doivent être REMPLACÉS par des extraits réels
anonymisés après la campagne (voir suricata/samples/README.md).

Usage : python3 suricata/tools/generer_echantillons.py [--sortie suricata/samples]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from community_id import community_id  # noqa: E402

TZ = timezone(timedelta(hours=1))
T0 = datetime(2026, 11, 30, 14, 0, 0, tzinfo=TZ)
# Interfaces OPNsense (état B) – noms indicatifs, à aligner sur lab/inventaire.md
IFACE = {"WAN": "vtnet0", "DMZ": "vtnet1", "EMP": "vtnet2", "SRV": "vtnet3", "ADM": "vtnet4", "WG": "wg0"}
CATEGORIES = {
    "attempted-recon": "Attempted Information Leak",
    "attempted-dos": "Attempted Denial of Service",
    "policy-violation": "Potential Corporate Privacy Violation",
    "attempted-admin": "Attempted Administrator Privilege Gain",
    "web-application-attack": "Web Application Attack",
}
rng = random.Random(20261130)


def ts(d: datetime) -> str:
    """Horodatage au format Suricata : microsecondes, fuseau +HHMM."""
    return d.strftime("%Y-%m-%dT%H:%M:%S.%f%z")


def flow_id() -> int:
    return rng.randrange(10**15, 2**51)


def base(t, fid, iface, proto, src, sport, dst, dport, et):
    evt = {"timestamp": ts(t), "flow_id": fid, "in_iface": iface, "event_type": et,
           "src_ip": src, "src_port": sport, "dest_ip": dst, "dest_port": dport, "proto": proto.upper()}
    if proto.lower() == "icmp":
        evt.pop("src_port"), evt.pop("dest_port")
        evt["icmp_type"], evt["icmp_code"] = sport, dport
    evt["community_id"] = community_id(proto, src, sport, dst, dport)
    return evt


def alerte(t, iface, proto, src, sport, dst, dport, sid, rev, msg, classtype, sev, action,
           app_proto=None, extra=None):
    fid = flow_id()
    e = base(t, fid, iface, proto, src, sport, dst, dport, "alert")
    e["pkt_src"] = "wire/pcap"
    e["alert"] = {"action": action, "gid": 1, "signature_id": sid, "rev": rev, "signature": msg,
                  "category": CATEGORIES[classtype], "severity": sev}
    if app_proto:
        e["app_proto"] = app_proto
    e["direction"] = "to_server"
    e["flow"] = {"pkts_toserver": 1, "pkts_toclient": 0, "bytes_toserver": 74, "bytes_toclient": 0,
                 "start": ts(t - timedelta(milliseconds=1)),
                 "src_ip": src, "dest_ip": dst, "src_port": sport, "dest_port": dport}
    if proto.lower() == "icmp":
        for k in ("src_port", "dest_port"):
            e["flow"].pop(k)
    if extra:
        e.update(extra)
    return e, fid


def flux(t_debut, duree_s, iface, proto, src, sport, dst, dport, app_proto, pts, ptc, bts, btc,
         alerted=False, fid=None, etat="closed", raison="timeout", flags="1b"):
    fid = fid or flow_id()
    t_fin = t_debut + timedelta(seconds=duree_s)
    e = base(t_fin + timedelta(seconds=30), fid, iface, proto, src, sport, dst, dport, "flow")
    if app_proto:
        e["app_proto"] = app_proto
    e["flow"] = {"pkts_toserver": pts, "pkts_toclient": ptc, "bytes_toserver": bts, "bytes_toclient": btc,
                 "start": ts(t_debut), "end": ts(t_fin), "age": int(duree_s), "state": etat,
                 "reason": raison, "alerted": alerted}
    if proto.lower() == "tcp":
        e["tcp"] = {"tcp_flags": flags, "tcp_flags_ts": flags, "tcp_flags_tc": flags if ptc else "00",
                    "syn": True, "fin": flags == "1b", "psh": flags == "1b", "ack": flags != "02",
                    "state": "closed" if etat == "closed" else "syn_sent"}
    return e


def tls_evt(t, src, sport, dst, dport):
    ja3_str = "771,4865-4866-4867-49195-49199-49196-49200-52393-52392,0-23-65281-10-11-35-16-5-13-18-51-45-43,29-23-24,0"
    ja3s_str = "771,4865,51-43"
    e = base(t, flow_id(), IFACE["WAN"], "tcp", src, sport, dst, dport, "tls")
    e["tls"] = {"version": "TLS 1.3",
                "ja3": {"hash": hashlib.md5(ja3_str.encode()).hexdigest(), "string": ja3_str},
                "ja3s": {"hash": hashlib.md5(ja3s_str.encode()).hexdigest(), "string": ja3s_str}}
    return e


def stats(t, uptime, pkts, drops, alertes):
    return {"timestamp": ts(t), "event_type": "stats",
            "stats": {"uptime": uptime,
                      "capture": {"kernel_packets": pkts, "kernel_drops": drops},
                      "decoder": {"pkts": pkts, "bytes": pkts * 412, "ipv4": pkts, "tcp": int(pkts * .86),
                                  "udp": int(pkts * .12), "icmpv4": int(pkts * .02)},
                      "flow": {"tcp": int(pkts / 9), "udp": int(pkts / 40), "icmpv4": 3, "memuse": 7_340_032},
                      "detect": {"alert": alertes}}}


def campagne_etat_b() -> list[dict]:
    W, S = "192.168.100.10", "10.0.10.10"
    ev: list[dict] = []
    t = T0
    # N1 – client externe -> site (HTTPS) : flux + tls, aucune alerte
    ev.append(tls_evt(t + timedelta(seconds=1.2), "192.168.100.20", 51514, S, 443))
    ev.append(flux(t + timedelta(seconds=1.1), 2.4, IFACE["WAN"], "tcp", "192.168.100.20", 51514, S, 443,
                   "tls", 14, 12, 1830, 9420))
    # A1 – scan SYN (drop après 20 SYN en 5 s) puis sonde NULL (drop au 1er paquet)
    a, fid = alerte(t + timedelta(seconds=10.512), IFACE["WAN"], "tcp", W, 41234, S, 22, 1000001, 2,
                    "P4 A1 scan SYN depuis le WAN", "attempted-recon", 1, "blocked")
    ev.append(a)
    ev.append(flux(t + timedelta(seconds=10.511), 0.0, IFACE["WAN"], "tcp", W, 41234, S, 22, None,
                   1, 0, 74, 0, alerted=True, fid=fid, etat="new", raison="timeout", flags="02"))
    a, _ = alerte(t + timedelta(seconds=14.020), IFACE["WAN"], "tcp", W, 41235, S, 22, 1000004, 1,
                  "P4 A1 scan NULL", "attempted-recon", 1, "blocked")
    ev.append(a)
    # A2 – inondation SYN, source usurpée = client légitime -> alerte, PAS de quarantaine
    a, _ = alerte(t + timedelta(seconds=20.004), IFACE["WAN"], "tcp", "192.168.100.20", 1024, S, 80,
                  1000002, 1, "P4 A2 inondation SYN vers le serveur web", "attempted-dos", 2, "allowed")
    ev.append(a)
    # A3 – tunnel DNS depuis PC employé 2 vers le résolveur OPNsense
    a, _ = alerte(t + timedelta(seconds=30.118), IFACE["EMP"], "udp", "10.0.21.11", 53122, "10.0.21.1", 53,
                  1000018, 1, "P4 A3 requetes DNS a etiquette longue (tunnel DNS ?)", "policy-violation", 2,
                  "allowed", app_proto="dns",
                  extra={"dns": {"query": [{"type": "query", "id": 4711,
                                            "rrname": "mzxw6ytboi2dqnrrgq3tmnzzgeztkobqhe3dg.exfil.test",
                                            "rrtype": "TXT", "tx_id": 0, "opcode": 0}]}})
    ev.append(a)
    # A4 – mouvement latéral PC employé 2 -> BD (1er SYN suffit)
    a, fid = alerte(t + timedelta(seconds=40.250), IFACE["EMP"], "tcp", "10.0.21.11", 49822, "10.0.22.50",
                    3306, 1000003, 1, "P4 A4 violation matrice P3 regle 10 Employes vers Serveurs",
                    "policy-violation", 1, "allowed")
    ev.append(a)
    ev.append(flux(t + timedelta(seconds=40.249), 3.0, IFACE["EMP"], "tcp", "10.0.21.11", 49822,
                   "10.0.22.50", 3306, None, 3, 0, 222, 0, alerted=True, fid=fid, etat="new", flags="02"))
    # A5 – force brute SSH depuis le WAN vers l'adresse WAN du pare-feu
    a, _ = alerte(t + timedelta(seconds=50.731), IFACE["WAN"], "tcp", W, 50122, "192.168.100.1", 22,
                  1000006, 1, "P4 A5 force brute SSH depuis le WAN", "attempted-admin", 1, "allowed")
    ev.append(a)
    # A6 – injection SQL (drop en ligne)
    a, _ = alerte(t + timedelta(seconds=60.044), IFACE["WAN"], "tcp", W, 50210, S, 80, 1000008, 1,
                  "P4 A6 injection SQL dans l URI", "web-application-attack", 1, "blocked", app_proto="http",
                  extra={"http": {"hostname": S, "url": "/produits.php?id=1%20UNION%20SELECT%20user,password%20FROM%20users",
                                  "http_method": "GET", "protocol": "HTTP/1.1", "http_user_agent": "sqlmap/1.8"}})
    ev.append(a)
    # N6 – la BD tente d'initier une connexion sortante (notification seulement)
    a, _ = alerte(t + timedelta(seconds=70.900), IFACE["SRV"], "tcp", "10.0.22.50", 40112, W, 4444, 1000015, 1,
                  "P4 N6 la base de donnees initie une connexion TCP (regle 13 de P3)", "policy-violation", 2,
                  "allowed")
    ev.append(a)
    # stats toutes les 8 s
    for i in range(11):
        ev.append(stats(t + timedelta(seconds=8 * i + 0.5), 3600 + 8 * i, 120_000 + 2_900 * i, 0,
                        min(i, 8)))
    ev.sort(key=lambda e: e["timestamp"])
    return ev


def panne_f1() -> list[dict]:
    """F1 : Suricata arrêté à 14:10:20 pendant un scan, relancé à 14:11:20."""
    t = T0 + timedelta(minutes=10)
    ev = [stats(t + timedelta(seconds=8 * i), 4200 + 8 * i, 300_000 + 3_000 * i, 0, 0) for i in range(3)]
    # alerte juste avant l'arrêt
    a, _ = alerte(t + timedelta(seconds=19.300), IFACE["WAN"], "tcp", "192.168.100.10", 43001, "10.0.10.10", 21,
                  1000001, 2, "P4 A1 scan SYN depuis le WAN", "attempted-recon", 1, "blocked")
    ev.append(a)
    # redémarrage : uptime repart de 0, compteurs remis à zéro
    for i in range(1, 4):
        ev.append(stats(t + timedelta(seconds=80 + 8 * i), 8 * i, 2_500 * i, 0, 0))
    ev.sort(key=lambda e: e["timestamp"])
    return ev


def ecrire(chemin: Path, evts: list[dict]) -> None:
    with chemin.open("w", encoding="utf-8", newline="\n") as fh:
        for e in evts:
            fh.write(json.dumps(e, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"{chemin} : {len(evts)} événements")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sortie", type=Path, default=Path(__file__).resolve().parents[1] / "samples")
    a = ap.parse_args()
    a.sortie.mkdir(parents=True, exist_ok=True)
    ecrire(a.sortie / "eve-etat-B-campagne.sample.json", campagne_etat_b())
    ecrire(a.sortie / "eve-F1-panne-suricata.sample.json", panne_f1())


if __name__ == "__main__":
    main()
