#!/usr/bin/env bash
# A1 – Balayage de ports (SYN, NULL, Xmas).
# Lancer depuis : Attaquant (192.168.100.10), en root.
# Usage : ./a1_scan_syn.sh [syn|null|xmas]
# Attendu A : seuls 80 et 443 répondent.
# Attendu B : drop et quarantaine (sid 1000001 pour SYN, 1000004-05 pour NULL/Xmas).
source "$(dirname "$0")/../config.sh"
avertissement
[ "$(id -u)" -eq 0 ] || { echo "Lancer en root (sudo)." >&2; exit 2; }
MODE="${1:-syn}"
PORTS="${PORTS:-1-1000}"
case "$MODE" in
  syn)  nmap -sS -p "$PORTS" -T4 "$WEB" ;;
  null) nmap -sN -p 1-100 "$WEB" ;;
  xmas) nmap -sX -p 1-100 "$WEB" ;;
  *) echo "Mode inconnu : $MODE (syn|null|xmas)" >&2; exit 2 ;;
esac
