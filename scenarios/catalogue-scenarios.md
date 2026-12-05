# Catalogue des scénarios (schéma d'ID unique)

Propriétaire : P6. Les adresses sont celles de l'**état B** (voir `CONVENTIONS.md`) ; en état A, utiliser les IP du LAN (variable `ETAT=A`).
Les cases « à compléter » dépendent des autres rôles et ne doivent pas être remplies de mémoire.

Familles : **N** nominal (trafic légitime) · **A** attaque (malveillant, labo isolé uniquement) · **F** panne ou charge.

Note : dans `verite_terrain.csv`, `ip_dst` et `port` désignent le flux principal ; certains scripts testent plusieurs flux (N3, N4, N7, A4), tous listés ci-dessous.

## 1. Scénarios nominaux (type : légitime)

| ID | Description | Source → Destination | Commande (script) | Attendu état A | Attendu état B | MITRE | SID |
|---|---|---|---|---|---|---|---|
| N1 | Le client externe consulte le site | Client externe → 10.0.10.10:80/443 | `nominal/n1_web.sh` | Autorisé | Autorisé, inspecté, aucune alerte | – | – |
| N2 | Le site interroge la base de données | Serveur web → 10.0.22.50:3306 | `nominal/n2_site_bd.sh` | Autorisé | Autorisé (une machine, un port) | – | – |
| N3 | DNS et NTP des employés vers le pare-feu | PC employé 1 → pare-feu .1 : 53, 123 | `nominal/n3_dns_ntp.sh` | Autorisé | Autorisé | – | – |
| N4 | Admin distant en SSH par WireGuard | 10.0.30.2 → 10.0.10.10 et 10.0.22.50 : 22 | `nominal/n4_admin_wireguard.sh` | Sans objet | Autorisé ; tout autre flux du tunnel est signalé | T1133 (cas détourné) | à compléter avec P5 |
| N5 | PC employé 2 vers PC employé 1 | 10.0.21.11 → 10.0.21.10 | `nominal/n5_pc2_pc1.sh` | Possible | Possible (limite connue, hors pare-feu) | – | – |
| N6 | La BD tente d'initier une connexion | 10.0.22.50 → WAN | `nominal/n6_bd_initie.sh` | Non contrôlé | Refusé, alerte | – | dans 1000012–17, à préciser avec P5 |
| N7 | Poste admin en SSH vers les serveurs | 10.0.23.100 → 10.0.10.10 et 10.0.22.50 : 22 | `nominal/n7_poste_admin.sh` | Autorisé | Autorisé | – | – |

## 2. Attaques (type : malveillant)

| ID | Description | Source → Destination | Commande (script) | Attendu état A | Attendu état B | MITRE | SID |
|---|---|---|---|---|---|---|---|
| A1 | Balayage de ports SYN, NULL, Xmas | Attaquant → 10.0.10.10 | `attaques/a1_scan_syn.sh syn\|null\|xmas` | Seuls 80 et 443 répondent | Drop et quarantaine de l'attaquant | T1595.001, T1046 | 1000001 (SYN), 1000004–05 (NULL, Xmas) |
| A2 | Inondation SYN, y compris adresse usurpée | Attaquant → 10.0.10.10:443 | `attaques/a2_syn_flood.sh` (`SPOOF=1`) | Service dégradé | Alerte sans quarantaine ; le client légitime n'est pas isolé | T1498.001 | 1000002 |
| A3 | Tunnel DNS depuis le PC employé 2 | 10.0.21.11 → pare-feu .1 : 53 | `attaques/a3_tunnel_dns.sh` | Non détecté | Alerte (règle DNS + assistant IA) | T1071.004 | à compléter avec P5 |
| A4 | Mouvement latéral PC2 vers BD et poste admin | 10.0.21.11 → 10.0.22.50 et 10.0.23.100 | `attaques/a4_mouvement_lateral.sh` | Accès réussi, aucune trace | Refusé, alerte au premier SYN, quarantaine | T1021.004, T1018 | 1000003, 1000010–11 |
| A5 | Force brute SSH depuis le WAN | Attaquant → 10.0.10.10:22 | `attaques/a5_bruteforce_ssh.sh` | Bloqué | Bloqué, alerte, quarantaine | T1110 | 1000006 |
| A6 | Attaques web : injection SQL, traversée, force brute formulaire | Attaquant → 10.0.10.10:80 | `attaques/a6_attaques_web.sh` | Non détecté | Drop ou alerte, quarantaine | T1190, T1110 | 1000007, 1000008–09 |

## 3. Pannes et charge (type : voir note)

| ID | Description | Machines | Commande (script) | Attendu état B | SID |
|---|---|---|---|---|---|
| F1 | Panne de Suricata pendant un balayage | Attaquant + OPNsense | `pannes/f1_panne_suricata.sh` (guidé) | Filtrage maintenu, panne détectée en 30 s | – |
| F2 | Inondation SYN et navigation simultanées | Attaquant + Client externe | `pannes/f2_charge.sh attaque` et `client` | Latence mesurée, site disponible | 1000002 |
| F3 | Arrêt du script de réponse pendant un balayage | Attaquant + OPNsense | `pannes/f3_arret_reponse.sh` (guidé) | Drop maintenu, relance automatique | – |

Note : dans `verite_terrain.csv`, F2 côté attaque est `malveillant`, F2 côté client est `legitime`.
F1 et F3 : le balayage est `malveillant`.

## 4. Correspondance avec les anciens identifiants

À remplir avec P5 (T1–T16) et P7 (A1, A3, A4). **Ne rien deviner.**

| Ancien ID | Origine | Nouvel ID |
|---|---|---|
| T1 … T16 | P5 | à compléter (demander le tableau à P5) |
| A1 (scan SYN Nmap) | P7 | A1 |
| A3 (requête applicative légitime) | P7 | **N1** (A3 désigne désormais le tunnel DNS) |
| A4 (SSH latéral) | P7 | A4 |
