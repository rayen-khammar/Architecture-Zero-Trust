#!/usr/bin/env python3
"""Community ID v1 (https://github.com/corelight/community-id-spec).

Même empreinte de flux que Suricata (`community-id: true`) et Zeek
(`policy/protocols/conn/community-id-logging`) avec la graine 0 : c'est la clé
de jointure eve.json <-> conn.log utilisée par P8.

Usage :
    python3 community_id.py tcp 192.168.100.10 54321 10.0.10.10 80
    python3 community_id.py icmp 10.0.21.11 8 10.0.22.50 0      # type/code ICMP

Bibliothèque standard uniquement (exécutable sur OPNsense).
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import ipaddress
import struct

PROTOS = {"icmp": 1, "tcp": 6, "udp": 17, "icmp6": 58, "sctp": 132}

# ICMP : correspondance type -> type « réponse » pour orienter le flux (spec §ICMP)
_ICMP4_PAIRS = {8: 0, 0: 8, 13: 14, 14: 13, 15: 16, 16: 15, 10: 9, 9: 10, 17: 18, 18: 17}
_ICMP6_PAIRS = {128: 129, 129: 128, 133: 134, 134: 133, 135: 136, 136: 135, 130: 131, 131: 130}


def _icmp_ports(proto: int, itype: int, icode: int) -> tuple[int, int, bool]:
    """Renvoie (port_src, port_dst, unidirectionnel) pour ICMP selon la spec."""
    pairs = _ICMP4_PAIRS if proto == 1 else _ICMP6_PAIRS
    if itype in pairs:
        return itype, pairs[itype], False
    return itype, icode, True


def community_id(proto: str | int, saddr: str, sport: int, daddr: str, dport: int,
                 seed: int = 0) -> str:
    """Calcule le Community ID v1 (« 1:<base64(sha1)> »).

    Pour ICMP/ICMPv6, `sport` = type et `dport` = code.
    """
    p = PROTOS[proto.lower()] if isinstance(proto, str) else int(proto)
    src = ipaddress.ip_address(saddr)
    dst = ipaddress.ip_address(daddr)
    one_way = False
    if p in (1, 58):
        sport, dport, one_way = _icmp_ports(p, sport, dport)

    sb, db = src.packed, dst.packed
    # Ordonnancement canonique : la plus petite extrémité (adresse, port) d'abord.
    if not one_way and (sb > db or (sb == db and sport > dport)):
        sb, db, sport, dport = db, sb, dport, sport

    data = struct.pack("!H", seed) + sb + db + struct.pack("!BB", p, 0)
    if p in (1, 6, 17, 58, 132):
        data += struct.pack("!HH", sport, dport)
    return "1:" + base64.b64encode(hashlib.sha1(data).digest()).decode("ascii")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("proto", help="tcp, udp, icmp, icmp6, sctp ou numéro")
    ap.add_argument("saddr")
    ap.add_argument("sport", type=int)
    ap.add_argument("daddr")
    ap.add_argument("dport", type=int)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    proto = int(a.proto) if a.proto.isdigit() else a.proto
    print(community_id(proto, a.saddr, a.sport, a.daddr, a.dport, a.seed))


if __name__ == "__main__":
    main()
