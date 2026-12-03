# `suricata/samples/` – échantillons eve.json (P4)

> ⚠ **Échantillons SYNTHÉTIQUES** : ils ont été générés par `suricata/tools/generer_echantillons.py` avant que le labo existe. Ils suivent le format eve.json de Suricata 7 et utilisent les adresses, SID et scénarios du projet. **Aucun résultat du rapport ne doit en provenir.**

| Fichier | Contenu |
|---|---|
| `eve-etat-B-campagne.sample.json` | une alerte par scénario principal (A1 SYN et NULL `blocked`, A2 `allowed` source usurpée, A3, A4, A5, A6 SQLi `blocked`, N6), flux, TLS (N1), `stats` toutes les 8 s |
| `eve-F1-panne-suricata.sample.json` | F1 : `stats` réguliers, arrêt de Suricata (trou de 72 s), redémarrage (`uptime` repart de 0) |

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
