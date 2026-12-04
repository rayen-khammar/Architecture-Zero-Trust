#!/bin/sh
# Projet 6 – Zero Trust · P4 · contrôle de la configuration Suricata sur OPNsense
#
# À lancer sur OPNsense (shell root) après chaque « Apply » de l'IDS, et avant
# chaque essai de la campagne P6. Ne modifie rien.
#
#   sh verifier_config_opnsense.sh [B|A] [--test]
#     B|A     état attendu (interfaces et variables), défaut B
#     --test  lance aussi `suricata -T` (test complet de la config et des règles)
#
# Sortie : une ligne OK / ECHEC / AVERT par contrôle ; code 0 si aucun ECHEC.
# Les noms d'interfaces sont lus dans la config ; adapter IFACES_* si besoin.

ETAT="${1:-B}"
TEST_COMPLET="${2:-}"
YAML=/usr/local/etc/suricata/suricata.yaml
LOGDIR=/var/log/suricata
EVE="$LOGDIR/eve.json"
OUTILS="$(dirname "$0")"
ECHECS=0
# config effective (suricata.yaml + include conf.d/*.yaml) aplatie en « cle = valeur »
DUMP=$(mktemp)
suricata --dump-config -c "$YAML" >"$DUMP" 2>/dev/null || cp "$YAML" "$DUMP"
trap 'rm -f "$DUMP"' EXIT

ok()     { echo "OK     $*"; }
echec()  { echo "ECHEC  $*"; ECHECS=$((ECHECS + 1)); }
avert()  { echo "AVERT  $*"; }

echo "== Suricata – état $ETAT – $(date '+%Y-%m-%dT%H:%M:%S%z') =="

# 1. Processus et mode (netmap = IPS, pcap = IDS)
PID=$(pgrep -o suricata)
if [ -z "$PID" ]; then
    echec "Suricata ne tourne pas (configctl ids status)"
else
    ok "Suricata actif (pid $PID)"
    CMD=$(ps -o command= -p "$PID")
    case "$CMD" in
        *netmap*) ok "mode IPS (netmap)" ;;
        *pcap*)   avert "mode IDS (pcap) : repli actif ? voir suricata/config/ips-netmap.md §4" ;;
        *)        avert "mode non déterminé : $CMD" ;;
    esac
fi

# 2. Déchargement matériel désactivé sur les interfaces inspectées
IFACES=$(awk '/^ *- interface:/{print $3}' "$YAML" 2>/dev/null | sed 's/\^$//' | grep -vx default | sort -u)
[ -z "$IFACES" ] && avert "aucune interface lue dans $YAML (format inattendu)"
for IF in $IFACES; do
    OPTS=$(ifconfig "$IF" 2>/dev/null | sed -n 's/.*options=[0-9a-f]*<\(.*\)>.*/\1/p' | head -1)
    BAD=$(echo "$OPTS" | tr ',' '\n' | grep -E '^(TSO4|TSO6|LRO|TXCSUM|RXCSUM|TXCSUM_IPV6|RXCSUM_IPV6)$' | tr '\n' ' ')
    if [ -n "$BAD" ]; then
        echec "$IF : déchargement encore actif ($BAD) -> Interfaces > Settings, puis reboot"
    else
        ok "$IF : CRC/TSO/LRO désactivés"
    fi
done

# 3. Nombre d'interfaces inspectées
NB=$(echo "$IFACES" | grep -c .)
if [ "$ETAT" = "B" ]; then ATTENDU=6; else ATTENDU=3; fi
# wg0 n'existe que si le tunnel WireGuard de P3 est configuré
if [ "$ETAT" = "B" ] && ! ifconfig wg0 >/dev/null 2>&1; then
    ATTENDU=5; avert "wg0 absent (WireGuard non configuré) : 5 interfaces attendues au lieu de 6"
fi
if [ "$NB" -ge "$ATTENDU" ]; then
    ok "$NB interface(s) inspectée(s) (attendu $ATTENDU en état $ETAT) : $(echo $IFACES)"
