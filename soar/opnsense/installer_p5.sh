#!/bin/sh
# Projet 6 - Zero Trust - P5 : installe la reponse automatique sur OPNsense 26.x (root).
#
#   sh installer_p5.sh tout       prerequis (alias, regles 0a/0b, utilisateur API) + script + service
#   sh installer_p5.sh service    seulement copie du script et (re)demarrage du service
#   sh installer_p5.sh verifier   controles (alias, regles pf, API, service)
#   sh installer_p5.sh annuler    retire tout (service, script, alias, regles, utilisateur)
#
# Les fichiers attendus sont a plat a cote de ce script : reponse_auto.py, reponse_auto (rc.d),
# configurer_p5.php, et facultativement config.json.
set -e
ICI=$(cd "$(dirname "$0")" && pwd)
DEST=/usr/local/opnsense/scripts/reponse_auto
CONF=/usr/local/etc/reponse_auto
ok()   { echo "OK    $*"; }
echec(){ echo "ECHEC $*"; ECHECS=$((ECHECS+1)); }

prerequis() {
    php "$ICI/configurer_p5.php"
    configctl filter refresh_aliases >/dev/null
    configctl filter reload >/dev/null
    configctl auth sync user reponse-auto >/dev/null 2>&1 || true
}

service_p5() {
    mkdir -p "$DEST" "$CONF"
    install -m 700 "$ICI/reponse_auto.py" "$DEST/reponse_auto.py"
    install -m 555 "$ICI/reponse_auto" /usr/local/etc/rc.d/reponse_auto
    [ -f "$ICI/config.json" ] && install -m 600 "$ICI/config.json" "$CONF/config.json"
    echo 'reponse_auto_enable="YES"' > /etc/rc.conf.d/reponse_auto
    # OPNsense ne lance pas tous les rc.d au demarrage : crochet syshook en plus
    mkdir -p /usr/local/etc/rc.syshook.d/start
    printf '#!/bin/sh\n/usr/local/etc/rc.d/reponse_auto start\n' > /usr/local/etc/rc.syshook.d/start/90-reponse_auto
    chmod 755 /usr/local/etc/rc.syshook.d/start/90-reponse_auto
    service reponse_auto restart
}

verifier() {
    ECHECS=0
    pfctl -t QUARANTAINE -T show >/dev/null 2>&1 && ok "table pf QUARANTAINE" || echec "table pf QUARANTAINE absente"
    n=$(pfctl -sr 2>/dev/null | grep -c '<QUARANTAINE>' || true)
    [ "$n" -ge 2 ] && ok "$n regles pf referencent <QUARANTAINE>" || echec "regles 0a/0b absentes de pf ($n)"
    # avant 0a/0b, seules les regles systeme sont tolerees (ICMPv6, anti-verrouillage vers le pare-feu)
    avant=$(pfctl -sr | grep -E '^(block|pass)' | sed '/QUARANTAINE/,$d' | grep '^pass.* quick ' \
            | grep -v 'ipv6-icmp' | grep -vc 'to (self)' || true)
    [ "$avant" -eq 0 ] && ok "0a/0b avant toute regle pass quick utilisateur" \
                       || echec "$avant regle(s) pass quick avant QUARANTAINE"
    [ -s $CONF/api.key ] && [ "$(stat -f %Lp $CONF/api.key)" = 600 ] && ok "api.key (600)" || echec "api.key absente ou droits != 600"
    [ -s $CONF/opnsense-ca.pem ] && ok "opnsense-ca.pem" || echec "opnsense-ca.pem absente"
    if /usr/local/bin/python3 - <<'PY'
import sys
sys.path.insert(0, "/usr/local/opnsense/scripts/reponse_auto")
import reponse_auto as ra
ra.charger_config()
print("   API alias_util/list :", ra.api("/firewall/alias_util/list/QUARANTAINE", {}).get("total", "?"), "entree(s)")
PY
    then ok "API joignable avec la cle reponse-auto"; else echec "API injoignable avec la cle reponse-auto"; fi
    service reponse_auto status >/dev/null 2>&1 && ok "service reponse_auto actif" || echec "service reponse_auto arrete"
    tail -n 1 /var/log/reponse_auto/reponse.json 2>/dev/null | sed 's/^/   dernier evenement : /'
    echo "$ECHECS ECHEC(S)"
    [ "$ECHECS" -eq 0 ]
}

case "$1" in
    tout)     prerequis; service_p5; sleep 3; verifier ;;
    service)  service_p5 ;;
    verifier) verifier ;;
    annuler)
        service reponse_auto stop 2>/dev/null || true
        rm -f /usr/local/etc/rc.d/reponse_auto /etc/rc.conf.d/reponse_auto \
              /usr/local/etc/rc.syshook.d/start/90-reponse_auto
        rm -rf "$DEST"
        php "$ICI/configurer_p5.php" annuler
        configctl filter reload >/dev/null ;;
    *) sed -n '2,9p' "$0"; exit 1 ;;
esac
