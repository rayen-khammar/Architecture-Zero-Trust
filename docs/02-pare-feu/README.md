# P2 – Pare-feu : adressage, flux et état A (OPNsense)

P2 est l'ingénieur pare-feu du projet. Son travail tient en deux parties :

1. **La conception** : le plan d'adressage, la matrice des flux initiale et l'algorithme du pare-feu stateful.
   Toute l'équipe en dépend, il fallait les finir en premier.
2. **L'état A dans le labo** : configurer le pare-feu périmétrique OPNsense (WAN / DMZ / LAN, refus par défaut),
   prouver qu'il fonctionne, puis construire les machines qui permettent de le tester.

L'état A est le point de départ du projet : un pare-feu classique qui protège le **périmètre**.
Une fois dans le LAN, tout est permis. L'état B (P3, P4, P5) le transforme en architecture Zero Trust,
et la comparaison des deux états (P6, P7) mesure la différence.

Document de rôle d'origine : [`docs/pdf/P2-adressage-et-flux.pdf`](../pdf/P2-adressage-et-flux.pdf).

## Contenu

| # | Document | Contenu |
|---|---|---|
| 1 | [`01-plan-adressage.md`](01-plan-adressage.md) | Adresse de chaque machine, plages réservées pour l'état B, correspondance avec le labo |
| 2 | [`02-matrice-flux-etat-A.md`](02-matrice-flux-etat-A.md) | Qui peut parler à qui, la règle OPNsense de chaque flux, résultats attendus des scénarios |
| 3 | [`03-algorithme-pare-feu.md`](03-algorithme-pare-feu.md) | Pseudo-code et diagramme d'activité du pare-feu stateful, correspondance avec pf |
| 4 | [`04-configuration-opnsense-etat-A.md`](04-configuration-opnsense-etat-A.md) | Configuration détaillée, méthode, commandes, vérifications, preuve du ping, problèmes rencontrés |
| 5 | [`05-vm-clientes.md`](05-vm-clientes.md) | Les 5 VM Debian 13 autour du pare-feu : construction, réseau, comptes, vérification |
| 6 | [`06-tests-etat-A.md`](06-tests-etat-A.md) | Campagne de tests de l'état A avec P6 : préparation, commandes, preuves, tableau pour la section 8.2 |

| Dossier | Contenu |
|---|---|
| [`diagrams/`](diagrams/) | `topologie-etat-A` et `activite-pare-feu-stateful` (source `.drawio` + export `.svg`) |
| [`figures/`](figures/) | 8 captures de la GUI d'OPNsense |
| [`lab/opnsense/etat-A/`](../../lab/opnsense/etat-A/README.md) | Configuration finale (secrets masqués), scripts de configuration, preuves |
| [`lab/hosts/etat-A/`](../../lab/hosts/etat-A/README.md) | Scripts de construction des VM clientes et leur vérification |

## Avancement

