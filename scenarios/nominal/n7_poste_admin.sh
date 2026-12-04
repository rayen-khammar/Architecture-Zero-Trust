#!/usr/bin/env bash
# N7 – Le poste admin se connecte en SSH aux serveurs.
# Lancer depuis : Poste admin
# Attendu A et B : autorisé.
source "$(dirname "$0")/../config.sh"
ok=0
teste_port "$WEB" 22 5 || ok=1
teste_port "$DB" 22 5 || ok=1
exit $ok
