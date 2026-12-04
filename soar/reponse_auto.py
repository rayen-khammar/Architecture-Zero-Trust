#!/usr/local/bin/python3
"""Reponse automatique - Projet 6 Zero Trust.

Tourne sur le pare-feu OPNsense. Lit eve.json de Suricata en direct et, sur une
alerte grave, met la source en quarantaine via l'API OPNsense :
  1. ajout de l'IP dans l'alias externe QUARANTAINE (table pf, sans rechargement) ;
  2. suppression des etats deja ouverts par cette IP (sinon la table d'etats les laisse passer) :
     query_states puis del_state, correspondance exacte de l'adresse.
Chaque decision est journalisee en JSON, une ligne par evenement, pour la mesure du MTTR et l analyse forensique.

Bibliotheque standard uniquement (pas de pip sur OPNsense).
"""
import base64
import ipaddress
import json
import os
import ssl
import syslog
import time
import urllib.request
from datetime import datetime, timezone

# ------------------------------------------------------------------ configuration
EVE = "/var/log/suricata/eve.json"
JOURNAL = "/var/log/reponse_auto/reponse.json"
ETAT = "/var/db/reponse_auto/quarantaines.json"
LIBERER = "/var/db/reponse_auto/a_liberer.txt"          # demandes de levee manuelle (machines internes)
API = "https://127.0.0.1/api"
CLE_API = "/usr/local/etc/reponse_auto/api.key"        # ligne 1 : key, ligne 2 : secret (root, 600)
CA = "/usr/local/etc/reponse_auto/opnsense-ca.pem"      # autorite qui a signe le certificat web d'OPNsense
ALIAS = "QUARANTAINE"

SID_QUARANTAINE = {1000001, 1000003, 1000004, 1000005, 1000006,
                   1000007, 1000008, 1000009, 1000010, 1000011}
SID_NOTIFICATION = {1000002, 1000012, 1000013, 1000014, 1000015, 1000016, 1000017, 1000018}

# Jamais de quarantaine : pare-feu, serveurs, admin, tunnel, client externe (porte l'admin distant).
LISTE_BLANCHE = {ipaddress.ip_address(a) for a in (
    "192.168.100.1", "10.0.10.1", "10.0.20.1", "10.0.21.1", "10.0.22.1", "10.0.23.1", "10.0.30.1",
    "10.0.10.10", "10.0.22.50", "10.0.20.50", "10.0.23.100", "10.0.20.100",
    "10.0.30.2", "192.168.100.20",
)}
RESEAUX_INTERNES = [ipaddress.ip_network(n) for n in (
    "10.0.10.0/24", "10.0.20.0/24", "10.0.21.0/24", "10.0.22.0/24", "10.0.23.0/24", "10.0.30.0/24")]

TTL_WAN = 30 * 60            # levee automatique pour une source du WAN ; jamais pour une machine interne
MAX_PAR_MINUTE = 5           # disjoncteur : au-dela, on notifie sans bloquer
ESSAIS_API = 3
PAUSES_API = (0.5, 1.0, 2.0)
SILENCE_JOURNAL = 60         # une seule ligne par (evenement, ip, sid) et par minute
PERIODE_MAINTENANCE = 30     # levees expirees + battement de coeur

CONFIG = "/usr/local/etc/reponse_auto/config.json"     # facultatif : remplace les valeurs ci-dessus


def charger_config(chemin=CONFIG):
    """Applique config.json (voir soar/config.example.json). Fichier absent : valeurs par defaut."""
    global API, ALIAS, SID_QUARANTAINE, SID_NOTIFICATION, LISTE_BLANCHE, RESEAUX_INTERNES
    global TTL_WAN, MAX_PAR_MINUTE
    try:
        with open(chemin, encoding="utf-8") as f:
            c = json.load(f)
    except FileNotFoundError:
        return False
    API = c.get("api", API)
    ALIAS = c.get("alias", ALIAS)
    TTL_WAN = int(c.get("ttl_wan_s", TTL_WAN))
    MAX_PAR_MINUTE = int(c.get("max_quarantaines_par_minute", MAX_PAR_MINUTE))
    if "sid_quarantaine" in c:
        SID_QUARANTAINE = {int(x) for x in c["sid_quarantaine"]}
    if "sid_notification" in c:
        SID_NOTIFICATION = {int(x) for x in c["sid_notification"]}
    if "liste_blanche" in c:
        LISTE_BLANCHE = {ipaddress.ip_address(a) for a in c["liste_blanche"]}
    if "reseaux_internes" in c:
        RESEAUX_INTERNES = [ipaddress.ip_network(n) for n in c["reseaux_internes"]]
    return True


# ------------------------------------------------------------------ outils
def maintenant():
    return datetime.now(timezone.utc).astimezone()


