#!/bin/sh
# Projet 6 – Zero Trust · P4 (avec P7) · coût de l'inspection : latence et débit
#
# À lancer sur le CLIENT EXTERNE (192.168.100.20) vers le serveur web, une fois
# avec l'IPS désactivé (phase 1 de P7) puis une fois activé (phase 2), dans les
# mêmes conditions. ΔRTT = médiane(ips-on) − médiane(ips-off), cible < 10 ms.
#
#   sh mesure_perf.sh <etat A|B> <condition ips-off|ips-on|ips-on-attaque> [N] [cible]
#   ex. sh mesure_perf.sh B ips-off 200
#
# Produit (append) : resultats/performance/perf_<etat>.csv
#   horodatage;etat;condition;essai;mesure;valeur;unite
# Mesures : rtt_icmp (ping), tcp_connect (poignée de main TCP = 1 RTT, curl),
#           ttfb (premier octet HTTP), debit (téléchargement de /perf-10M.bin).
# Prérequis : P1 dépose un fichier de 10 Mo /perf-10M.bin sur le serveur web
#   (dd if=/dev/urandom of=/var/www/html/perf-10M.bin bs=1M count=10).
# Aucun port en dehors de 80 n'est utilisé : la matrice des flux n'est pas modifiée.

set -eu
ETAT="${1:?etat A|B}"
COND="${2:?condition ips-off|ips-on|ips-on-attaque}"
N="${3:-200}"
CIBLE="${4:-10.0.10.10}"
RACINE="$(cd "$(dirname "$0")/../.." && pwd)"
SORTIE="${SORTIE:-$RACINE/resultats/performance/perf_${ETAT}.csv}"
mkdir -p "$(dirname "$SORTIE")"
[ -s "$SORTIE" ] || echo "horodatage;etat;condition;essai;mesure;valeur;unite" > "$SORTIE"

ts() { date '+%Y-%m-%dT%H:%M:%S.%3N%:z'; }
ecrire() { echo "$(ts);$ETAT;$COND;$1;$2;$3;$4" >> "$SORTIE"; }

echo "Mesure $ETAT/$COND : $N essais vers $CIBLE -> $SORTIE"

# 1. RTT ICMP (1 paquet / 200 ms)
ping -c "$N" -i 0.2 "$CIBLE" | sed -n 's/.*icmp_seq=\([0-9]*\).*time=\([0-9.]*\) ms.*/\1 \2/p' |
while read -r SEQ RTT; do ecrire "$SEQ" rtt_icmp "$RTT" ms; done

# 2. Poignée de main TCP et TTFB HTTP (une connexion neuve par essai)
i=1
while [ "$i" -le "$N" ]; do
    R=$(curl -s -o /dev/null -w '%{time_connect} %{time_starttransfer}' --max-time 5 "http://$CIBLE/" || echo "NA NA")
    set -- $R
    [ "$1" != "NA" ] && ecrire "$i" tcp_connect "$(awk -v v="$1" 'BEGIN{printf "%.3f", v*1000}')" ms
    [ "$2" != "NA" ] && ecrire "$i" ttfb "$(awk -v v="$2" 'BEGIN{printf "%.3f", v*1000}')" ms
    i=$((i + 1))
    sleep 0.1
done

# 3. Débit : 10 téléchargements de 10 Mo
i=1
while [ "$i" -le 10 ]; do
    V=$(curl -s -o /dev/null -w '%{speed_download}' --max-time 60 "http://$CIBLE/perf-10M.bin" || echo 0)
    ecrire "$i" debit "$(awk -v v="$V" 'BEGIN{printf "%.2f", v*8/1000000}')" Mbit/s
    i=$((i + 1))
done

# Résumé (médianes) pour contrôle immédiat ; le calcul officiel est fait par P7.
for M in rtt_icmp tcp_connect ttfb debit; do
    grep ";$ETAT;$COND;" "$SORTIE" | awk -F';' -v m="$M" '$5==m{print $6}' | sort -n |
    awk -v m="$M" '{a[NR]=$1} END{if(NR){printf "  %-12s n=%-4d médiane=%s\n", m, NR, (NR%2?a[(NR+1)/2]:(a[NR/2]+a[NR/2+1])/2)}}'
done
