# P4 – Détection IDS/IPS (Suricata) : livrables de conception

P4 conçoit la brique de détection : **Suricata, logiciel d'OPNsense, inspecte le trafic de toutes les interfaces, écrit les alertes dans eve.json et bloque en ligne les attaques les plus sûres.** Les règles par attaque, leurs seuils définitifs et la quarantaine automatique sont du ressort de P5.

> 👉 **Mise en place dans le labo : suivre [`GUIDE-P3-PAS-A-PAS.md`](GUIDE-P3-PAS-A-PAS.md)** (17 étapes, chacune avec son résultat attendu et son dépannage).

Document de rôle d'origine : [`docs/pdf/P4-detection-IDS-IPS-Suricata.pdf`](../pdf/P4-detection-IDS-IPS-Suricata.pdf).

## Contenu

| # | Document | Contenu | Section du rapport |
|---|---|---|---|
| 1 | [`01-placement.md`](01-placement.md) | Suricata dans OPNsense, interfaces A/B, angles morts, état A avec ou sans IDS | 4.3, 9 |
| 2 | [`02-mode-ids-ips.md`](02-mode-ids-ips.md) | IPS netmap, `drop` sur 5 SID, critère alert → drop, repli IDS | 2.3, 4.3 |
| 3 | [`03-algorithme-suricata.md`](03-algorithme-suricata.md) | pseudo-code + diagramme d'activité | 2.3 |
| 4 | [`04-configuration-opnsense.md`](04-configuration-opnsense.md) | procédure de déploiement pas à pas, preuves à collecter | 4.3 |
| 5 | [`05-contrat-eve-json.md`](05-contrat-eve-json.md) | champs garantis à P5/P7/P8, règles d'interprétation | 4.3 (→ 4.5, 4.6, 7.5) |
| 6 | [`06-panne-degradation.md`](06-panne-degradation.md) | fail-open, supervision par `stats`, protocole F1 | 7.4 |
| 7 | [`07-performance.md`](07-performance.md) | ΔRTT, débit, CPU/RAM avec et sans IPS | 8.3 |
| 8 | [`08-regles-par-scenario.md`](08-regles-par-scenario.md) + [`regles-proposees.rules`](regles-proposees.rules) | une règle par scénario, commandes de déclenchement | 4.3, 7.3 |
| 9 | [`09-limites-et-coherence.md`](09-limites-et-coherence.md) | limites, menaces à la validité, points de cohérence | 9 |
| ▶ | [`GUIDE-P3-PAS-A-PAS.md`](GUIDE-P3-PAS-A-PAS.md) | **guide d'exécution dans le labo** (pour P3) | 4.3 (preuves) |

Texte des sections du rapport : [`rapport/sections/2.3-ids-ips.md`](../../rapport/sections/2.3-ids-ips.md), [`rapport/sections/4.3-deploiement-suricata.md`](../../rapport/sections/4.3-deploiement-suricata.md).

## Diagrammes (`diagrams/`, source `.drawio` + export `.svg`)

| Diagramme | Type |
|---|---|
| `placement-suricata-etat-B` | architecture / déploiement |
| `placement-suricata-etat-A` | architecture / déploiement |
| `activite-suricata` | activité (algorithme) |
| `sequence-panne-suricata` | séquence (dégradation F1) |
| `flux-eve-json` | flux de données (qui lit eve.json) |

## Interfaces avec l'équipe

| Avec | P4 reçoit | P4 fournit | Où |
|---|---|---|---|
| P2, P3 | adressage A et B, matrices des flux | inspection de chaque interface ; variables A/B | `suricata/config/vars-etat-*.yaml` |
| P5 | règles par attaque, seuil de quarantaine | eve.json en direct, sévérité, action ; proposition de règles | `05-contrat-eve-json.md`, `regles-proposees.rules` |
| P6 | scénarios d'attaque | une règle de détection par scénario ; protocole F1 | `08-…`, `06-…` |
| P7 | protocole de mesure | horodatage des alertes (MTTD), ΔRTT, charge | `07-performance.md`, `suricata/tools/mesure_perf.sh` |
| P8 | besoins de corrélation | Community ID, événements `flow`, `tls`, `stats` ; règle « 30 s sans stats » | `05-…`, `suricata/tools/community_id.py` |

## Avancement des tâches P4 (plan du dépôt, § 3)

| Tâche | Statut | Reste à faire en labo |
|---|---|---|
| Conception : placement, mode IPS, algorithme, contrat eve.json | ✔ | — |
| Configuration Suricata : catégories ET Open, variables A/B, offloading | ✔ **appliquée en labo** (OPNsense 26.7, Suricata 8.0.6, IPS netmap, 2026-12-03) | wg0 à inspecter quand P3 l'aura créé |
| eve.json : alert/flow/tls/stats, Community ID, JA3 | ✔ contrôlé en labo (`installer_p4.sh etat` : 0 échec) | — |
| Repli IDS documenté | ✔ | — |
| `suricata/samples/` | ✔ synthétiques **+ extrait réel** `eve-etat-B-reel.json` | — |
| Mode IDS/IPS par règle avec P5 (point 7) | ✔ proposé, 5 `drop` vérifiés `blocked` en labo | validation par P5 |
| Panne F1 avec P6 | ✔ **exécutée** (arrêt propre + `kill -STOP`) : `resultats/etat-B/F1*` | — |
| Mesures avec P7 | ✔ **exécutées** (ips-off / ips-on / ips-on + scan) : `resultats/performance/` | calcul officiel par P7 |
| Rapport P4 | ✔ [`rapport/P4/Rapport_P4_IDS-IPS_Suricata.pdf`](../../rapport/P4/Rapport_P4_IDS-IPS_Suricata.pdf) | — |

## Outils (`suricata/tools/`, bibliothèque standard Python, exécutables sur OPNsense)

Voir [`suricata/tools/README.md`](../../suricata/tools/README.md). Tests : `python3 -m unittest discover -s suricata/tools/tests -v`.
