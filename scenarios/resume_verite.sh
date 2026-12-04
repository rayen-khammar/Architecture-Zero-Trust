#!/usr/bin/env bash
# resume_verite.sh – compte les essais par scénario, état et type.
# Sert à vérifier qu'il y a assez de trafic légitime (pour le FPR).
VERITE="${1:-./verite_terrain.csv}"
[ -f "$VERITE" ] || { echo "Fichier introuvable : $VERITE"; exit 1; }
echo "scenario etat type nb_essais"
awk -F, 'NR>1 {c[$6" "$8" "$7]++} END{for(k in c) print k, c[k]}' "$VERITE" | sort
echo "---"
awk -F, 'NR>1 {t[$7]++} END{for(k in t) print "total", k, t[k]}' "$VERITE"
