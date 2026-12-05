# Guide pour la personne qui lance les tests

Tout reste dans le laboratoire isolé. Les scripts se lancent DANS les VM, pas sur le PC hôte.

## 1. Préparation (une fois, dans chaque VM concernée)
```
unzip P6-livrables.zip && cd P6-livrables/scenarios
chmod +x *.sh */*.sh
sed -i 's/\r$//' *.sh */*.sh
sudo apt install nmap hping3 hydra curl dnsutils netcat-openbsd ntpdate
```
Test rapide : `VERITE=/tmp/test.csv ./run_scenario.sh TEST legitime 1.1.1.1 2.2.2.2 80 true && cat /tmp/test.csv`
(tu dois voir une ligne avec une date du type 2026-12-03T14:00:01.201+01:00).

## 2. Avant la campagne
- Horloges synchronisées entre les VM (`date +%Y-%m-%dT%H:%M:%S.%3N%:z`).
- Suricata actif, quarantaine vide, personne d'autre sur le lab.

## 3. Une commande par VM (état B ; mettre ETAT=A pour l'état A)

Phase 1, nominaux (n'importe quel ordre) :

| Dans la VM | Commande |
|---|---|
| Client externe (tunnel WireGuard actif) | `ETAT=B ./campagne.sh client_externe nominal` |
| Serveur web | `ETAT=B ./campagne.sh serveur_web nominal` |
| PC employé 1 | `ETAT=B ./campagne.sh pc1 nominal` |
| PC employé 2 | `ETAT=B ./campagne.sh pc2 nominal` |
| Base de données | `ETAT=B ./campagne.sh bd nominal` |
| Poste admin | `ETAT=B ./campagne.sh poste_admin nominal` |

Phase 2, attaques (en root, APRÈS la phase 1). Définir d'abord la commande de levée de quarantaine donnée par P5 :

| Dans la VM | Commande |
|---|---|
| Attaquant | `sudo env ETAT=B AVANT_ESSAI="<commande de P5>" ./campagne.sh attaquant attaques` |
| PC employé 2 | `ETAT=B AVANT_ESSAI="<commande de P5>" ./campagne.sh pc2 attaques` |

Phase 3, pannes : F1 et F3 sont guidés (`pannes/f1_panne_suricata.sh`, `pannes/f3_arret_reponse.sh`) ; F2 se lance en même temps sur l'Attaquant (`./pannes/f2_charge.sh attaque`) et le Client externe (`./pannes/f2_charge.sh client`). Voir `catalogue-scenarios.md`.

Pour voir ce qui sera lancé sans rien exécuter : ajouter `--dry` à la fin de la commande (ex. `ETAT=B ./campagne.sh serveur_web nominal --dry`). `ETAT` est obligatoire ; avec sudo, toujours écrire `sudo env ETAT=B ...` (sudo supprime sinon les variables).

## 4. À renvoyer
- Les fichiers `verite_<role>.csv` de chaque VM (dossier `scenarios/`).
- Des captures d'écran du terminal, les logs (eve.json, pare-feu, quarantaine), les pcap.
- Toute anomalie : essai raté, VM redémarrée, horloge décalée.