def iso(t):
    return t.isoformat(timespec="microseconds")


def lire_ts_suricata(ts):
    # format eve.json : 2026-11-16T14:00:02.123456+0100
    return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S.%f%z")


_derniers = {}


def journaliser(evenement, silence=None, **champs):
    if silence is not None:
        cle = (evenement,) + silence
        t = time.monotonic()
        if t - _derniers.get(cle, -1e9) < SILENCE_JOURNAL:
            return
        _derniers[cle] = t
    ligne = json.dumps({"timestamp": iso(maintenant()), "source": "reponse_auto",
                        "evenement": evenement, **champs}, ensure_ascii=False)
    with open(JOURNAL, "a", encoding="utf-8") as f:
        f.write(ligne + "\n")
    syslog.syslog(syslog.LOG_WARNING if evenement != "battement" else syslog.LOG_INFO, ligne)


def contexte_tls():
    ctx = ssl.create_default_context(cafile=CA)
    ctx.check_hostname = False   # appel sur 127.0.0.1 : on verifie l'autorite, pas le nom
    return ctx


AUTH = TLS = None   # charges au premier appel d'API (--liberer et les tests n'en ont pas besoin)


def initialiser_api():
    global AUTH, TLS
    with open(CLE_API, encoding="utf-8") as f:
        cle, secret = (f.readline().strip(), f.readline().strip())
    AUTH = "Basic " + base64.b64encode(f"{cle}:{secret}".encode()).decode()
    TLS = contexte_tls()


