#!/usr/bin/env python3
"""Contrôle statique des règles locales Suricata du projet (P4).

Vérifie, sans Suricata installé :
  - syntaxe générale (en-tête à 7 champs, options entre parenthèses, « ; ») ;
  - msg, sid, rev, classtype présents ; classtype connu ; priority 1..4 ;
  - SID dans la plage locale 1000001–1000999 et uniques ;
  - action `drop` seulement sur les SID autorisés (décision P4/P5) ;
  - chaque $VARIABLE définie dans vars-etat-A.yaml ET vars-etat-B.yaml ;
  - expressions pcre compilables (approximation avec le module re).

Ce contrôle ne remplace pas `suricata -T` sur OPNsense, qui reste obligatoire.

Usage :
    python3 suricata/tools/lint_regles.py docs/04-ids-ips/regles-proposees.rules
    python3 suricata/tools/lint_regles.py --table regles.rules   # + tableau Markdown
Code de sortie : 0 si aucune erreur, 1 sinon.
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VARS_FILES = [ROOT / "suricata/config/vars-etat-A.yaml", ROOT / "suricata/config/vars-etat-B.yaml"]

ACTIONS = {"alert", "pass", "drop", "reject", "rejectsrc", "rejectdst", "rejectboth"}
PROTOS = {"ip", "tcp", "udp", "icmp", "icmpv4", "icmpv6", "http", "http1", "http2", "tls",
          "dns", "ssh", "smtp", "ftp", "smb", "dcerpc", "nfs", "ntp", "dhcp", "krb5", "snmp",
          "sip", "rdp", "mqtt", "pkthdr", "tcp-pkt", "tcp-stream", "quic"}
# classification.config livré avec Suricata (nom -> priorité par défaut)
CLASSTYPES = {
    "not-suspicious": 3, "unknown": 3, "bad-unknown": 2, "attempted-recon": 2,
    "successful-recon-limited": 2, "successful-recon-largescale": 2, "attempted-dos": 2,
    "successful-dos": 2, "attempted-user": 1, "unsuccessful-user": 1, "successful-user": 1,
    "attempted-admin": 1, "successful-admin": 1, "rpc-portmap-decode": 2,
    "shellcode-detect": 1, "string-detect": 3, "suspicious-filename-detect": 2,
    "suspicious-login": 2, "system-call-detect": 2, "tcp-connection": 4,
    "trojan-activity": 1, "unusual-client-port-connection": 2, "network-scan": 3,
    "denial-of-service": 2, "non-standard-protocol": 2, "protocol-command-decode": 3,
    "web-application-activity": 2, "web-application-attack": 1, "misc-activity": 3,
    "misc-attack": 2, "icmp-event": 3, "inappropriate-content": 1,
    "policy-violation": 1, "default-login-attempt": 2, "targeted-activity": 1,
    "exploit-kit": 1, "external-ip-check": 2, "domain-c2": 1, "pup-activity": 2,
    "credential-theft": 1, "social-engineering": 2, "coin-mining": 2, "command-and-control": 1,
}
DROP_AUTORISES_DEFAUT = {1000001, 1000004, 1000005, 1000008, 1000009}
RULE_RE = re.compile(r"^(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(->|<>)\s+(\S+)\s+(\S+)\s+\((.*)\)\s*$")
VAR_RE = re.compile(r"\$([A-Z][A-Z0-9_]*)")
YAML_VAR_RE = re.compile(r"^\s+([A-Z][A-Z0-9_]*):\s*\"?([^\"#]*)\"?")


@dataclass
class Regle:
    ligne: int
    action: str
    proto: str
    src: str
    sport: str
    dst: str
    dport: str
    options: list[tuple[str, str | None]] = field(default_factory=list)

    def opt(self, nom: str) -> str | None:
        for k, v in self.options:
            if k == nom:
                return v
        return None


def charger_variables(chemin: Path) -> set[str]:
    noms = set()
    for l in chemin.read_text(encoding="utf-8").splitlines():
        m = YAML_VAR_RE.match(l)
        if m:
            noms.add(m.group(1))
    return noms


def decouper_options(texte: str) -> list[tuple[str, str | None]]:
    """Découpe `k:v; k2; k3:"a\\;b";` en respectant guillemets et échappements."""
    opts, cur, in_q, esc = [], [], False, False
    for ch in texte:
        if esc:
            cur.append(ch)
            esc = False
        elif ch == "\\":
            cur.append(ch)
            esc = True
        elif ch == '"':
            cur.append(ch)
            in_q = not in_q
        elif ch == ";" and not in_q:
            opts.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    if "".join(cur).strip():
        raise ValueError(f"option non terminée par ';' : {''.join(cur).strip()!r}")
    if in_q:
        raise ValueError("guillemet non fermé")
    res = []
    for o in opts:
        if not o:
            continue
        k, sep, v = o.partition(":")
        res.append((k.strip(), v.strip() if sep else None))
    return res


def compiler_pcre(valeur: str) -> str | None:
    """Retourne un message d'erreur si la pcre ne compile pas (approximation re)."""
    v = valeur.strip()
    if v.startswith("!"):
        v = v[1:]
    if not (v.startswith('"/') and v.endswith('"')):
        return "format pcre attendu : \"/expr/drapeaux\""
    corps = v[1:-1]
    fin = corps.rfind("/")
    expr, drapeaux = corps[1:fin], corps[fin + 1:]
    flags = 0
    for d in drapeaux:
        flags |= {"i": re.I, "s": re.S, "m": re.M, "x": re.X}.get(d, 0)
    try:
        re.compile(expr, flags)
    except re.error as e:
        return f"pcre invalide : {e}"
    return None


