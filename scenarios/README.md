# Scénarios de validation (P6)

> **Tout ce qui est dans `attaques/` et `pannes/` se lance uniquement dans le laboratoire isolé.**

## 1. Objectif
P6 teste le réseau dans l'état A (périmètre) puis dans l'état B (Zero Trust) avec **les mêmes scénarios**, pour montrer ce que l'état B détecte et bloque en plus. Chaque essai est enregistré dans une **vérité terrain** (`verite_terrain.csv`) : P7 la compare aux alertes de Suricata pour calculer les indicateurs (TPR, FPR, MTTD, MTTR). Trois familles : **N** nominaux (trafic légitime), **A** attaques, **F** pannes et charge. Le détail est dans `catalogue-scenarios.md`.

## 2. Comment les fichiers s'appellent
```
campagne.sh <role>           choisit les scénarios de la VM et leur nombre d'essais
   └─ run_scenario.sh        note l'heure, répète l'essai, écrit le CSV
        └─ nominal|attaques|pannes/xx.sh    la commande réelle du test
             └─ nmap, curl, hping3, hydra, nc, dig...   l'outil qui envoie le trafic
config.sh : adresses IP selon ETAT (A ou B), lu par tous les scripts
```
Les fichiers doivent rester **dans le même dossier** (`source ./config.sh`).

## 3. Mots à connaître
| Terme | Sens |
|---|---|
| Trafic légitime / malveillant | Trafic normal / attaque, toujours connu car c'est nous qui le lançons |
| TP, FN | Attaque lancée : alerte (TP) ou aucune alerte (FN) |
| FP, TN | Trafic légitime : alerte à tort (FP) ou aucune alerte (TN) |
| TPR = TP/(TP+FN), FPR = FP/(FP+TN) | Part d'attaques détectées, part de fausses alertes |
| MTTD, MTTR | Délai moyen attaque → alerte, alerte → blocage |
| Vérité terrain | Liste horodatée de ce qui a vraiment été lancé |
| Quarantaine | Source détectée, isolée par OPNsense (alias QUARANTAINE) |
| État A / B | Réseau périmétrique / réseau segmenté Zero Trust |

## 4. Prérequis (dans chaque VM concernée)
```
sudo apt install nmap hping3 hydra curl dnsutils netcat-openbsd ntpdate
chmod +x *.sh */*.sh
```
Les attaques `nmap -sS` et `hping3` exigent root. Horloges synchronisées entre VM, Suricata actif (état B), quarantaine vide. Les scripts utilisent `date` GNU : VM Linux uniquement (pas OPNsense).

## 5. Tester en local (sans le labo)
| Étape | Commande | Résultat attendu |
|---|---|---|
| Syntaxe | `for f in *.sh */*.sh; do bash -n "$f" && echo "OK $f"; done` | `OK` pour chaque script |
| Wrapper | `VERITE=/tmp/t.csv ./run_scenario.sh TEST legitime a b 1 true; cat /tmp/t.csv` | 1 en-tête (10 colonnes) + 1 ligne datée `2026-..T..:..:...ms+hh:mm` |
| Outil manquant | `VERITE=/tmp/t2.csv ./run_scenario.sh TEST legitime a b 1 inexistant; echo $?` | message d'erreur, `3`, aucune ligne |
| ETAT obligatoire | `./campagne.sh serveur_web nominal` | refus, code 1 |
| Aperçu | `ETAT=B ./campagne.sh attaquant tout --dry` | liste des commandes, rien n'est lancé |

## 6. Tester dans le labo
Ordre : **nominaux, puis attaques, puis pannes**. Chaque commande se lance **dans la VM indiquée**, pas sur le PC hôte (`ETAT=A` pour l'état A).

| VM | Phase nominale | Phase attaques (root) |
|---|---|---|
| Client externe | `ETAT=B ./campagne.sh client_externe nominal` | – |
| Serveur web | `ETAT=B ./campagne.sh serveur_web nominal` | – |
| PC employé 1 | `ETAT=B ./campagne.sh pc1 nominal` | – |
| PC employé 2 | `ETAT=B ./campagne.sh pc2 nominal` | `ETAT=B AVANT_ESSAI="..." ./campagne.sh pc2 attaques` |
| Base de données | `ETAT=B ./campagne.sh bd nominal` | – |
| Poste admin | `ETAT=B ./campagne.sh poste_admin nominal` | – |
| Attaquant | – | `sudo env ETAT=B AVANT_ESSAI="..." ./campagne.sh attaquant attaques` |

Résultats attendus par scénario : colonnes « Attendu A » et « Attendu B » du catalogue. Pannes : `pannes/f1_panne_suricata.sh`, `f3_arret_reponse.sh` (guidés) et `f2_charge.sh attaque|client` (deux machines en même temps).

## 7. Répétitions et quarantaine
En état B, une source détectée est mise en quarantaine : l'essai suivant serait bloqué avant d'être évalué, et P7 le compterait à tort comme attaque manquée. `AVANT_ESSAI` exécute une commande avant chaque essai (levée de quarantaine, **commande à demander à P5**) ; `PAUSE` laisse retomber les compteurs de seuil de Suricata. Sans `AVANT_ESSAI`, `campagne.sh` affiche un avertissement.

## 8. Lire et renvoyer les résultats
Colonnes de `verite_<role>.csv` : voir `docs/06-validation/protocole.md`, section 6 bis. Fusion des fichiers de plusieurs VM et contrôle :
```
(head -1 verite_attaquant.csv; tail -q -n +2 verite_*.csv | sort) > verite_terrain.csv
./resume_verite.sh verite_terrain.csv
```
À renvoyer à P6 : les CSV de chaque VM, les captures d'écran du terminal, les logs (`eve.json`, pare-feu, quarantaine), les `.pcap` (Drive, jamais dans Git), et toute anomalie (essai raté, VM redémarrée, horloge décalée).

## 9. Dépannage
| Erreur | Cause | Solution |
|---|---|---|
| `bad interpreter: /usr/bin/env^M` | Fins de ligne Windows | `sed -i 's/\r$//' *.sh */*.sh` |
| `Permission denied` | Pas de droit d'exécution | `chmod +x *.sh */*.sh` |
| `command not found` (code 3) | Outil non installé | installer le paquet (section 4) |
| `ETAT non défini` | Variable perdue (sudo) | `sudo env ETAT=B ./campagne.sh ...` |
| `Lancer en root` | nmap -sS ou hping3 sans root | `sudo env ETAT=B ...` |
| Essais 2 à 5 d'une attaque sans alerte | Quarantaine de l'essai 1 | définir `AVANT_ESSAI` (commande de P5) |
| MTTD négatif ou absurde | Horloges décalées | resynchroniser (NTP OPNsense) |
| `nc`/`hping3` absents | Paquets manquants | `sudo apt install netcat-openbsd hping3` |