def api(chemin, donnees):
    if AUTH is None:
        initialiser_api()
    req = urllib.request.Request(API + chemin, data=json.dumps(donnees).encode(), method="POST",
                                 headers={"Authorization": AUTH, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, context=TLS, timeout=3) as r:
        return json.loads(r.read() or b"{}")


def api_avec_essais(chemin, donnees):
    derniere = None
    for i in range(ESSAIS_API):
        try:
            return api(chemin, donnees)
        except Exception as exc:  # reseau, TLS, HTTP 5xx...
            derniere = exc
            time.sleep(PAUSES_API[i])
    raise derniere


def couper_etats(ip):
    """Supprime les etats pf deja ouverts par/vers ip (sinon ils continuent de passer malgre l'alias).

    Verifie sur OPNsense 26.7 : kill_states ne convient pas, son filtre est nettoye par l'API
    ('/' et ':' retires) et devient une recherche de texte (192.168.100.10 couperait aussi .100 a .109).
    On liste donc les etats, on garde les correspondances EXACTES, puis on les supprime un par un."""
    r = api_avec_essais("/diagnostics/firewall/query_states", {"searchPhrase": ip, "rowCount": 1000})
    n = 0
    for e in r.get("rows", []):
        if ip in (e.get("src_addr"), e.get("dst_addr"), e.get("nat_addr")) and "/" in str(e.get("id", "")):
            etat_id, createur = e["id"].split("/", 1)
            api_avec_essais(f"/diagnostics/firewall/del_state/{etat_id}/{createur}", {})
            n += 1
    return n


def isoler(ip):
    r = api_avec_essais(f"/firewall/alias_util/add/{ALIAS}", {"address": ip})
    if r.get("status") != "done":
        raise RuntimeError(f"alias_util/add : {r}")
    return couper_etats(ip)


def liberer(ip):
    api_avec_essais(f"/firewall/alias_util/delete/{ALIAS}", {"address": ip})


def est_interne(ip):
    return any(ip in n for n in RESEAUX_INTERNES)


# ------------------------------------------------------------------ etat persistant
def charger_etat():
    try:
        with open(ETAT, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def sauver_etat(etat):
    tmp = ETAT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(etat, f, indent=1)
    os.replace(tmp, ETAT)


# ------------------------------------------------------------------ lecture de eve.json
def suivre(chemin):
    """Generateur : renvoie chaque ligne complete, ou None quand il n'y a rien de neuf.
    Suit la rotation du fichier (nouvel inode ou fichier tronque)."""
    f, inode, tampon, premier = None, None, "", True
    try:
        while True:
            if f is None:
                try:
                    f = open(chemin, "r", encoding="utf-8", errors="replace")
                    inode = os.fstat(f.fileno()).st_ino
                    if premier:
                        f.seek(0, os.SEEK_END)   # ne pas rejouer les anciennes alertes
                    premier, tampon = False, ""
                except FileNotFoundError:
                    yield None
                    time.sleep(1)
                    continue
            morceau = f.readline()
            if morceau:
                tampon += morceau
                if tampon.endswith("\n"):
                    ligne, tampon = tampon, ""
                    yield ligne
                continue
            try:
                st = os.stat(chemin)
                if st.st_ino != inode or st.st_size < f.tell():
                    f.close()
                    f = None
                    continue
            except FileNotFoundError:
                pass
            yield None
            time.sleep(0.05)
    finally:
        if f is not None:
            f.close()


# ------------------------------------------------------------------ decision
def traiter(e, etat, recents):
    if e.get("event_type") != "alert":
        return
    a = e.get("alert", {})
    sid, src = a.get("signature_id"), e.get("src_ip")
    if sid not in SID_QUARANTAINE and sid not in SID_NOTIFICATION:
        return
    t_lue = maintenant()
    base = {"ip": src, "sid": sid, "signature": a.get("signature"), "severite": a.get("severity"),
            "action_suricata": a.get("action"), "community_id": e.get("community_id"),
            "flow_id": e.get("flow_id"), "t_alerte": e.get("timestamp"), "t_lue": iso(t_lue)}

    if sid in SID_NOTIFICATION or a.get("severity") != 1:
        journaliser("notification", silence=(src, sid), **base)
        return

    ip = ipaddress.ip_address(src)
    if ip in LISTE_BLANCHE:
        journaliser("ignore_liste_blanche", silence=(src, sid), **base)
        return

    if src in etat:                                   # idempotence
        if etat[src]["expire"] is not None:
            etat[src]["expire"] = time.time() + TTL_WAN
        return

    t = time.time()
    recents[:] = [x for x in recents if t - x < 60]
    if len(recents) >= MAX_PAR_MINUTE:
        journaliser("disjoncteur", silence=(src, sid), **base)
        return

    try:
        etats_supprimes = isoler(src)
    except Exception as exc:
        journaliser("echec_api", erreur=str(exc), **base)
        return
    t_blocage = maintenant()
    recents.append(t)
    interne = est_interne(ip)
    etat[src] = {"sid": sid, "depuis": iso(t_blocage), "expire": None if interne else t + TTL_WAN}
    sauver_etat(etat)
    mttr = (t_blocage - lire_ts_suricata(e["timestamp"])).total_seconds() * 1000
    journaliser("quarantaine", t_blocage=iso(t_blocage), mttr_ms=round(mttr, 1),
                etats_supprimes=etats_supprimes, levee_auto=not interne,
                ttl_s=None if interne else TTL_WAN, **base)


def demandes_manuelles():
    """IP a liberer deposees par l'admin : reponse_auto.py --liberer <ip>"""
    try:
        with open(LIBERER, encoding="utf-8") as f:
            ips = {l.strip() for l in f if l.strip()}
        os.remove(LIBERER)
        return ips
    except FileNotFoundError:
        return set()


def maintenance(etat):
    t = time.time()
    a_lever = [(i, "ttl") for i, q in etat.items() if q["expire"] is not None and q["expire"] <= t]
    a_lever += [(i, "manuelle") for i in demandes_manuelles()]
    for ip, raison in a_lever:
        try:
            liberer(ip)
            etat.pop(ip, None)
            journaliser("levee", ip=ip, raison=raison)
        except Exception as exc:
            journaliser("echec_api", ip=ip, operation="levee", erreur=str(exc))
    sauver_etat(etat)
    journaliser("battement", quarantaines_actives=len(etat))


def main():
    os.makedirs(os.path.dirname(JOURNAL), exist_ok=True)
    os.makedirs(os.path.dirname(ETAT), exist_ok=True)
    syslog.openlog("reponse_auto", 0, syslog.LOG_LOCAL5)
    charger_config()
    initialiser_api()                     # cle ou CA absente : arret immediat, visible par daemon
    etat, recents = charger_etat(), []
    for ip in etat:                       # la table pf est videe au redemarrage : on reapplique
        try:
            isoler(ip)
        except Exception as exc:
            journaliser("echec_api", ip=ip, operation="reapplication", erreur=str(exc))
    journaliser("demarrage", quarantaines_actives=len(etat))
    prochaine = time.monotonic() + PERIODE_MAINTENANCE
    for ligne in suivre(EVE):
        if ligne:
            try:
                traiter(json.loads(ligne), etat, recents)
            except (json.JSONDecodeError, KeyError, ValueError):
                pass
        if time.monotonic() >= prochaine:
            maintenance(etat)
            prochaine = time.monotonic() + PERIODE_MAINTENANCE


if __name__ == "__main__":
    import sys
    if len(sys.argv) == 3 and sys.argv[1] == "--liberer":
        ipaddress.ip_address(sys.argv[2])            # refuse une saisie invalide
        with open(LIBERER, "a", encoding="utf-8") as f:
            f.write(sys.argv[2] + "\n")
        print(f"{sys.argv[2]} sera liberee au prochain cycle (30 s au plus).")
    else:
        main()
