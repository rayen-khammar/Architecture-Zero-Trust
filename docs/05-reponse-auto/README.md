# 05 – Réponse automatique et quarantaine (P5)

P5 transforme une alerte Suricata en action : **une source jugée hostile est isolée par le pare-feu en moins d'une seconde, sans intervention humaine, et chaque décision est journalisée avec son MTTR.**

| Livrable | Emplacement |
|---|---|
| Règles Suricata locales (18 SID) | [`suricata/rules/p5-local.rules`](../../suricata/rules/p5-local.rules) |
| Script de réponse (mini-SOAR) | [`soar/reponse_auto.py`](../../soar/reponse_auto.py) |
| Service (rc.d, `daemon -r`) | [`soar/rc.d/reponse_auto`](../../soar/rc.d/reponse_auto) |
| Configuration d'exemple | [`soar/config.example.json`](../../soar/config.example.json) |
| Installation OPNsense sans GUI | [`soar/opnsense/`](../../soar/opnsense/) (`installer_p5.sh`, `configurer_p5.php`) |
| Tests hors labo (29) | [`soar/tests/`](../../soar/tests/) |
| Résultats du labo | [`resultats/etat-B/P5/`](../../resultats/etat-B/P5/) |
| Section du rapport | [`rapport/sections/4.5-quarantaine-reponse-auto.md`](../../rapport/sections/4.5-quarantaine-reponse-auto.md) |

## 1. Attaque → règle → action → réponse

`drop` = bloqué en ligne par Suricata (IPS, décision P4/P5 : 5 SID de très haute confiance). **Q** = quarantaine de la source par le script ; **N** = notification seule.

| Scénario | Attaque | SID | Suricata | Réponse | MITRE ATT&CK |
|---|---|---|---|---|---|
| A1 | Scan SYN depuis le WAN (≥ 20 SYN / 5 s, hors 80/443) | 1000001 | drop | Q (levée auto 30 min) | T1046, T1595.001 |
| A1 | Scan NULL | 1000004 | drop | Q | T1046 |
| A1 | Scan Xmas | 1000005 | drop | Q | T1046 |
| A2 | Inondation SYN vers le web (≥ 500 / s) | 1000002 | alert | **N** : source usurpable | T1498 |
| A5 | Force brute SSH depuis le WAN (≥ 5 SYN / 60 s) | 1000006 | alert | Q | T1110 |
| A6 | Force brute du formulaire `/login` (≥ 10 POST / 60 s) | 1000007 | alert | Q | T1110 |
| A6 | Injection SQL `UNION … SELECT` | 1000008 | drop | Q | T1190 |
| A6 | Traversée de répertoire | 1000009 | drop | Q | T1190 |
| A4 | Employés → Serveurs (matrice P3, règle 10) | 1000003 | alert | Q (pas de levée auto) | T1021 |
| A4 | Employés → DMZ / Admin (règle 11) | 1000010 | alert | Q | T1021 |
| A4 | Balayage ICMP depuis Employés | 1000011 | alert | Q | T1018 |
| N6 | DMZ → Employés / Admin (règle 12) | 1000012 | alert | **N** : machine vitale | T1021 |
| N6 | DMZ → Serveurs hors MySQL | 1000013 | alert | N | T1021 |
| N6 | La DMZ initie vers le WAN (reverse shell ?) | 1000014 | alert | N | T1059 |
| N6 | La BD initie une connexion TCP (règle 13) | 1000015 | alert | N | T1041 |
| N6 | La BD émet de l'UDP hors NTP | 1000016 | alert | N | T1041 |
| — | Tunnel WireGuard : flux autre que SSH | 1000017 | alert | N | T1572 |
| A3 | Tunnel DNS depuis Employés (étiquettes ≥ 30 car.) | 1000018 | alert | N | T1071.004 |

Pourquoi N et pas Q : la source de 1000002 est usurpable (un attaquant ferait isoler le client légitime) ; 1000012–1000016 visent des serveurs vitaux (une quarantaine automatique serait un déni de service auto-infligé : décision opérateur) ; 1000017/1000018 ont un taux de faux positifs non mesuré.

## 2. Séquence « attaque détectée et bloquée »

