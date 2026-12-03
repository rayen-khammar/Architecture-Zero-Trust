# 9. Limites, menaces à la validité et points de cohérence (P4)

> Rapport : entrée pour la section **9 Limites et menaces à la validité** (P1, avec P4, P6, P7, P8).

## 9.1 Limites de la détection

| # | Limite | Effet sur les résultats | Atténuation |
|---|---|---|---|
| L1 | Trafic intra-segment invisible (PC1 ↔ PC2 en B ; tout le LAN en A) | N5 et A4 en état A non détectés **par construction** | assumé ; isolation de ports ou un segment par poste en perspective |
| L2 | HTTPS non déchiffré | règles web (1000007–09) sans effet sur 443 | campagne A6 sur HTTP 80 ; JA3/SNI pour caractériser le TLS |
| L3 | Sources usurpables (SYN flood) | pas de quarantaine sur 1000002 / catégorie dos | limitation au pare-feu ; documenté en A2 |
| L4 | Règles écrites pour les scénarios connus | TPR surestimé par rapport à un attaquant réel (pas d'attaque inconnue) | ET Open en plus des règles locales ; le dire explicitement |
| L5 | Seuils (`detection_filter`) | un scan plus lent que 20 SYN/5 s n'est pas détecté par 1000001 | ET Open `emerging-scan` + P6 peut ajouter un scan lent pour mesurer cette limite |
| L6 | Pertes de capture (`kernel_drops`) sous charge | FN dus à la capture et non aux règles | `stats` collectés ; P7 sépare les deux causes |
| L7 | netmap en VM (vtnet/em, VLAN) | possible repli en IDS → MTTR > 0 | procédure de repli ; choix de carte consigné |
| L8 | Suricata bloqué ⇒ fail-closed de fait | coupure possible du trafic inspecté | supervision par `stats` (§ 6) ; à mesurer en F1 |
| L9 | Mise à jour ET Open figée | signatures datées | volontaire, pour comparer A et B à règles égales |

## 9.2 Menaces à la validité de la comparaison A / B

- **Mêmes règles, mêmes versions** : la différence A/B doit venir de la segmentation, pas d'un changement de signatures. Contrôle : même date de téléchargement ET Open, `suricata -V` identique, `lint_regles.py` passé sur le même fichier.
- **Ce qu'on attribue à l'IDS** : sans la mesure « A + IDS » (§ 1.5 de [`01-placement.md`](01-placement.md)), le gain mesuré entre A0 et B mélange segmentation **et** IDS.
- **Horloge** : MTTD et MTTR supposent qu'OPNsense, l'attaquant (vérité terrain) et la réponse automatique soient synchronisés en NTP. Vérifier le décalage (`ntpq -p` ou `chronyc tracking`) avant chaque série et le noter.
- **Échantillons synthétiques** : les fichiers de `suricata/samples/` sont générés. Aucun résultat du rapport ne doit en provenir ; ils servent seulement à tester les outils de P5, P7 et P8.

## 9.3 Points de cohérence traités ou ouverts par P4

| # | Point | Décision / proposition P4 | Avec | Statut |
|---|---|---|---|---|
| 4 | Suricata dans OPNsense ou boîte séparée | **dans OPNsense**, sur tous les diagrammes P4 | P1, P7 | ✔ appliqué |
| 7 | IDS ou IPS | **IPS**, `drop` sur 5 SID (1000001, 04, 05, 08, 09), le reste en `alert` | P5 | ✔ proposé, à valider par P5 |
| 3 | Qui lit eve.json | P5 en direct, P8 copie centrale, P7 lit la copie de P8 (§ 5.1) | P5, P7, P8 | ✔ documenté |
| 9 | Identifiants de scénarios | P4 utilise N1–N7 / A1–A6 / F1–F3 du livrable 1, § 7.2 | P6 | à aligner avec `catalogue-scenarios.md` |
| **11** (nouveau) | **État A avec ou sans Suricata ?** Le rôle P4 met Suricata en A, mais le tableau 7.2 attend « non détecté » en A pour A3/A6 | **A0 = pare-feu seul (référence) ; « A + IDS » en mesure optionnelle** | P1, P6, P7 | ☐ à trancher par P1 |
| **12** (nouveau) | **A3 sans règle** dans le tableau 5.2 | SID **1000018** proposé | P5, P6 | ☐ à valider par P5 |
| **13** (nouveau) | Format d'horodatage `+0100` (Suricata) vs `+01:00` (conventions) | les lecteurs acceptent les deux ; eve.json n'est jamais réécrit | P5, P7, P8 | ☐ à ajouter dans `CONVENTIONS.md` (P1) |
| **14** (nouveau) | VLAN ou un réseau virtuel par segment | **un réseau virtuel par segment** (plus sûr pour netmap) | P1, P3 | ☐ à décider par P3 |
