#!/usr/bin/env bash
# N1 – Le client externe consulte le site public (80/443).
# Lancer depuis : Client externe (192.168.100.20)
# Attendu A : autorisé.  Attendu B : autorisé, inspecté, aucune alerte.
source "$(dirname "$0")/../config.sh"
h=$(curl -s -o /dev/null --max-time 5 -w '%{http_code}' "http://$WEB/")
s=$(curl -sk -o /dev/null --max-time 5 -w '%{http_code}' "https://$WEB/")
echo "HTTP=$h HTTPS=$s"
[[ "$h" =~ ^[23] ]] && [[ "$s" =~ ^[23] ]]
