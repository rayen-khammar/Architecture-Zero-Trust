<!-- Section P6 – version rédigée SANS résultats.
     Règle : le texte décrit la méthode et les résultats ATTENDUS (hypothèses).
     Les cases « À COMPLÉTER » se remplissent uniquement avec des mesures réelles. -->

# 7 Protocole expérimental

Cette section décrit la manière dont les deux architectures (état A, périmétrique, et état B, Zero Trust) sont comparées. Le protocole vise trois qualités : un **comparatif équitable** (les mêmes scénarios sont rejoués dans les deux états), une **mesure objective** (chaque essai est enregistré dans une vérité terrain horodatée) et une **reproductibilité** (scripts et paramètres versionnés).

## 7.1 Conditions expérimentales

### 7.1.1 Environnement

Le laboratoire virtuel, isolé de tout réseau extérieur, comprend huit machines : le pare-feu OPNsense (qui héberge Suricata et WireGuard), un attaquant, un client externe, un serveur web, deux postes employés, une base de données et un poste d'administration. Dans l'état A, un pare-feu périmétrique sépare le WAN, une DMZ et un LAN unique. Dans l'état B, le LAN est découpé en trois segments (Employés, Serveurs, Administration), que seul OPNsense relie, et l'administration à distance passe par un tunnel WireGuard. Le plan d'adressage complet figure en section 3.3.

### 7.1.2 Principes méthodologiques

1. **Mêmes scénarios, mêmes commandes dans les deux états.** Seules les adresses (variables d'un fichier de configuration) et la configuration du pare-feu changent ; les scripts d'essai sont identiques.
2. **Une horloge commune.** OPNsense est l'unique source de temps (NTP) ; toutes les machines sont synchronisées avant chaque campagne. Cette condition est indispensable au calcul du MTTD et du MTTR, qui soustraient des instants relevés sur des machines différentes.
3. **Répétitions.** Chaque scénario nominal est répété 30 fois, afin que le nombre de vrais négatifs rende le taux de faux positifs significatif ; chaque attaque est répétée 5 fois, afin de moyenner les délais et de repérer les détections intermittentes. Ces valeurs sont des choix de départ, ajustables selon la stabilité des mesures.
4. **Remise à zéro entre essais.** En état B, une source détectée est placée en quarantaine ; sans remise à zéro, les essais suivants seraient bloqués avant d'être évalués. La quarantaine est donc levée avant chaque essai d'attaque, et une pause laisse retomber les compteurs des seuils de détection.
5. **Ordre d'exécution.** Les scénarios nominaux sont exécutés d'abord, puis les attaques, puis les pannes, afin qu'une quarantaine consécutive à une attaque ne perturbe pas le trafic légitime.
6. **Confinement.** Toutes les attaques sont lancées uniquement dans le laboratoire isolé.

Tableau 1 – Conditions de test.

| Paramètre | Valeur |
|---|---|
| Hyperviseur | À COMPLÉTER |
| Ressources par machine virtuelle (vCPU, mémoire) | À COMPLÉTER |
| Versions : OPNsense, Suricata, nmap, hping3, hydra | À COMPLÉTER |
| Source de temps | OPNsense (NTP) |
| Format des horodatages | ISO 8601, fuseau horaire, millisecondes |
| Répétitions : nominaux / attaques | 30 / 5 |
| Isolation | laboratoire isolé, sans accès extérieur |

### 7.1.3 Vérité terrain et preuves

Chaque essai produit une ligne dans un fichier de vérité terrain (`verite_terrain.csv`) : instants de début et de fin, adresses source et destination, port, identifiant de scénario, nature (légitime ou malveillante), état (A ou B), numéro d'essai et code de retour. C'est à partir de ce fichier que le moteur d'évaluation (section 5) classe chaque événement en vrai ou faux positif, vrai ou faux négatif.

Les captures réseau sont réalisées à chaque interface d'OPNsense (points de capture C1 à C5 : WAN, DMZ, Employés, Serveurs, Administration). Elles sont nommées selon la convention `<état>_<scénario>_<essai>_<point>.pcap` (par exemple `B_a1_03_C2.pcap`) et protégées par une empreinte SHA-256 consignée dans un registre des essais. Comparer la capture WAN (ce que l'attaquant envoie) à la capture du segment visé (ce qui en sort réellement) permet de démontrer ce qui a été bloqué.

## 7.2 Scénarios nominaux

Les scénarios nominaux reproduisent l'usage normal du réseau. Ils remplissent un double rôle : vérifier que la défense **ne perturbe pas le trafic légitime** (disponibilité) et **fournir les vrais négatifs** sans lesquels le taux de faux positifs ne peut pas être calculé. Une défense qui bloquerait tout détecterait toutes les attaques mais serait inutilisable ; c'est précisément ce que ces tests écartent.