def analyser(chemin: Path, drop_autorises: set[int]) -> tuple[list[Regle], list[str], list[str]]:
    variables = {f.name: charger_variables(f) for f in VARS_FILES}
    regles, erreurs, avert = [], [], []
    sids: dict[int, int] = {}
    for n, brut in enumerate(chemin.read_text(encoding="utf-8").splitlines(), 1):
        l = brut.strip()
        if not l or l.startswith("#"):
            continue
        m = RULE_RE.match(l)
        if not m:
            erreurs.append(f"l.{n}: en-tête de règle illisible")
            continue
        action, proto, src, sport, _, dst, dport, corps = m.groups()
        r = Regle(n, action, proto, src, sport, dst, dport)
        try:
            r.options = decouper_options(corps)
        except ValueError as e:
            erreurs.append(f"l.{n}: {e}")
            continue
        regles.append(r)
        if action not in ACTIONS:
            erreurs.append(f"l.{n}: action inconnue {action!r}")
        if proto not in PROTOS:
            erreurs.append(f"l.{n}: protocole inconnu {proto!r}")
        for o in ("msg", "sid", "rev", "classtype"):
            if r.opt(o) is None:
                erreurs.append(f"l.{n}: option obligatoire manquante : {o}")
        sid_txt = r.opt("sid") or ""
        if sid_txt.isdigit():
            sid = int(sid_txt)
            if not 1000001 <= sid <= 1000999:
                erreurs.append(f"l.{n}: SID {sid} hors plage locale 1000001–1000999")
            if sid in sids:
                erreurs.append(f"l.{n}: SID {sid} déjà utilisé l.{sids[sid]}")
            sids[sid] = n
            if action == "drop" and sid not in drop_autorises:
                erreurs.append(f"l.{n}: drop non autorisé pour le SID {sid} "
                               f"(autorisés : {sorted(drop_autorises)})")
            if action != "drop" and sid in drop_autorises:
                avert.append(f"l.{n}: SID {sid} prévu en drop mais action = {action}")
        elif sid_txt:
            erreurs.append(f"l.{n}: sid non numérique {sid_txt!r}")
        ct = r.opt("classtype")
        if ct and ct not in CLASSTYPES:
            erreurs.append(f"l.{n}: classtype inconnu {ct!r}")
        prio = r.opt("priority")
        if prio is not None and (not prio.isdigit() or not 1 <= int(prio) <= 4):
            erreurs.append(f"l.{n}: priority doit valoir 1..4")
        for k, v in r.options:
            if k == "pcre" and v:
                err = compiler_pcre(v)
                if err:
                    erreurs.append(f"l.{n}: {err}")
        for var in sorted(set(VAR_RE.findall(l))):
            for fichier, noms in variables.items():
                if var not in noms:
                    erreurs.append(f"l.{n}: ${var} non défini dans {fichier}")
        if "flags:" in corps and proto not in {"tcp", "ip", "tcp-pkt"}:
            avert.append(f"l.{n}: flags: sur un protocole non TCP")
    if not regles:
        erreurs.append("aucune règle trouvée")
    return regles, erreurs, avert


def severite(r: Regle) -> int:
    p = r.opt("priority")
    return int(p) if p and p.isdigit() else CLASSTYPES.get(r.opt("classtype") or "", 3)


def tableau(regles: list[Regle]) -> str:
    lignes = ["| SID | Action | Proto | Sévérité | Quarantaine | Message |", "|---|---|---|---|---|---|"]
    for r in sorted(regles, key=lambda x: int(x.opt("sid") or 0)):
        s = severite(r)
        lignes.append(f"| {r.opt('sid')} | {r.action} | {r.proto} | {s} | "
                      f"{'oui' if s == 1 else 'non'} | {(r.opt('msg') or '').strip(chr(34))} |")
    return "\n".join(lignes)


def main() -> int:
    ap = argparse.ArgumentParser(description="Contrôle statique des règles locales (P4)")
    ap.add_argument("fichiers", nargs="+", type=Path)
    ap.add_argument("--drop-autorises", default=",".join(map(str, sorted(DROP_AUTORISES_DEFAUT))),
                    help="SID autorisés en drop, séparés par des virgules")
    ap.add_argument("--table", action="store_true", help="affiche le tableau Markdown des règles")
    a = ap.parse_args()
    drop_ok = {int(x) for x in a.drop_autorises.split(",") if x.strip()}
    total_err = 0
    for f in a.fichiers:
        regles, err, avert = analyser(f, drop_ok)
        print(f"{f}: {len(regles)} règle(s), {len(err)} erreur(s), {len(avert)} avertissement(s)")
        for e in err:
            print(f"  ERREUR  {e}")
        for w in avert:
            print(f"  AVERT.  {w}")
        if a.table:
            print(tableau(regles))
        total_err += len(err)
    return 1 if total_err else 0


if __name__ == "__main__":
    sys.exit(main())
