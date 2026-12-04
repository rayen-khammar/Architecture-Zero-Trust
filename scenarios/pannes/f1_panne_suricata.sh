#!/usr/bin/env bash
# F1 – Panne de Suricata pendant un balayage (script GUIDÉ, partie manuelle sur OPNsense).
# Lancer depuis : Attaquant, en root.
# Attendu B : le filtrage continue, le site reste joignable, la panne est détectée en 30 s
#             (absence d'événements "stats" dans eve.json).
# La commande exacte d'arrêt dépend de la configuration de P4 (interface web :
# Services > Intrusion Detection, ou ligne de commande OPNsense). À confirmer avec P4.
source "$(dirname "$0")/../config.sh"
avertissement
[ "$(id -u)" -eq 0 ] || { echo "Lancer en root (sudo)." >&2; exit 2; }
read -r -p "1) Arrête Suricata sur OPNsense, note l'heure, puis appuie sur Entrée... " _
nmap -sS -p 1-1000 -T4 "$WEB"
echo "2) Vérification que le site public reste joignable :"
curl -s -o /dev/null --max-time 5 -w 'HTTP=%{http_code}\n' "http://$WEB/"
echo "3) Vérifie qu'un flux interdit (ex. WAN -> Employés) reste refusé par le pare-feu."
read -r -p "4) Redémarre Suricata, note le délai de détection de la panne (objectif 30 s), puis Entrée... " _
