# `suricata/samples/` – échantillons eve.json (P4)

> ⚠ **Échantillons synthétiques + extrait réel** : les deux fichiers `.sample.json` ont été générés par `suricata/tools/generer_echantillons.py` avant que le labo existe (format Suricata 7, testés par `test_outils_p4.py`). **`eve-etat-B-reel.json`** est l'extrait réel capturé en laboratoire (OPNsense 26.7 / Suricata 8.0.6, 2026-12-03) et validé par `valider_eve.py` ; tous les résultats du rapport proviennent des journaux réels du labo (`resultats/etat-B/`).

| Fichier | Contenu |
|---|---|
| `eve-etat-B-reel.json` | **extrait réel du labo (Suricata 8.0.6)** : 249 événements (trafic légitime N1, attaques WAN A1/A6, flux, DNS, `stats`, `drop`, `community_id`, `CONFORME`) |
| `eve-etat-B-campagne.sample.json` | synthétique (Suricata 7, conservé pour les tests unitaires) : une alerte par scénario principal, flux, TLS, `stats` |
| `eve-F1-panne-suricata.sample.json` | synthétique (Suricata 7, conservé pour les tests unitaires) : F1 (`stats` réguliers, trou de 72 s, redémarrage) |

## À quoi ils servent

- **P5** : tester `reponse_auto.py` hors labo (sévérité 1 → quarantaine ; 1000002 → jamais ; `blocked` / `allowed`).
- **P7** : tester `evaluateur_kpi.py` (horodatages `+0100`, regroupement d'alertes, `kernel_drops`).
- **P8** : tester la jointure avec Zeek. Les `community_id` sont **calculés réellement** et se recalculent à partir du quintuplet avec `suricata/tools/community_id.py`.
- **Tout le monde** : référence exécutable du contrat. `python3 suricata/tools/valider_eve.py <fichier>` doit répondre `CONFORME`.

## Remplacement par des extraits réels (après la campagne)

1. Sur OPNsense, extraire une fenêtre de chaque essai :
   `grep -E '"event_type":"(alert|flow|tls|stats)"' /var/log/suricata/eve.json > /root/extrait.json`
2. Garder une alerte par SID et par état, quelques `flow`/`tls`, et une minute de `stats`.
3. Anonymiser : les adresses du labo sont privées et documentées, on les garde ; retirer les éventuels noms d'hôte personnels, cookies et charges utiles (`payload` est désactivé dans `eve-log.yaml`).
4. Nommer `eve-etat-<A|B>-<scenario>.json` (sans `.sample`), vérifier avec `valider_eve.py`, puis supprimer les fichiers `.sample.json` correspondants.
