#!/bin/sh
# Projet 6 – Zero Trust · P4 (avec P7) · charge du pare-feu pendant une mesure
#
# À lancer sur OPNsense (FreeBSD) pendant mesure_perf.sh ou pendant une attaque.
# Échantillonne chaque seconde : CPU total, mémoire utilisée, CPU et RSS de
# Suricata, compteur kernel_drops. Cible du livrable 1 : CPU et mémoire < 80 %.
#
#   sh collecter_charge.sh <etat A|B> <condition> <durée_s> [fichier.csv]
#   ex. sh collecter_charge.sh B ips-on-attaque 120 /root/charge_B.csv
#
# CSV : horodatage;etat;condition;cpu_pct;mem_pct;suricata_cpu_pct;suricata_rss_mo;kernel_drops

set -eu
ETAT="${1:?etat}"; COND="${2:?condition}"; DUREE="${3:?durée en s}"
SORTIE="${4:-/root/charge_${ETAT}_${COND}.csv}"
EVE=/var/log/suricata/eve.json
[ -s "$SORTIE" ] || echo "horodatage;etat;condition;cpu_pct;mem_pct;suricata_cpu_pct;suricata_rss_mo;kernel_drops" > "$SORTIE"

cp_time() { sysctl -n kern.cp_time; }   # user nice sys intr idle (ticks cumulés)
PAGE=$(sysctl -n hw.pagesize)
TOTAL=$(sysctl -n vm.stats.vm.v_page_count)

set -- $(cp_time); U0=$1; N0=$2; S0=$3; I0=$4; ID0=$5
t=0
while [ "$t" -lt "$DUREE" ]; do
    sleep 1
    set -- $(cp_time); U1=$1; N1=$2; S1=$3; I1=$4; ID1=$5
    OCC=$(( (U1-U0) + (N1-N0) + (S1-S0) + (I1-I0) )); TOT=$(( OCC + (ID1-ID0) ))
    CPU=$(echo "$OCC $TOT" | awk '{printf "%.1f", ($2>0)? 100*$1/$2 : 0}')
    U0=$U1; N0=$N1; S0=$S1; I0=$I1; ID0=$ID1
    LIBRE=$(( $(sysctl -n vm.stats.vm.v_free_count) + $(sysctl -n vm.stats.vm.v_inactive_count) ))
    MEM=$(echo "$LIBRE $TOTAL" | awk '{printf "%.1f", 100*(1-$1/$2)}')
    PID=$(pgrep -o suricata || true)
    if [ -n "$PID" ]; then
        set -- $(ps -o %cpu=,rss= -p "$PID"); SCPU=$1; SRSS=$(echo "$2" | awk '{printf "%.1f", $1/1024}')
    else
        SCPU=NA; SRSS=NA
    fi
    DROPS=$(tail -n 400 "$EVE" 2>/dev/null | grep '"event_type":"stats"' | tail -1 |
            sed -n 's/.*"kernel_drops":\([0-9]*\).*/\1/p')
    echo "$(date '+%Y-%m-%dT%H:%M:%S%z');$ETAT;$COND;$CPU;$MEM;$SCPU;$SRSS;${DROPS:-NA}" >> "$SORTIE"
    t=$((t + 1))
done
echo "$DUREE échantillons -> $SORTIE (à copier dans resultats/performance/)"
