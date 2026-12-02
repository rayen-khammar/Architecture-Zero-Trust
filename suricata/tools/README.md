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
| `generer_echantillons.py` | poste de travail | régénère `suricata/samples/*.sample.json` |
| `eve_contrat.py` | (module) | définition du contrat, partagée par les outils et les tests |

Copie sur OPNsense : `scp suricata/tools/*.py suricata/tools/*.sh suricata/config/*.yaml root@<opnsense>:/root/p4/`.

## Tests

```sh
python3 -m unittest discover -s suricata/tools/tests -v
```

Ils couvrent : les vecteurs officiels Community ID (TCP, UDP, ICMP), les horodatages `+0100` et `+01:00`, les violations du contrat, la conformité des échantillons, la détection du trou de `stats` de F1, la machine d'états de la supervision, le linter (drop non autorisé, variable inconnue, SID en double ou hors plage), les 5 `drop` exactement, l'absence de quarantaine sur 1000002, des variables identiques en A et B et conformes à `CONVENTIONS.md`.
