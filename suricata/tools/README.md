# `suricata/tools/` – outils P4

Python : **bibliothèque standard uniquement** (pas de pip sur OPNsense), Python ≥ 3.9. Shell : `sh` POSIX (FreeBSD et Linux).

| Outil | Où le lancer | Rôle |
|---|---|---|
| `verifier_config_opnsense.sh [A\|B] [--test]` | OPNsense | contrôle la config effective : mode netmap/pcap, déchargement, interfaces, Community ID, types eve, variables, règles, santé, contrat |
| `surveiller_suricata.py [--once]` | OPNsense | supervision : `PANNE` si aucun `stats` depuis 30 s, `RETABLI`, `PERTES` (`kernel_drops`) ; `--once` pour Monit/cron |
| `valider_eve.py <eve.json>` | partout | vérifie le contrat eve.json, compte les alertes par SID/action, liste les trous de `stats` |
| `lint_regles.py [--table] <fichier.rules>` | poste de travail | contrôle statique des règles locales (SID, drop autorisés, variables A/B, pcre) |
| `community_id.py proto src sport dst dport` | partout | Community ID v1 (jointure Suricata ↔ Zeek pour P8) |
| `mesure_perf.sh <A\|B> <condition> [N]` | client externe | RTT ICMP, poignée de main TCP, TTFB, débit → `resultats/performance/` |
| `collecter_charge.sh <A\|B> <condition> <durée>` | OPNsense | CPU, mémoire, CPU/RSS de Suricata, `kernel_drops` chaque seconde |
| `empaqueter_p4.sh` | ton PC | crée `p4.tar.gz` (outils + config + règles) à copier sur OPNsense |
| `installer_p4.sh tout B ips · reglages · regles · config A\|B [--eve] · etat · annuler` | OPNsense | déploiement complet sans GUI : réglages, ET Open (miroir local) + règles projet6, `conf.d/projet6.yaml` (ou `custom.yaml` sur OPNsense < 24), vérifie, annule |
| `configurer_ids.php A\|B ips\|ids\|off [regles…] [-SID…]` | OPNsense | réglages Suricata via le modèle MVC (onglets Settings / Download), désactivation de SID |
| `configurer_monit.php` + `sante_monit.sh` | OPNsense | Monit : service `suricata_sante` toutes les 30 s (panne = 30 s sans `stats`) |
| `test_detection.sh legitime\|wan\|employe` | client externe / attaquant / PC employé 2 | test rapide : une attaque par règle importante (labo isolé) |
| `generer_echantillons.py` | poste de travail | régénère `suricata/samples/*.sample.json` |
| `eve_contrat.py` | (module) | définition du contrat, partagée par les outils et les tests |

Copie sur OPNsense : `sh suricata/tools/empaqueter_p4.sh` puis `scp p4.tar.gz root@<opnsense>:/root/` et `tar -xzf /root/p4.tar.gz -C /root/p4` (détail : `docs/04-ids-ips/GUIDE-P3-PAS-A-PAS.md`).

## Tests

```sh
python3 -m unittest discover -s suricata/tools/tests -v
```

Ils couvrent : les vecteurs officiels Community ID (TCP, UDP, ICMP), les horodatages `+0100` et `+01:00`, les violations du contrat, la conformité des échantillons, la détection du trou de `stats` de F1, la machine d'états de la supervision, le linter (drop non autorisé, variable inconnue, SID en double ou hors plage), les 5 `drop` exactement, l'absence de quarantaine sur 1000002, des variables identiques en A et B et conformes à `CONVENTIONS.md`.
