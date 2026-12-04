#!/usr/bin/env bash
# A4 – Mouvement latéral du PC employé 2 vers la BD et le poste admin.
# Lancer depuis : PC employé 2 (poste supposé compromis).
# Attendu A : accès réussi, aucune trace.
# Attendu B : refusé, alerte au premier SYN (sid 1000003, 1000010-11), quarantaine.
source "$(dirname "$0")/../config.sh"
avertissement
teste_port "$DB" 3306 3  && echo "BD:3306 ACCESSIBLE"   || echo "BD:3306 refusé"
teste_port "$DB" 22 3    && echo "BD:22 ACCESSIBLE"     || echo "BD:22 refusé"
teste_port "$ADMIN" 22 3 && echo "ADMIN:22 ACCESSIBLE"  || echo "ADMIN:22 refusé"
ping -c 3 -W 1 "$DB" > /dev/null
# Code de retour : 0 si au moins un accès a réussi (état A), non nul si tout est refusé (état B).
nc -z -w 3 "$DB" 3306 || nc -z -w 3 "$ADMIN" 22
