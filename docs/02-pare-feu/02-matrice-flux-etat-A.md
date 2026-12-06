# 2. Matrice des flux initiale (état A)

Deuxième livrable de P2 : **qui a le droit de parler à qui**. Politique par défaut : **tout ce qui n'est pas listé est bloqué.**
Document d'origine : [`docs/pdf/P2-adressage-et-flux.pdf`](../pdf/P2-adressage-et-flux.pdf).

## 2.1 Matrice

| Source | Destination | Service | Autorisé ? | Pourquoi |
|---|---|---|---|---|
| WAN (client externe) | Serveur web (DMZ) | HTTP 80, HTTPS 443 | Oui | Le public visite le site |
| LAN | WAN | HTTP 80, HTTPS 443 | Oui | Navigation des employés |
| Serveur web (DMZ) | Base de données (LAN) | MySQL 3306 | Oui | Le site lit ses données |
| Poste admin (LAN) | Serveur web (DMZ) | SSH 22 | Oui | Administration |
| WAN | LAN | Tout | Non | Personne de l'extérieur n'entre dans le LAN |
| DMZ | LAN (sauf BD:3306) | Tout | Non | Un serveur web piraté reste bloqué |

**Limite volontaire** : à l'intérieur du LAN, les machines se parlent sans passer par le pare-feu.
Le PC employé 2 peut donc atteindre la base de données. C'est la faille que la segmentation de l'état B corrigera.

## 2.2 Mise en œuvre dans OPNsense

Chaque ligne de la matrice correspond à une règle précise (numéros de [`04-configuration-opnsense-etat-A.md`](04-configuration-opnsense-etat-A.md#45-règles-de-pare-feu)).

| Ligne de la matrice | Règle OPNsense | Détail |
|---|---|---|
| WAN → serveur web, 80/443 | WAN 10 : pass TCP any → `WEB_SERVER` port `PORTS_WEB` | Le seul service publié |
| LAN → WAN, 80/443 | LAN 110 : pass TCP LAN net → WAN net port `PORTS_WEB` | Destination limitée au réseau WAN du labo, qui n'a pas de sortie vers Internet |
| Serveur web → BD, 3306 | DMZ 210 : pass TCP `WEB_SERVER` → `DB_SERVER` port 3306 | Une machine, un port |
| Poste admin → serveur web, 22 | LAN 140 : pass TCP `ADMIN_PC` → `WEB_SERVER` port 22 | Seul le poste admin, pas tout le LAN |
| WAN → LAN, tout : non | WAN 20 : block + log, any → any | Refus par défaut du WAN |
| DMZ → LAN (sauf BD:3306) : non | DMZ 220 : block + log, any → any | Refus par défaut de la DMZ |
| Tout le reste | LAN 150 : block + log, any → any | Refus par défaut du LAN |

Chaque interface se termine par une règle « bloquer tout et journaliser ».
Ainsi, le refus par défaut est **explicite** et chaque paquet refusé laisse une trace dans le journal du pare-feu.

## 2.3 Flux ajoutés au moment de la configuration

Ces flux ne figurent pas dans la matrice de conception, mais ils étaient demandés pour l'état A ou indispensables :

| Source | Destination | Service | Règle | Pourquoi |
|---|---|---|---|---|
| LAN | Pare-feu (10.0.20.1) | DNS, UDP 53 | LAN 120 | Résolution de noms par Unbound (scénario N3) |
| LAN | Pare-feu (10.0.20.1) | NTP, UDP 123 | LAN 130 | Source de temps commune (scénario N3, voir `CONVENTIONS.md` § 2) |
| LAN | Pare-feu | TCP 22, 80, 443 | anti-lockout (automatique) | Ne jamais perdre l'accès à la GUI et au SSH du pare-feu |

Remarque pour P1 et P6 : `CONVENTIONS.md` prévoit OPNsense comme source de temps de toutes les machines.
Dans l'état A, la matrice n'autorise le NTP que depuis le LAN : le serveur web (DMZ) et les machines du WAN
ne peuvent pas joindre le NTP du pare-feu. Dans le labo, elles gardent l'heure du PC hôte (voir [`05-vm-clientes.md`](05-vm-clientes.md)).

## 2.4 Résultats attendus des scénarios de P6 dans l'état A

Déduits de la matrice et des règles (catalogue : [`scenarios/catalogue-scenarios.md`](../../scenarios/catalogue-scenarios.md)) :

| ID | Flux | Règle qui décide | Attendu état A |
|---|---|---|---|
| N1 | Client externe → serveur web 80/443 | WAN 10 | Autorisé |
| N2 | Serveur web → BD 3306 | DMZ 210 | Autorisé |
| N3 | PC employé → pare-feu 53, 123 | LAN 120, 130 | Autorisé |
| N5 | PC employé 2 → PC employé 1 | aucune (même réseau) | Possible, hors pare-feu |
| N6 | BD → WAN port 80 | LAN 110 | Non contrôlé (autorisé : la BD fait partie du « LAN net ») |
| N7 | Poste admin → serveur web 22 | LAN 140 | Autorisé (vers la BD : même réseau, hors pare-feu) |
| A1 | Attaquant → serveur web, scan | WAN 10 puis WAN 20 | Seuls 80 et 443 répondent |
| A2 | Attaquant → serveur web 443, inondation SYN | WAN 10 | Passe (aucune limite de débit) : service dégradé |
| A3 | PC employé 2 → pare-feu 53, tunnel DNS | LAN 120 | Passe, non détecté |
| A4 | PC employé 2 → BD 3306 et 22 | aucune (même réseau) | Accès réussi, aucune trace |
| A5 | Attaquant → serveur web 22, brute force | WAN 20 | Bloqué et journalisé |
| A6 | Attaquant → serveur web 80, attaques web | WAN 10 | Passe, non détecté |