| Tâche | Statut | Preuve |
|---|---|---|
| Plan d'adressage | ✔ repris dans [`CONVENTIONS.md`](../../CONVENTIONS.md) | [`01-plan-adressage.md`](01-plan-adressage.md) |
| Matrice des flux initiale | ✔ | [`02-matrice-flux-etat-A.md`](02-matrice-flux-etat-A.md) |
| Algorithme stateful (pseudo-code + diagramme d'activité) | ✔ | [`03-algorithme-pare-feu.md`](03-algorithme-pare-feu.md) |
| Configuration d'OPNsense pour l'état A | ✔ appliquée et vérifiée avec `pfctl` (3–4 déc. 2026) | [`preuves/verification_etatA.txt`](../../lab/opnsense/etat-A/preuves/verification_etatA.txt) |
| Preuve : ping bloqué et journalisé | ✔ | [§ 4.7](04-configuration-opnsense-etat-A.md#47-preuve--ping-bloqué-et-journalisé), [`figures/07_live_log.png`](figures/07_live_log.png) |
| Captures de la GUI | ✔ 8 captures | [`figures/`](figures/) |
| VM clientes (attaquant, client externe, serveur web, BD, PC employé 2) | ✔ construites et vérifiées (6 déc. 2026) | [`verification_vms_etatA.txt`](../../lab/hosts/etat-A/verification_vms_etatA.txt) |
| Tests de l'état A avec P6 (N1, A1, A5, A4…) | ⏳ prêts (campagne essayée à blanc), à lancer | [`06-tests-etat-A.md`](06-tests-etat-A.md) |

## 1. Le labo

![Topologie du labo de l'état A](diagrams/topologie-etat-A.svg)

| Élément | Détail |
|---|---|
| PC hôte | Windows 11, Intel Core i5-13420H (8 cœurs), 24 Go de RAM. Joue aussi le **poste admin** (10.0.20.100) |
| Hyperviseur | VirtualBox 7.2.6, sans GNS3 : chaque zone est un réseau VirtualBox |
| Pare-feu | VM `OPNsense` : OPNsense 26.7 (FreeBSD 15.1), 4 Go de RAM, 2 vCPU, 3 cartes Intel PRO/1000 |
| WAN | em0 → réseau interne `WAN_LAB`, 192.168.100.1/24 |
| LAN | em1 → host-only `#2`, 10.0.20.1/24 (le PC hôte y est en 10.0.20.100) |
| DMZ | em2 → réseau interne `DMZ`, 10.0.10.1/24 |
| Machines de test | 5 VM Debian 13 (512 Mo, 1 vCPU chacune), aux adresses du [plan d'adressage](01-plan-adressage.md) |

Le guide du groupe pour l'état B utilise GNS3 sur Ubuntu. L'état A a été monté directement dans VirtualBox sous Windows,
avec les **mêmes adresses** (celles de [`CONVENTIONS.md`](../../CONVENTIONS.md)). Les résultats sont donc comparables.

## 2. Ce qui a été configuré sur le pare-feu

- **Système** : nom `fw-etatA.lab.local`, fuseau Africa/Tunis ; DNS (Unbound) et NTP servis **seulement sur le LAN** ;
  aucun serveur DHCP.
- **Interfaces** : WAN en adresse fixe sans passerelle. Les options *Block private networks* et *Block bogon networks* sont désactivées,
  car le WAN du labo est lui-même un réseau privé. La DMZ est activée sur em2.
- **Alias** : `WEB_SERVER` 10.0.10.10, `DB_SERVER` 10.0.20.50, `ADMIN_PC` 10.0.20.100, `PORTS_WEB` 80/443.
- **Règles**, toutes journalisées, évaluées de haut en bas, chaque interface terminée par un refus par défaut :

| Interface | # | Règle | Pourquoi |
|---|---|---|---|
| WAN | 10 | Pass TCP any → `WEB_SERVER` : 80, 443 | Le public visite le site, seul service publié |
| WAN | 20 | **Block + log** tout le reste | Personne de l'extérieur n'entre |
| LAN | auto | Anti-lockout : TCP → pare-feu 22, 80, 443 | Ne jamais perdre l'accès d'administration |
| LAN | 110 | Pass TCP LAN → WAN : 80, 443 | Navigation des employés |
| LAN | 120 | Pass UDP LAN → pare-feu : 53 | DNS |
| LAN | 130 | Pass UDP LAN → pare-feu : 123 | NTP |
| LAN | 140 | Pass TCP `ADMIN_PC` → `WEB_SERVER` : 22 | Seul le poste admin administre le serveur web |
| LAN | 150 | **Block + log** tout le reste | Refus par défaut (les règles « allow LAN to any » d'origine sont supprimées) |
| DMZ | 210 | Pass TCP `WEB_SERVER` → `DB_SERVER` : 3306 | Le site lit sa base, et rien d'autre |
| DMZ | 220 | **Block + log** tout le reste | Un serveur web piraté reste enfermé |

Détails, justification de chaque choix et sortie de `pfctl` : [`04-configuration-opnsense-etat-A.md`](04-configuration-opnsense-etat-A.md).

## 3. Comment c'est fait

Toute la configuration est faite **en SSH**, de façon scriptée, reproductible et sans risque de perdre l'accès :

1. **Accès** : une clé SSH dédiée (ed25519) est ajoutée au compte root depuis la GUI, puis SSH est activé.
   Les empreintes sont gardées dans un `known_hosts` propre au dossier de travail : rien n'est modifié ailleurs sur le PC.
2. **Sauvegarde** de `/conf/config.xml` avant toute modification, contrôlée par empreinte SHA-256.
3. **Génération** du nouveau `config.xml` sur le PC ([`build_config.py`](../../lab/opnsense/etat-A/scripts/build_config.py)),
   à partir de la configuration d'origine : système, interfaces, DNS, NTP, alias et règles.
4. **Déploiement sécurisé** sur le pare-feu :
   - un retour arrière automatique (« dead-man switch ») remet l'ancienne configuration au bout de 5 minutes si personne ne l'annule ;
   - le déploiement est lancé en tâche détachée, pour survivre à une coupure SSH ;
   - il **valide** la configuration avec les modèles d'OPNsense (le même code que la GUI), puis l'**applique**
     avec les fonctions de la GUI (interfaces, routage, DNS, filtre).
5. **Vérification** : `pfctl -sr` (règles chargées), contenu des tables d'alias, ports d'écoute de DNS et NTP, absence de DHCP.
   L'accès à la GUI et au SSH depuis 10.0.20.100 est contrôlé avant d'annuler le retour arrière.
6. **Preuves** :
   - un ping du poste admin vers le WAN, bloqué et journalisé ;
   - 8 captures de la GUI prises automatiquement (Playwright) ;
   - la configuration finale exportée avec ses secrets masqués.
7. **VM clientes** : image cloud officielle Debian 13 (SHA-512 vérifié), une VM modèle configurée par cloud-init, puis 5 clones.
   Chaque clone a sa carte sur le réseau du labo, plus une carte NAT de gestion **sans route, sans DNS et sans IPv6**.
   Ainsi, le trafic de test passe toujours par OPNsense.

Méthode complète et commandes : [§ 4.8](04-configuration-opnsense-etat-A.md#48-méthode-et-commandes) et [`05-vm-clientes.md`](05-vm-clientes.md).

## 4. Preuves

**Le refus par défaut fonctionne et laisse une trace.** Le ping du poste admin (10.0.20.100) vers 192.168.100.10 est perdu à 100 %.
Le journal du pare-feu montre les 4 requêtes, entrées sur em1 (LAN) et bloquées par la règle LAN 150 :

```
2026-12-04T12:07:08+01:00 fw-etatA.lab.local filterlog ... em1,match,block,in,4,...,icmp,...,10.0.20.100,192.168.100.10,datalength=40
```

**Les VM sont prêtes et isolées.** Chaque VM a la bonne adresse et sa route par défaut via OPNsense, et ne joint pas Internet (IPv4 et IPv6).
Le flux normal serveur web → base de données traverse le pare-feu (règle DMZ 210) et renvoie les données
([`verification_vms_etatA.txt`](../../lab/hosts/etat-A/verification_vms_etatA.txt)).

| Fichier | Contenu |
|---|---|
| [`preuves/verification_etatA.txt`](../../lab/opnsense/etat-A/preuves/verification_etatA.txt) | Interfaces, routes, `pfctl -sr`, tables d'alias, sockets DNS/NTP, absence de DHCP |
| [`preuves/pf_rules_before.txt`](../../lab/opnsense/etat-A/preuves/pf_rules_before.txt) | Règles pf **avant** la modification (pour comparer) |
| [`preuves/ping_192.168.100.10.txt`](../../lab/opnsense/etat-A/preuves/ping_192.168.100.10.txt), [`preuves/ping_firewall_log.txt`](../../lab/opnsense/etat-A/preuves/ping_firewall_log.txt) | Le ping bloqué et les lignes du journal du pare-feu |
| [`preuves/deploy-log.txt`](../../lab/opnsense/etat-A/preuves/deploy-log.txt), [`preuves/rollback-log.txt`](../../lab/opnsense/etat-A/preuves/rollback-log.txt) | Déroulement du déploiement et du retour arrière |
| [`preuves/virtualbox-opnsense.txt`](../../lab/opnsense/etat-A/preuves/virtualbox-opnsense.txt) | Cartes réseau de la VM OPNsense |
| [`fw-etatA.sanitized.xml`](../../lab/opnsense/etat-A/fw-etatA.sanitized.xml) | Configuration finale (secrets masqués) |

<details>
<summary><b>Voir les 8 captures de la GUI</b></summary>

#### 01 – Vue d'ensemble des interfaces
![Interfaces](figures/01_interfaces_overview.png)

#### 02 – Affectation des interfaces (em0 WAN, em1 LAN, em2 DMZ)
![Affectations](figures/02_interfaces_assignments.png)

#### 03 – Alias
![Alias](figures/03_aliases.png)

#### 04 – Règles WAN
![Règles WAN](figures/04_rules_wan.png)

#### 05 – Règles LAN (avec l'anti-lockout)
![Règles LAN](figures/05_rules_lan.png)

#### 06 – Règles DMZ
![Règles DMZ](figures/06_rules_dmz.png)

#### 07 – Journal en direct : le ping vers 192.168.100.10 est bloqué
![Live View](figures/07_live_log.png)

#### 08 – Sauvegardes de configuration
![Sauvegardes](figures/08_backups.png)

</details>

## 5. Tests de l'état A (avec P6)

Les 4 tests demandés à P2 correspondent aux scénarios du catalogue de P6 :

| Test | ID | Attendu dans l'état A |
|---|---|---|
| Accès au site web | N1 | Autorisé |
| Scan de ports | A1 | Seuls 80 et 443 répondent, le reste est filtré et journalisé |
| Brute force SSH | A5 | Bloqué et journalisé |
| PC piraté vers la base de données | A4 | **Accès réussi, aucune trace** : le LAN est plat, le pare-feu ne voit rien |

Les scripts de P6 sont déjà copiés dans les VM, et la campagne a été essayée à blanc (`--dry`) avec `ETAT=A`.
La campagne réelle reste à lancer avec P6. Marche à suivre et tableau à remplir : [`06-tests-etat-A.md`](06-tests-etat-A.md).

## 6. Problèmes rencontrés (résumé)

| Problème | Solution |
|---|---|
| Fausses erreurs de validation (« WEB_SERVER is not a valid alias ») | OPNsense met les modèles en cache selon `persisted_at` : mise à jour de cet attribut |
| Coupure SSH au premier déploiement | Configuration d'origine remise aussitôt ; déploiement détaché sur le pare-feu + retour arrière automatique |
| Le ping de preuve ne passait pas par le pare-feu | Le PC n'avait pas de route vers le WAN du labo : route Windows **temporaire**, supprimée après le test |
| Shell root en csh, chemins convertis par Git Bash | Scripts envoyés à `/bin/sh -s` ; `MSYS_NO_PATHCONV=1` |
| Horloge du pare-feu fausse (≈ 1 h d'avance) | Cause : VirtualBox donne l'heure locale comme horloge matérielle. Correction prévue avant les tests (`--rtc-use-utc on`) |
| Fuite IPv6 des VM par la carte NAT de gestion | `accept-ra: false` : plus aucun accès à Internet, en IPv4 comme en IPv6 |

Détails : [§ 4.9](04-configuration-opnsense-etat-A.md#49-problèmes-rencontrés-et-solutions) et [§ 5.5](05-vm-clientes.md#55-problèmes-rencontrés).

## 7. Limites de l'état A (pour l'analyse)

- **LAN plat** : les machines du LAN se parlent sans passer par le pare-feu. Le PC employé 2 atteint la base de données (scénario A4).
  C'est la faille principale que la segmentation de l'état B corrige.
- **DMZ → LAN** : la base de données est sur le LAN, donc la règle 210 ouvre un flux de la DMZ vers le LAN.
  Un serveur web compromis atteint directement un hôte du LAN sur le port 3306.
- **Aucune détection** : le pare-feu filtre et journalise, mais ne reconnaît pas une attaque (pas d'IDS dans l'état A).
- **Anti-lockout** : tout le LAN, et pas seulement le poste admin, peut joindre la GUI et le SSH du pare-feu.
- **Écarts du labo** : PC employé 1 non construit ; le poste admin est le PC hôte Windows ;
  les VM du WAN et de la DMZ ne peuvent pas utiliser le NTP du pare-feu (la matrice ne l'autorise que depuis le LAN).

## 8. Interfaces avec l'équipe

| Avec | P2 fournit | Où |
|---|---|---|
| P1 | Plan d'adressage et matrice des flux pour `CONVENTIONS.md` et les schémas d'architecture | [`01-…`](01-plan-adressage.md), [`02-…`](02-matrice-flux-etat-A.md) |
| P3 | Configuration de départ de l'état B : interfaces, alias, règles de l'état A | [`fw-etatA.sanitized.xml`](../../lab/opnsense/etat-A/fw-etatA.sanitized.xml) |
| P4 | Interfaces à inspecter et adresses de l'état A (variables Suricata) | [`01-…`](01-plan-adressage.md), [§ 4.1](04-configuration-opnsense-etat-A.md#41-cartes-réseau) |
| P6 | Un labo de l'état A prêt, avec les résultats attendus de chaque scénario | [`06-tests-etat-A.md`](06-tests-etat-A.md), [`02-…` § 2.4](02-matrice-flux-etat-A.md#24-résultats-attendus-des-scénarios-de-p6-dans-létat-a) |
| P8 | Journal du pare-feu : `/var/log/filter/latest.log` (filterlog), une ligne par paquet journalisé, avec l'UUID de la règle | [§ 4.7](04-configuration-opnsense-etat-A.md#47-preuve--ping-bloqué-et-journalisé) |