Tableau 2 – Scénarios nominaux.

| ID | Scénario | Source → destination | État A attendu | État B attendu | Preuve | Observé |
|---|---|---|---|---|---|---|
| N1 | Consultation du site public | Client externe → serveur web (80, 443) | Autorisé | Autorisé, inspecté, aucune alerte | Capture C2, `eve.json` | À COMPLÉTER |
| N2 | Le site interroge la base | Serveur web → base (3306) | Autorisé | Autorisé (une machine, un port) | Capture C4 | À COMPLÉTER |
| N3 | DNS et NTP | PC employé 1 → pare-feu (53, 123) | Autorisé | Autorisé | Capture C3 | À COMPLÉTER |
| N4 | Administration par WireGuard | Admin distant → serveurs (22) | Sans objet | Autorisé ; tout autre flux du tunnel est signalé | `wg show`, capture | À COMPLÉTER |
| N5 | Poste employé 2 → poste employé 1 | Même segment | Possible | Possible (limite connue, hors pare-feu) | Capture C3 | À COMPLÉTER |
| N6 | La base n'initie aucune connexion | Base → extérieur | Non contrôlé | Refusé, alerte | Journal du pare-feu | À COMPLÉTER |
| N7 | Administration locale | Poste admin → serveurs (22) | Autorisé | Autorisé | Capture C5 | À COMPLÉTER |

Le scénario N5 est volontairement conservé : les deux postes employés partageant un segment, leur communication ne traverse pas le pare-feu. Cette limite de l'architecture est assumée et discutée en section 9.

## 7.3 Activité malveillante contrôlée

### 7.3.1 Modèle de menace

Deux positions d'attaquant sont simulées : un **attaquant externe** (sur le WAN), qui cible le serveur web exposé, et un **poste employé compromis** (le poste employé 2), qui tente de rebondir vers les serveurs et le poste d'administration. Cette seconde position illustre la principale faiblesse du modèle périmétrique : une fois à l'intérieur du LAN, rien ne filtre les communications latérales.

### 7.3.2 Scénarios

Tableau 3 – Scénarios d'attaque.

| ID | Attaque | Outil | Paramètres par défaut | MITRE ATT&CK | État A attendu | État B attendu | Observé |
|---|---|---|---|---|---|---|---|
| A1 | Balayage de ports (SYN, NULL, Xmas) | nmap | ports 1 à 1000 (SYN), 1 à 100 (NULL, Xmas) | T1595.001, T1046 | Seuls 80 et 443 répondent | Suppression du flux puis quarantaine | À COMPLÉTER |
| A2 | Inondation SYN (adresse usurpée ou non) | hping3 | 1 000 paquets/s pendant 5 s | T1498.001 | Service dégradé | Alerte sans quarantaine automatique | À COMPLÉTER |
| A3 | Tunnel DNS | dig (simulation) | 60 requêtes à noms longs aléatoires | T1071.004 | Non détecté | Alerte (règle DNS et assistant IA) | À COMPLÉTER |
| A4 | Mouvement latéral | nc, ssh | accès à la base (3306, 22) et au poste admin (22) | T1021.004 | Accès réussi, sans trace | Refusé, alerte dès le premier SYN, quarantaine | À COMPLÉTER |
| A5 | Force brute SSH | hydra | liste de 10 mots de passe factices | T1110 | Bloqué | Bloqué, alerte, quarantaine | À COMPLÉTER |
| A6 | Attaques web : injection SQL, traversée de répertoire, force brute du formulaire | curl | 1 requête chacune ; 12 POST sur la page de connexion | T1190, T1110 | Non détecté | Suppression ou alerte, puis quarantaine | À COMPLÉTER |

Les paramètres du tableau sont ceux des scripts d'essai ; ils sont calibrés pour franchir les seuils de détection définis en section 5 (par exemple vingt SYN en cinq secondes pour A1, cinq tentatives en soixante secondes pour A5) sans saturer le laboratoire.

Exemple, A1 : l'attaquant exécute `nmap -sS` contre le serveur web. En état B, la signature de détection de balayage doit supprimer le flux dès que le seuil est atteint ; le script de réponse place alors l'adresse source dans l'alias de quarantaine, de sorte qu'un nouveau paquet, même vers un port autorisé, soit refusé par la règle flottante. En état A, le pare-feu périmétrique ne laisse passer que les ports 80 et 443, mais n'émet aucune alerte et ne bloque pas la source.

### 7.3.3 Correspondance avec MITRE ATT&CK

Chaque scénario est rattaché à une technique du référentiel MITRE ATT&CK (Tableau 3), ce qui fournit un vocabulaire commun pour décrire les attaques et permet à l'assistant d'investigation (section 5) de comparer son diagnostic à une référence.

