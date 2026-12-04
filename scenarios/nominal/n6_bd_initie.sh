#!/usr/bin/env bash
# N6 – La base de données tente d'initier une connexion sortante.
# Lancer depuis : Base de données
# Attendu A : non contrôlé.  Attendu B : refusé (la BD n'initie rien), alerte.
# (Un code de retour non nul est ici le comportement ATTENDU en état B.)
source "$(dirname "$0")/../config.sh"
teste_port "$CLIENT_EXT" 80 3
