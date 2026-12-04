#!/usr/bin/env bash
# A6 – Attaques web : injection SQL, traversée de répertoire, force brute du formulaire.
# Lancer depuis : Attaquant.  Outil : curl.
# Usage : ./a6_attaques_web.sh [sqli|traversal|form|all]
# Attendu A : non détecté.
# Attendu B : drop pour sqli et traversal (sid 1000008-09), alerte pour form (sid 1000007), puis quarantaine.
source "$(dirname "$0")/../config.sh"
avertissement
MODE="${1:-all}"

sqli() {
  curl -s -o /dev/null --max-time 5 -w 'sqli HTTP=%{http_code}\n' \
    "http://$WEB/index.php?id=1%27%20OR%20%271%27%3D%271"
}
traversal() {
  curl -s -o /dev/null --max-time 5 --path-as-is -w 'traversal HTTP=%{http_code}\n' \
    "http://$WEB/../../../../etc/passwd"
}
form() {
  for i in $(seq 1 12); do
    curl -s -o /dev/null --max-time 5 -X POST -d "user=admin&pass=essai$i" \
      -w "form $i HTTP=%{http_code}\n" "http://$WEB/login"
  done
}

case "$MODE" in
  sqli) sqli ;;
  traversal) traversal ;;
  form) form ;;
  all) sqli; traversal; form ;;
  *) echo "Mode inconnu : $MODE" >&2; exit 2 ;;
esac
