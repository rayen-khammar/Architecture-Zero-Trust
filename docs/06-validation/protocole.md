# Protocole de validation (P6)

## 1. Objectif
Rejouer chaque scénario du catalogue dans l'état A puis dans l'état B, dans les mêmes conditions, pour comparer ce que la défense détecte et bloque, et à quel coût. P7 calcule les indicateurs à partir de la **vérité terrain** produite ici.

## 2. Conditions de test (à compléter au moment de l'installation)

| Paramètre | Valeur |
|---|---|
| Hyperviseur | à compléter (Proxmox ou GNS3) |
| Machines | 8 VM (voir `lab/inventaire.md`) |
| Version OPNsense / Suricata | à compléter |
| Versions des outils | nmap, hping3, hydra, curl : à relever avec `--version` |
| Source de temps | OPNsense (NTP) pour toutes les machines |
| Format des horodatages | ISO 8601 avec fuseau, millisecondes |
| Répétitions, attaques | 5 par scénario (à confirmer) |
| Répétitions, nominaux | 30 par scénario (pour que le FPR soit significatif) |
| Isolation | laboratoire isolé, aucune sortie vers Internet |

## 3. Avant chaque campagne (checklist)
1. Toutes les VM démarrées, horloges synchronisées (`date` identique à la seconde sur les machines).
2. Suricata actif (état B) : événements `stats` présents dans `eve.json`.
3. Quarantaine vide (aucune IP dans l'alias QUARANTAINE).
4. Captures lancées par P8 aux points C1 à C6.
5. `verite_terrain.csv` de la campagne vide ou nouveau fichier.

## 4. Déroulement
1. **Phase 1, référence** : trafic légitime seul, IPS désactivé (latence de base).
2. **Phase 2, campagne** : défense complète active, scénarios N, A puis F, dans l'état A puis dans l'état B.
3. **Phase 3** : évaluation de l'assistant IA (P7).

Ordre conseillé dans chaque état : N1–N7, puis A1–A6, puis F1–F3.
Les attaques sont lancées **après** les nominaux : une attaque réussie en état B met l'attaquant en quarantaine (30 min pour une source du WAN).

## 5. Répétitions et quarantaine
En état B, après un A1 détecté, l'Attaquant est en quarantaine : l'essai suivant serait bloqué avant d'être évalué. Entre deux essais, il faut **lever la quarantaine** (script de P5, option `--liberer <ip>`) :

```
AVANT_ESSAI="ssh <utilisateur>@<pare-feu> 'commande de levée de P5'" REPS=5 ./run_scenario.sh A1 ...
```

La commande exacte est à demander à P5. Pour A4 (source interne), la levée est manuelle, après analyse.

## 6. Preuves à conserver pour chaque essai
- une ligne dans `verite_terrain.csv` (automatique) ;
- la capture : `<A|B>_<id>_<NN>_<C1..C6>.pcap` (stockée sur le Drive, pas dans Git) ;
- son empreinte SHA-256 (`sha256sum fichier.pcap`), à consigner dans `forensique/empreintes-sha256.csv` (fichier de P8) ;
- la ligne d'alerte `eve.json` et, si quarantaine, la ligne de `reponse.json` ;
- toute anomalie (essai raté, horloge décalée) notée pour le registre des essais.

## 6 bis. Format de `verite_terrain.csv`
Une ligne par essai, produite automatiquement par `run_scenario.sh`. Les six premières colonnes correspondent au format demandé pour le moteur d'évaluation de P7 ; les quatre dernières sont des compléments (à faire confirmer par P7).

| Colonne | Contenu | Exemple |
|---|---|---|
| `horodatage_debut` | Début de l'essai, ISO 8601, fuseau, millisecondes | `2026-12-03T14:00:01.201+01:00` |
| `horodatage_fin` | Fin de l'essai (même format) | `2026-12-03T14:00:09.120+01:00` |
| `ip_src` | Adresse source de l'essai | `192.168.100.10` |
| `ip_dst` | Adresse destination | `10.0.10.10` |
| `port` | Port visé (0 si sans objet) | `443` |
| `scenario` | Identifiant du catalogue | `A1` |
| `type` | `legitime` ou `malveillant` | `malveillant` |
| `etat` | `A` ou `B` | `B` |
| `essai` | Numéro de l'essai pour ce scénario et cet état | `03` |
| `code_retour` | Code de sortie de la commande (non nul = souvent un flux refusé, donc attendu) | `1` |

**Flux principal.** `ip_dst` et `port` décrivent le flux **principal** du scénario ; certains scripts testent plusieurs flux (N3 : DNS 53 et NTP 123 ; N4 et N7 : serveur web et base ; A4 : base 3306 et 22, poste admin 22, ping). La liste complète des flux est au catalogue. Pour apparier une alerte à un essai, P7 doit donc s'appuyer d'abord sur `scenario`, `ip_src` et la fenêtre `[horodatage_debut, horodatage_fin]`, et non exiger l'égalité du port ou de la destination (à faire confirmer par P7).

Règle : si l'outil est introuvable (code 126 ou 127), aucune ligne n'est écrite, car rien n'a été lancé.

## 7. Lancer la campagne

Une seule commande par VM : `campagne.sh` enchaîne tous les scénarios de la machine (30 essais par scénario nominal, 5 par attaque, réglables avec `REPS_N` et `REPS_A`) et écrit `verite_<role>.csv`.

```
# Syntaxe : ETAT=A|B ./campagne.sh <role> [nominal|attaques|tout] [--dry]
ETAT=B ./campagne.sh serveur_web nominal --dry     # voir les commandes sans rien lancer
ETAT=B ./campagne.sh serveur_web nominal           # lancer pour de vrai

# Attaques : en root, avec sudo env (sudo supprime les variables d'environnement)
sudo env ETAT=B AVANT_ESSAI="<commande de levée de quarantaine de P5>" ./campagne.sh attaquant attaques
```

Règles : `ETAT` est **obligatoire** (le script refuse sinon) ; `--dry` est un argument (et non une variable) pour survivre à `sudo` ; la phase `nominal` se lance avant la phase `attaques` sur l'ensemble du lab.
Rôles : `client_externe`, `serveur_web`, `pc1`, `pc2`, `bd`, `poste_admin`, `attaquant`. F1, F3 (guidés) et F2 (deux machines) se lancent depuis `pannes/`.

Pour lancer **un seul scénario** (débogage ou essai ciblé), utiliser directement le wrapper :

```
ETAT=B REPS=5 PAUSE=10 ./run_scenario.sh A1 malveillant 192.168.100.10 10.0.10.10 0 ./attaques/a1_scan_syn.sh syn
```

Un fichier `verite_<role>.csv` est produit **par machine source**. À la fin, les concaténer (un seul en-tête) avant de les donner à P7, puis contrôler avec `./resume_verite.sh` :

```
(head -1 verite_attaquant.csv; tail -q -n +2 verite_*.csv | sort) > verite_terrain.csv
```

Note : un code de retour non nul n'est pas une erreur ; pour une attaque bloquée ou un flux interdit, c'est le comportement attendu. Seuls les codes 126 et 127 (outil introuvable) arrêtent le script, sans écrire de ligne.

## 8. Mini-lab d'entraînement (Windows + VM Ubuntu)
Dans la VM Ubuntu : Apache installé. Depuis un terminal Linux (WSL ou autre VM) :
```
WEB=<ip-de-ta-vm> REPS=5 ./run_scenario.sh N1 legitime 127.0.0.1 <ip-de-ta-vm> 80 ./nominal/n1_web.sh
```
Les scripts d'attaque ne se lancent que contre ta propre VM.