## 7.4 Scénarios de panne et de dégradation

Une défense doit se dégrader sans s'effondrer. Trois essais vérifient que la perte d'un composant de détection n'entraîne pas la perte du filtrage.

Tableau 4 – Scénarios de panne et de charge.

| ID | Perturbation | Comportement attendu (état B) | Preuve | Observé |
|---|---|---|---|---|
| F1 | Arrêt de Suricata pendant un balayage | Filtrage maintenu, site public joignable, panne détectée en moins de 30 s (absence d'événements de statistiques) | Journaux, mesure du délai | À COMPLÉTER |
| F2 | Inondation SYN et navigation légitime simultanées | Site disponible, latence mesurée | Taux d'échec et latence moyenne | À COMPLÉTER |
| F3 | Arrêt du script de réponse pendant un balayage | Suppression par Suricata maintenue, relance automatique et réapplication des quarantaines | Journaux du script | À COMPLÉTER |

# 8 Résultats et discussion

## 8.2 Comparaison des états A et B

La comparaison porte sur quatre dimensions : les flux autorisés ou refusés, la détection, le blocage et la traçabilité. Pour chaque scénario, le résultat observé en état A est confronté à celui de l'état B, puis l'écart est expliqué par le mécanisme technique qui en est la cause.

Tableau 5 – Comparaison des états A et B (à renseigner après la campagne).

| Scénario | Dimension | État A (observé) | État B (observé) | Mécanisme expliquant l'écart |
|---|---|---|---|---|
| A4 mouvement latéral | Flux, trace | À COMPLÉTER | À COMPLÉTER | Hypothèse : la segmentation impose le passage par le pare-feu, qui refuse et journalise |
| A1 balayage | Détection, blocage | À COMPLÉTER | À COMPLÉTER | Hypothèse : inspection en ligne par Suricata et quarantaine automatique |
| A6 attaques web | Détection | À COMPLÉTER | À COMPLÉTER | Hypothèse : inspection applicative par Suricata, absente en état A |
| A3 tunnel DNS | Détection | À COMPLÉTER | À COMPLÉTER | Hypothèse : règle dédiée et assistant IA |
| N5 poste 2 → poste 1 | Flux | À COMPLÉTER | À COMPLÉTER | Même segment : la communication reste hors pare-feu dans les deux états |

La discussion devra signaler honnêtement les cas où l'état B n'apporte pas d'amélioration (N5), ceux où l'amélioration se paie en latence ou en charge (section 8.3, rédigée avec P7), et tout écart par rapport aux résultats attendus.

## Contribution à la section 8.1 (avec P7)

P6 fournit les scénarios exécutés et la vérité terrain ; P7 en déduit les indicateurs. Il faudra distinguer clairement les **valeurs mesurées** des **objectifs** (détection supérieure à 95 %, faux positifs inférieurs à 2 %, MTTD inférieur à 2 s, MTTR inférieur à 5 s).

# 9 Limites et menaces à la validité (contribution P6)

- **Représentativité du trafic légitime.** Le trafic nominal est généré par des scripts ; il est plus régulier qu'un trafic réel, ce qui peut sous-estimer le taux de faux positifs.
- **Nombre d'essais.** Cinq répétitions par attaque limitent la précision des moyennes de MTTD et de MTTR.
- **Dépendance aux horloges.** Un décalage entre machines fausse directement les délais mesurés ; la synchronisation NTP est vérifiée mais non parfaite.
- **Attaques simulées.** Le tunnel DNS est reproduit par un générateur de requêtes et non par un outil d'exfiltration dédié ; les attaques web ciblent une application minimale.
- **Couverture des signatures.** Les résultats ne valent que pour les signatures chargées ; une attaque absente du catalogue n'est pas évaluée.
- **Attaquant unique.** Une seule machine attaquante est utilisée ; le comportement face à plusieurs sources simultanées n'est pas évalué.
- **Limite architecturale connue.** Les deux postes employés partagent un segment : l'isolation de ports ou un segment par poste permettrait de lever cette limite.

# Références (P6)

1. MITRE, *MITRE ATT&CK Knowledge Base*, <https://attack.mitre.org/>.
2. S. Rose, O. Borchert, S. Mitchell et S. Connelly, *Zero Trust Architecture*, NIST Special Publication 800-207, 2020.
3. Open Information Security Foundation, *Suricata User Guide*, <https://docs.suricata.io/>.
4. Deciso B.V., *OPNsense Documentation*, <https://docs.opnsense.org/>.
5. G. Lyon, *Nmap Network Scanning*, Nmap Project, <https://nmap.org/book/>.
