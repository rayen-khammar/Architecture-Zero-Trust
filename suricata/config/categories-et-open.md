# Jeux de règles chargés (P4)

> Décision P4 : **ET Open limité à 5 catégories** + **règles locales** (fichier de P5, SID 1000001–1000999).
> Un seul jeu de règles pour les états A et B : seules les variables changent (`vars-etat-A.yaml` / `vars-etat-B.yaml`).

## 1. ET Open – catégories activées

Dans OPNsense : *Services → Intrusion Detection → Administration → Download*, filtrer sur `ET open`, cocher, puis **Download & Update Rules**.

| Fichier ET Open | Catégorie OPNsense | Scénarios concernés | Action par défaut |
|---|---|---|---|
| `emerging-scan.rules` | ET open/emerging-scan | A1 (balayages nmap) | alert |
| `emerging-dos.rules` | ET open/emerging-dos | A2 (inondation SYN), F2 | alert |
| `emerging-web_server.rules` | ET open/emerging-web_server | A6 (SQLi, traversée, force brute web) | alert |
| `emerging-exploit.rules` | ET open/emerging-exploit | A6, serveur web compromis | alert |
| `emerging-info.rules` | ET open/emerging-info | A3 (tunnel DNS, usages anormaux), N1–N7 (bruit) | alert |

> **Suricata 8 / OPNsense 26.7** : ET a supprimé `emerging-policy` (règles fusionnées dans `emerging-info`, préfixe `ET INFO`). `emerging-info` la remplace donc, et sort de la liste des exclusions ci-dessous. Labo sans Internet : les 5 fichiers sont servis en local par `installer_p4.sh regles` (miroir `suricata/config/opnsense-et-open-miroir.xml`, noms `etmiroir-*.rules`, ET Open version 11347).

**Toutes les règles ET Open restent en `alert`** : leur taux de faux positifs sur le labo est inconnu. Seules les signatures locales listées dans [`docs/04-ids-ips/02-mode-ids-ips.md`](../../docs/04-ids-ips/02-mode-ids-ips.md) passent en `drop`. Dans OPNsense, ne **pas** créer de politique (onglet *Policy*) qui change l'action d'une catégorie ET Open en `drop`.

## 2. Catégories volontairement exclues

| Catégorie | Pourquoi exclue |
|---|---|
| `emerging-malware`, `emerging-trojan`, `emerging-mobile_malware`, `emerging-phishing` | Pas de logiciel malveillant réel dans le labo ; bruit et charge CPU pour rien |
| `emerging-hunting` | Très bavarde : gonflent le FPR mesuré par P7 sans valeur pour les scénarios |
| `emerging-dns` | Optionnelle : la détection du tunnel DNS (A3) est assurée par la règle locale proposée 1000018. À activer seulement si P6 veut comparer |
| `emerging-web_client`, `emerging-games`, `emerging-chat`… | Hors du périmètre des scénarios |

Ajouter une catégorie = modifier ce fichier **et** refaire la phase 1 de P7 (trafic légitime sans IPS) pour mesurer son FPR.

## 2 bis. Signatures ET Open désactivées (faux positifs mesurés)

| SID | Signature | Mesure | Décision |
|---|---|---|---|
| 2002825 | ET INFO POSSIBLE Web Crawl using Curl | 1 alerte sur les 20 visites légitimes du client externe (N1, 2026-12-03) : le client du labo utilise curl | désactivée (`SIDS_DESACTIVES` dans `installer_p4.sh`) |

## 3. Règles locales

- Propriétaire : **P5** (`suricata/rules/p5-local.rules`, SID 1000001–1000017, + 1000018 proposé par P4 pour A3).
- Proposition P4 (une règle par scénario, vérifiée par `suricata/tools/lint_regles.py`) : [`docs/04-ids-ips/regles-proposees.rules`](../../docs/04-ids-ips/regles-proposees.rules).
- Les seuils définitifs (20 SYN/5 s, 500 SYN/s, 5 SSH/60 s, 10 POST/60 s, 3 pings/10 s) sont fixés par P5 après la phase 1 de P7.

## 4. Mise à jour

- Mise à jour ET Open : **figée pendant la campagne** (pas de mise à jour automatique planifiée), pour que A et B soient mesurés avec exactement les mêmes signatures. Noter la date de téléchargement dans `resultats/` (protocole P6).
- Vérifier après chaque *Apply* : `suricata/tools/verifier_config_opnsense.sh` (compte de règles chargées, absence d'erreur de variable).