else
    echec "$NB interface(s) inspectée(s), attendu $ATTENDU : $(echo $IFACES)"
fi

# 4. Sortie eve.json conforme au contrat
if grep -q '^outputs\.0\.eve-log' "$DUMP"; then
    # format --dump-config : outputs.0.eve-log.types.N = flow
    grep -Eq '^outputs\.0\.eve-log\.community-id = (true|yes)' "$DUMP" && ok "community-id activé" \
        || echec "community-id absent (demande P8) -> installer_p4.sh config $ETAT --eve"
    for T in alert flow tls stats; do
        grep -Eq "^outputs\.0\.eve-log\.types\.[0-9]+ = $T\$" "$DUMP" && ok "eve type $T" || echec "eve type $T absent"
    done
    grep -Eq 'ja3-fingerprints = (yes|true)' "$DUMP" && ok "JA3 activé" || avert "JA3 non activé explicitement"
else
    grep -Eq 'community-id: *(true|yes)' "$YAML" && ok "community-id activé" \
        || echec "community-id absent de $YAML (demande P8) -> installer_p4.sh config $ETAT --eve"
    for T in alert flow tls stats; do
        grep -Eq "^ *- *$T(:|\$)" "$YAML" && ok "eve type $T" || echec "eve type $T absent"
    done
    grep -Eq 'ja3-fingerprints: *(yes|true)' "$YAML" && ok "JA3 activé" || avert "JA3 non activé explicitement"
fi

# 5. Variables d'adresses de l'état
case "$ETAT" in
    B) VARS="EMP_NET=10.0.21.0/24 SRV_NET=10.0.22.0/24 SQL_SERVERS=10.0.22.50" ;;
    A) VARS="SQL_SERVERS=10.0.20.50 LAN_NET=10.0.20.0/24" ;;
esac
for V in $VARS; do
    N=${V%%=*}; VAL=${V#*=}
    grep -Eq "(^vars\.address-groups\.$N = $VAL\$|$N: *\"$VAL\")" "$DUMP" \
        && ok "variable $N = $VAL" || echec "variable $N absente (vars-etat-$ETAT.yaml chargé ?)"
done

# 6. Règles chargées
if [ -f "$LOGDIR/suricata.log" ]; then
    LIGNE=$(grep -E 'rules successfully loaded|signatures processed' "$LOGDIR/suricata.log" | tail -1)
    [ -n "$LIGNE" ] && ok "règles : ${LIGNE##*>}" || avert "compte de règles introuvable dans suricata.log"
    if grep -E 'failed|Error' "$LOGDIR/suricata.log" | grep -qiE 'rule|signature|variable'; then
        echec "erreurs de règles/variables dans suricata.log :"
        grep -E 'failed|Error' "$LOGDIR/suricata.log" | grep -iE 'rule|signature|variable' | tail -5
    fi
fi

# 7. Santé (stats < 30 s) et contrat sur les dernières lignes
if [ -f "$EVE" ] && command -v python3 >/dev/null; then
    python3 "$OUTILS/surveiller_suricata.py" --once --eve "$EVE" >/dev/null \
        && ok "événement stats récent (< 30 s)" || echec "aucun stats depuis > 30 s"
    TMP=$(mktemp)
    tail -n 5000 "$EVE" > "$TMP"
    python3 "$OUTILS/valider_eve.py" "$TMP" >/dev/null \
        && ok "5000 dernières lignes conformes au contrat eve.json" \
        || echec "violations du contrat : python3 $OUTILS/valider_eve.py $EVE"
    rm -f "$TMP"
else
    avert "eve.json ou python3 absent : contrôles 7 sautés"
fi

# 8. Test complet optionnel
if [ "$TEST_COMPLET" = "--test" ]; then
    if suricata -T -c "$YAML" >/tmp/suricata-T.log 2>&1; then
        ok "suricata -T : configuration et règles valides"
    else
        echec "suricata -T : voir /tmp/suricata-T.log"
    fi
fi

echo "== $ECHECS échec(s) =="
[ "$ECHECS" -eq 0 ]
