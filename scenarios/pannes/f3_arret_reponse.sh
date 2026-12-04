#!/usr/bin/env bash
# F3 – Arrêt du script de réponse pendant un balayage (script GUIDÉ).
# Lancer depuis : Attaquant, en root.
# Attendu B : le drop de Suricata continue, le script est relancé automatiquement
#             et réapplique les quarantaines enregistrées.
# L'arrêt/relance du service (rc.d reponse_auto, daemon -r) dépend de P5 : à confirmer avec lui.
source "$(dirname "$0")/../config.sh"
avertissement
[ "$(id -u)" -eq 0 ] || { echo "Lancer en root (sudo)." >&2; exit 2; }
read -r -p "1) Arrête le script reponse_auto sur OPNsense (voir P5), puis Entrée... " _
nmap -sS -p 1-1000 -T4 "$WEB"
echo "2) Vérifie dans eve.json que les drops ont bien eu lieu (Suricata seul)."
read -r -p "3) Vérifie la relance automatique du script et la réapplication des quarantaines, puis Entrée... " _
