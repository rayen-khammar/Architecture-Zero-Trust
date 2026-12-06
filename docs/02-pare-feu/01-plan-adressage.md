# 1. Plan d'adressage (architecture initiale, état A)

C'est le premier livrable de P2 : toute l'équipe en dépend. Il est repris tel quel dans [`CONVENTIONS.md`](../../CONVENTIONS.md),
qui reste la source de vérité. Document d'origine : [`docs/pdf/P2-adressage-et-flux.pdf`](../pdf/P2-adressage-et-flux.pdf).

## 1.1 Règles d'adressage

- 8 machines au total. Le pare-feu prend l'adresse **.1 dans chaque zone** : c'est la passerelle de chaque réseau.
- Serveurs et pare-feu en **IP statique**. Les PC peuvent recevoir leur IP par DHCP depuis OPNsense, dans la même plage.
  Dans le labo de l'état A, toutes les adresses sont statiques (aucun serveur DHCP), pour que chaque essai soit reproductible.
- Masque /24 partout.

## 1.2 Machines

| Zone | Réseau | Machine | Rôle | Services | IP |
|---|---|---|---|---|---|
| Toutes | – | Pare-feu OPNsense | Relie les zones (+ Suricata dans l'état B) | – | .1 dans chaque zone |
| WAN | 192.168.100.0/24 | Attaquant | Lance les attaques (nmap, hping3, hydra) | – | 192.168.100.10 |
| WAN | 192.168.100.0/24 | Client externe | Simule un visiteur Internet normal | – | 192.168.100.20 |
| DMZ | 10.0.10.0/24 | Serveur web | Site public | HTTP 80, HTTPS 443 | 10.0.10.10 |
| LAN | 10.0.20.0/24 | PC employé 1 | Utilisateur normal | – | 10.0.20.10 |
| LAN | 10.0.20.0/24 | PC employé 2 | Utilisateur « piraté » (test de mouvement latéral) | – | 10.0.20.11 |
| LAN | 10.0.20.0/24 | Base de données | Données du site | MySQL 3306 | 10.0.20.50 |
| LAN | 10.0.20.0/24 | Poste admin | Administre les serveurs | SSH 22 | 10.0.20.100 |

## 1.3 Correspondance avec le labo (VirtualBox)

| Zone | Interface OPNsense | Réseau VirtualBox | Adresse du pare-feu | VM du labo |
|---|---|---|---|---|
| WAN | em0 (WAN) | Réseau interne `WAN_LAB` | 192.168.100.1 | `etatA-attaquant` (.10), `etatA-client-externe` (.20) |
| DMZ | em2 (OPT1, « DMZ ») | Réseau interne `DMZ` | 10.0.10.1 | `etatA-srv-web` (.10) |
| LAN | em1 (LAN) | Host-only `#2` | 10.0.20.1 | `etatA-srv-bdd` (.50), `etatA-pc-employe2` (.11), PC hôte Windows = poste admin (.100) |

- **PC employé 1** (10.0.20.10) n'a pas été construit dans ce labo. Les scénarios qui en ont besoin sont traités
  dans [`06-tests-etat-A.md`](06-tests-etat-A.md).
- Le **poste admin** est le PC hôte Windows : son adaptateur host-only porte l'adresse 10.0.20.100.
  C'est l'alias `ADMIN_PC` du pare-feu.
- Les adresses du serveur web, de la base de données et du poste admin sont aussi des **alias** du pare-feu
  (`WEB_SERVER`, `DB_SERVER`, `ADMIN_PC`). Changer une adresse se fait donc à un seul endroit.

## 1.4 Plages réservées pour la segmentation (état B)

Ces réseaux ne servent à rien d'autre jusqu'à la semaine 5, quand P3 découpe le LAN.

| Futur segment | Réseau | Machines qui y migrent |
|---|---|---|
| Employés | 10.0.21.0/24 | PC employé 1 et 2 |
| Serveurs | 10.0.22.0/24 | Base de données |
| Admin | 10.0.23.0/24 | Poste admin |

Le WAN (192.168.100.0/24) et la DMZ (10.0.10.0/24) gardent les mêmes adresses dans les deux états.
