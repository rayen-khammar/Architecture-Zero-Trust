#!/usr/bin/env bash
# N3 – DNS (53) et NTP (123) des employés vers le pare-feu.
# Lancer depuis : PC employé 1
# Attendu A et B : autorisé.
# Outils : dig (paquet dnsutils), ntpdate (paquet ntpdate) ou chrony.
source "$(dirname "$0")/../config.sh"
ok=0
dig @"$FW_EMP" example.com +time=3 +tries=1 +short || ok=1
if command -v ntpdate >/dev/null; then
  ntpdate -q "$FW_EMP" || ok=1
else
  echo "ntpdate absent : installe-le (sudo apt install ntpdate) ou vérifie NTP avec chronyc."
  ok=1
fi
exit $ok