```mermaid
sequenceDiagram
    autonumber
    participant A as Attaquant 192.168.100.10
    participant S as Suricata (IPS netmap)
    participant E as eve.json
    participant R as reponse_auto.py
    participant API as API OPNsense
    participant PF as pf (règles 0a/0b)
    A->>S: GET /?id=1 UNION SELECT …
    S-->>A: paquet supprimé (drop, SID 1000008)
    S->>E: alert (action=blocked, severity=1) — t_alerte
    E->>R: ligne lue (suivi du fichier) — t_lue
    R->>R: SID ∈ quarantaine, hors liste blanche, disjoncteur OK
    R->>API: POST alias_util/add/QUARANTAINE {address}
    API->>PF: pfctl -t QUARANTAINE -T add
    R->>API: POST diagnostics/firewall/query_states puis del_state (adresse exacte)
    API->>PF: états existants supprimés — t_blocage
    R->>R: journal : mttr_ms = t_blocage − t_alerte
    A->>PF: nouvelle connexion (n'importe quel port)
    PF-->>A: bloquée par 0a (block quick, journalisée)
```

## 3. Logique de décision du script

```mermaid
flowchart TD
    L[ligne eve.json] --> T{event_type = alert ?}
    T -- non --> X[ignorée]
    T -- oui --> S{SID local connu ?}
    S -- non --> X
    S -- oui --> N{SID de notification<br/>ou severity ≠ 1 ?}
    N -- oui --> JN[journal : notification]
    N -- non --> W{IP en liste blanche ?}
    W -- oui --> JW[journal : ignore_liste_blanche]
    W -- non --> D{déjà en quarantaine ?}
    D -- oui --> P[prolonge le TTL si source WAN]
    D -- non --> C{≥ 5 quarantaines<br/>dans la minute ?}
    C -- oui --> JC[journal : disjoncteur]
    C -- non --> API[alias_util/add + query_states/del_state<br/>3 essais : 0,5 / 1 / 2 s]
    API -- échec --> JE[journal : echec_api<br/>nouvel essai à l'alerte suivante]
    API -- ok --> Q[état persistant + journal : quarantaine<br/>t_alerte, t_lue, t_blocage, mttr_ms]
```

Toutes les 30 s : levée des quarantaines WAN expirées (TTL 30 min), demandes `--liberer`, battement de cœur. Au démarrage, les quarantaines de `/var/db/reponse_auto/quarantaines.json` sont réappliquées (la table pf est vidée au redémarrage).

## 4. Prérequis OPNsense (faits par `installer_p5.sh`)

| Élément | Valeur | Vérifié en labo (OPNsense 26.7) |
|---|---|---|
| Alias | `QUARANTAINE`, type *External (advanced)* | ✔ table pf `<QUARANTAINE>` |
| Règle 0a | block, quick, flottante, toutes interfaces, `source = QUARANTAINE`, journalisée | ✔ 1re règle utilisateur dans `pfctl -sr` |
| Règle 0b | idem, `destination = QUARANTAINE` | ✔ |
| Utilisateur API | `reponse-auto`, mot de passe aléatoire inconnu, privilèges `page-diagnostics-tables` + `page-diagnostics-showstates` | ✔ |
| Clé | `/usr/local/etc/reponse_auto/api.key` (root, 600) | ✔ |
| TLS | autorité du certificat web → `opnsense-ca.pem`, vérifiée par le script | ✔ |
| Service | `/usr/local/etc/rc.d/reponse_auto` + crochet `rc.syshook.d/start` | ✔ |

```sh
# sur OPNsense, fichiers de soar/ et soar/opnsense/ copiés à plat dans /root/p5
cd /root/p5 && sh installer_p5.sh tout        # puis : sh installer_p5.sh verifier
```

Limite assumée : `page-diagnostics-showstates` autorise aussi `flush_states` (OPNsense n'a pas de privilège plus fin). La clé ne quitte pas le pare-feu.

## 5. Décisions de cohérence (PLAN §4)

| # | Point | Décision retenue |
|---|---|---|
| 3 | Qui lit eve.json | Le script lit le fichier local en direct ; P8 en garde une copie centrale ; P7 lit la copie de P8. |
| 7 | IDS ou IPS | IPS ; `drop` sur 1000001, 1000004, 1000005, 1000008, 1000009 ; le reste en `alert`, bloqué par la quarantaine. |
| 8 | MTTR | Mesuré par le script, même horloge (OPNsense) : `mttr_ms = t_blocage − t_alerte`. Fichier = `actions_soar.json` de P7. |
| 9 | Identifiants de scénarios | A1–A6 / N6 (catalogue P4/P6) ; les T1–T16 de la conception P5 y sont rattachés dans le tableau §1. |
