# 1. Placement de Suricata (P4)

> Rapport : section **4.3** (déploiement) · entrée pour la section **9** (angles morts).
> Diagrammes : [`placement-suricata-etat-B`](diagrams/placement-suricata-etat-B.svg) · [`placement-suricata-etat-A`](diagrams/placement-suricata-etat-A.svg) (source `.drawio` à côté).

## 1.1 Décision

**Suricata est un logiciel d'OPNsense, pas une machine séparée.** Il écoute **toutes** les interfaces du pare-feu (règle d'architecture du livrable 1, point de cohérence 4) :

| État | Interfaces inspectées | Nombre |
|---|---|---|
| **B** (Zero Trust) | WAN, DMZ (VLAN 10), Employés (VLAN 21), Serveurs (VLAN 22), Admin (VLAN 23), `wg0` | 6 |
| **A** (périmétrique) | WAN, DMZ, LAN | 3 |

Comme un segment = une interface du pare-feu (règle de P3), **tout trafic entre segments passe devant Suricata**.

![Placement de Suricata – état B](diagrams/placement-suricata-etat-B.svg)

## 1.2 Pourquoi dans OPNsense, et en ligne avant le moteur de règles

| Option | Avantage | Inconvénient | Retenue |
|---|---|---|---|
| Sonde séparée sur un port miroir | n'ajoute aucune latence ; panne sans effet sur le trafic | ne peut **pas bloquer** ; une VM de plus (le labo est limité à 8) ; un miroir par segment | ✘ |
| Suricata dans OPNsense, mode IDS (pcap) | simple, aucune latence ajoutée | blocage seulement via la réponse automatique (délai = MTTR) | repli |
| **Suricata dans OPNsense, mode IPS (netmap)** | bloque en ligne (≈ 0 s) ; voit chaque interface ; 0 VM en plus | latence ajoutée (mesurée, § 7) ; dépend de netmap | **✔** |

Avec netmap, Suricata reçoit les trames **avant** le moteur de règles du pare-feu. Conséquence voulue : **un scan que le refus par défaut aurait bloqué est quand même détecté** (ex. A5 force brute SSH depuis le WAN : le pare-feu refuse, Suricata compte les SYN et alerte). C'est ce qui permet de mesurer la détection, et pas seulement le filtrage.

## 1.3 Ce que Suricata voit par interface (état B)

| Interface | Trafic vu | Scénarios détectés ici |
|---|---|---|
| WAN | tout ce que l'attaquant envoie, avant décision du pare-feu | A1, A2, A5, A6 (et N1) |
| DMZ | trafic du serveur web (y compris ce qu'il initie) | A6 (côté serveur), serveur web compromis (1000012–14) |
| Employés | trafic des PC qui **sort** du segment | A3 (DNS vers 10.0.21.1), A4 |
| Serveurs | trafic de la BD | N2, N6 (BD qui initie) |
| Admin | SSH d'administration | N7 |
| `wg0` | trafic **déchiffré** de l'admin distant | N4 (flux hors SSH : 1000017) |

`wg0` : le trafic chiffré arrive sur WAN (UDP 51820, illisible) ; il est déchiffré sur `wg0` puis ressort par DMZ/Serveurs. Il est donc inspecté **deux fois** en clair (`wg0` + interface de sortie) : si netmap ne fonctionne pas sur `wg0`, l'inspection reste assurée sur l'interface de sortie (à vérifier en labo, voir [`09-limites-et-coherence.md`](09-limites-et-coherence.md)).

## 1.4 Angles morts connus et assumés

| # | État | Angle mort | Pourquoi | Conséquence mesurée |
|---|---|---|---|---|
| 1 | A | PC employé 2 → BD (et tout trafic intra-LAN) | même LAN, pas de passage par OPNsense | A4 réussit **sans trace** en A : c'est la faille que la segmentation corrige |
| 2 | B | PC employé 1 ↔ PC employé 2 | même segment Employés (point 2 de P1) | N5 « possible, hors pare-feu » : non détecté en B non plus |
| 3 | A, B | contenu HTTPS (443) | chiffré : Suricata ne voit que la poignée de main TLS (SNI, JA3) | les règles web (1000007–09) ne valent que sur HTTP 80 |

Pour le 1 et le 2, P8 capture sur le pont du LAN (A) ou sur la machine cible ; ce n'est pas le rôle de Suricata.

## 1.5 État A : quand Suricata est-il actif ?

Les livrables sont contradictoires (point de cohérence **11**, voir [`09-limites-et-coherence.md`](09-limites-et-coherence.md)) : le rôle P4 place Suricata aussi en état A, alors que le tableau 7.2 du livrable 1 attend « non détecté » en A pour A3 et A6, ce qui suppose un état A **sans** IDS.

**Recommandation P4** :

- **A0 = état A de référence, pare-feu seul, Suricata désactivé.** C'est « l'existant » du livrable 1 et cela rend le tableau 7.2 exact.
- **A + IDS (optionnel)** : même état A, Suricata actif avec `vars-etat-A.yaml`. Cette mesure sépare l'apport de la **segmentation** de celui de **l'IDS**. Elle montre aussi que, même avec un IDS, A4 reste invisible en A.

La configuration A est fournie (`vars-etat-A.yaml`, 3 interfaces) pour que cette mesure soit possible sans retravailler les règles.
