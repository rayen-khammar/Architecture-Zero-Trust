#!/bin/sh
# Projet 6 – Zero Trust · P4 · installation de la configuration Suricata sur OPNsense
#
# À lancer sur OPNsense (shell root), depuis /root/p4 (archive de empaqueter_p4.sh) :
#
#   sh installer_p4.sh reglages B ips    réglages généraux (= onglet Settings) : 5-6 interfaces, IPS netmap,
#                                        Home networks, syslog, rotation, Hyperscan ; puis Apply
#   sh installer_p4.sh reglages B ids    idem en repli IDS (pcap) ;  « reglages B off » désactive Suricata
#   sh installer_p4.sh regles            ET Open (5 catégories, miroir local si pas d'Internet) + règles
#                                        projet6 : publie, active et télécharge (= onglet Download), sans GUI
#   sh installer_p4.sh config B          variables état B + stats 8 s -> conf.d/projet6.yaml, redémarre, vérifie
#   sh installer_p4.sh config A          idem pour l'état A
#   sh installer_p4.sh config B --eve    idem + sortie eve.json complétée (Community ID, flow, stats, dns)
#   sh installer_p4.sh tout B ips        reglages + regles + config --eve, dans l'ordre
#   sh installer_p4.sh etat              contrôle rapide (config + santé)
#   sh installer_p4.sh annuler           retire conf.d/projet6.yaml, custom.yaml et les jeux projet6, redémarre
#
# OPNsense ≥ 24.x inclut automatiquement /usr/local/etc/suricata/conf.d/*.yaml : la config du
# projet y est écrite (projet6.yaml) et survit aux « Apply ». Sur une version plus ancienne,
# l'installateur retombe sur custom.yaml (à relancer après chaque « Apply »).

set -eu
ICI="$(cd "$(dirname "$0")" && pwd)"
SURI=/usr/local/etc/suricata
YAML="$SURI/suricata.yaml"
TEMPLATE=/usr/local/opnsense/service/templates/OPNsense/IDS/suricata.yaml
META=/usr/local/opnsense/scripts/suricata/metadata/rules
ETAT_FICHIER="$ICI/.etat"
PORT=8000
# Faux positifs ET Open mesurés au test N1 (trafic légitime) : désactivés (voir categories-et-open.md)
#   2002825  ET INFO POSSIBLE Web Crawl using Curl  (le client légitime du labo utilise curl)
SIDS_DESACTIVES="-2002825"
ET_FICHIERS="etmiroir-emerging-scan.rules etmiroir-emerging-dos.rules etmiroir-emerging-web_server.rules etmiroir-emerging-exploit.rules etmiroir-emerging-info.rules"

die() { echo "ERREUR : $*" >&2; exit 1; }
[ "$(id -u)" -eq 0 ] || die "lancer en root"

# Fichier de config du projet : conf.d si le modèle d'OPNsense l'inclut, sinon custom.yaml
if [ -d "$SURI/conf.d" ] && grep -q 'conf.d' "$TEMPLATE" 2>/dev/null; then
    CUSTOM="$SURI/conf.d/projet6.yaml"
else
    CUSTOM="$SURI/custom.yaml"
fi

# Extrait des blocs de premier niveau (ex. "stats app-layer") de eve-log.yaml
extraire() {
    awk -v cles="$1" '
        BEGIN { n = split(cles, k, " "); for (i = 1; i <= n; i++) w[k[i]] = 1 }
        /^%YAML/ || /^---/ { next }
        /^[A-Za-z_-]+:/ { cle = $1; sub(":.*", "", cle); garder = (cle in w) }
        garder' "$ICI/eve-log.yaml"
}

# Bloc outputs: d'OPNsense complété pour le contrat eve.json. Suricata REMPLACE la liste
# outputs entière lors d'un include : on reprend donc celle générée par OPNsense (syslog
# compris) et on y ajoute Community ID, metadata des alertes, flow, stats et dns.
outputs_completes() {
    awk '
        /^outputs:/ { dedans = 1; print; next }
        dedans && /^[A-Za-z_-]+:/ { exit }
        !dedans { next }
        /^  - / { n++ }
        n == 1 && /community-id: *false/ { sub(/false/, "true") }
        n == 1 && /tagged-packets: *yes/ { match($0, /^ */); print substr($0, 1, RLENGTH) "metadata: yes"; sub(/yes/, "no") }
        { print }
        n == 1 && /^        - ssh *$/ {
            print "        - flow"
            print "        - stats:"
            print "            totals: yes"
            print "            threads: no"
            print "            deltas: no"
            print "        - dns"
        }' "$YAML"
}

regenerer() {
    configctl template reload OPNsense/IDS >/dev/null
}

redemarrer() {
    echo "-> redémarrage de Suricata…"
    regenerer
    configctl ids restart >/dev/null 2>&1 || service suricata restart
    i=0
    while [ $i -lt 90 ]; do
        pgrep -q suricata && [ -s /var/log/suricata/eve.json ] \
            && grep -q 'engine started' /var/log/suricata/suricata.log 2>/dev/null && break
        sleep 2; i=$((i + 2))
    done
    sleep 12   # laisser passer au moins un événement stats (toutes les 8 s)
}

cmd_config() {
    E="${1:-}"; EVE="${2:-}"
    case "$E" in A|B) ;; *) die "usage : installer_p4.sh config A|B [--eve]" ;; esac
    [ -f "$ICI/vars-etat-$E.yaml" ] || die "vars-etat-$E.yaml absent de $ICI"
    [ -f "$YAML" ] || die "$YAML absent : lancer d'abord « installer_p4.sh reglages $E ips »"
    if [ "$CUSTOM" = "$SURI/custom.yaml" ] && ! grep -q 'custom.yaml' "$YAML"; then
        echo "ATTENTION : $YAML n'inclut ni conf.d ni custom.yaml sur cette version d'OPNsense."
        echo "            Les variables du projet ne seront PAS chargées -> prévenir P4 (guide, dépannage D3)."
    fi
    if [ -f "$CUSTOM" ] && [ ! -f "$CUSTOM.avant-p4" ] && ! grep -q 'Projet 6' "$CUSTOM"; then
        cp "$CUSTOM" "$CUSTOM.avant-p4"
        echo "-> ancien $(basename "$CUSTOM") sauvegardé dans $CUSTOM.avant-p4"
    fi
    # outputs calculés AVANT d'écrire le fichier (sur le suricata.yaml généré par OPNsense)
    rm -f "$CUSTOM"; regenerer
    {
        cat "$ICI/vars-etat-$E.yaml"
        echo ""
        extraire "stats app-layer"
        if [ "$EVE" = "--eve" ]; then echo ""; outputs_completes; fi
    } > "$CUSTOM.nouveau"
    mv "$CUSTOM.nouveau" "$CUSTOM"
    cp "$CUSTOM" "$ICI/custom.yaml.installe"
    echo "$E" > "$ETAT_FICHIER"
    echo "-> $CUSTOM écrit pour l'état $E${EVE:+ (avec outputs eve complétés)}"
    redemarrer
    sh "$ICI/verifier_config_opnsense.sh" "$E" --test || true
    echo ""
    echo "Lis les lignes ECHEC ci-dessus. 0 échec = étape terminée."
}

cmd_reglages() {
    E="${1:-}"; M="${2:-ips}"
    case "$E" in A|B) ;; *) die "usage : installer_p4.sh reglages A|B ips|ids|off" ;; esac
    php "$ICI/configurer_ids.php" "$E" "$M"
    appliquer
}

# = bouton « Apply » de l'onglet Settings
appliquer() {
    regenerer
    if [ "$(configctl ids status 2>/dev/null | grep -c 'is running')" -gt 0 ]; then
        configctl ids install rules >/dev/null && configctl ids restart >/dev/null || true
    else
        configctl ids install rules >/dev/null && configctl ids start >/dev/null || true
    fi
    sleep 5
    configctl ids status || true
}

servir() {
    mkdir -p "$ICI/www"
    cp "$ICI/rules/p5-local.rules" "$ICI/www/p5-local.rules"
    [ -f "$ICI/etopen-emerging.rules.tar.gz" ] && cp "$ICI/etopen-emerging.rules.tar.gz" "$ICI/www/emerging.rules.tar.gz"
    python3 -m http.server $PORT --bind 127.0.0.1 --directory "$ICI/www" >/tmp/p4-http.log 2>&1 &
    SRV=$!
    trap 'kill $SRV 2>/dev/null || true' EXIT
    sleep 1
}

cmd_regles() {
    [ -f "$ICI/rules/p5-local.rules" ] || die "rules/p5-local.rules absent (refaire l'archive)"
    [ -d "$META" ] || die "$META absent : version d'OPNsense différente, prévenir P4"
    cat > "$META/projet6-local.xml" <<EOF
<?xml version="1.0"?>
<ruleset documentation_url="https://github.com/rayen-khammar/Architecture-Zero-Trust">
    <location url="http://127.0.0.1:$PORT/" prefix="projet6"/>
    <files>
        <file description="Projet 6 - regles locales (SID 1000001-1000999)">p5-local.rules</file>
    </files>
</ruleset>
EOF
    echo "-> $META/projet6-local.xml écrit"
    FICHIERS="p5-local.rules"
    if [ -f "$ICI/etopen-emerging.rules.tar.gz" ]; then
        cp "$ICI/opnsense-et-open-miroir.xml" "$META/projet6-et-miroir.xml"
        FICHIERS="$ET_FICHIERS $FICHIERS"
        echo "-> ET Open : miroir local (etopen-emerging.rules.tar.gz, sans Internet)"
    else
        FICHIERS="emerging-scan.rules emerging-dos.rules emerging-web_server.rules emerging-exploit.rules emerging-info.rules $FICHIERS"
        echo "-> ET Open : téléchargement direct (Internet requis)"
    fi
    E=$(cat "$ETAT_FICHIER" 2>/dev/null || echo B)
    MODE=$(php -r 'require_once("script/load_phalcon.php"); $m=new \OPNsense\IDS\IDS(); echo (string)$m->general->enabled=="1" ? ((string)$m->general->mode=="pcap" ? "ids" : "ips") : "off";')
    php "$ICI/configurer_ids.php" "$E" "$MODE" $FICHIERS $SIDS_DESACTIVES
    servir
    regenerer
    configctl ids update
    kill $SRV 2>/dev/null || true
    trap - EXIT
    if grep -rqs 'sid:1000001;' "$SURI/opnsense.rules/"; then
        echo "OK : les règles du projet sont installées."
    else
        echo "ECHEC : règles introuvables dans $SURI/rules/ (guide, dépannage D4)"
        exit 1
    fi
    ls -la "$SURI/rules/"
}

cmd_etat() {
    E=$(cat "$ETAT_FICHIER" 2>/dev/null || echo B)
    sh "$ICI/verifier_config_opnsense.sh" "$E" || true
    python3 "$ICI/surveiller_suricata.py" --once || true
}

cmd_annuler() {
    for F in "$SURI/conf.d/projet6.yaml" "$SURI/custom.yaml"; do
        if [ -f "$F.avant-p4" ]; then mv "$F.avant-p4" "$F"; else rm -f "$F"; fi
    done
    rm -f "$META/projet6-local.xml" "$META/projet6-et-miroir.xml" "$ETAT_FICHIER"
    echo "-> conf.d/projet6.yaml, custom.yaml et jeux projet6 retirés"
    redemarrer
}

case "${1:-}" in
    reglages) shift; cmd_reglages "$@" ;;
    config)   shift; cmd_config "$@" ;;
    regles)   cmd_regles ;;
    tout)     shift; E="${1:-B}"; M="${2:-ips}"; echo "$E" > "$ETAT_FICHIER"
              php "$ICI/configurer_ids.php" "$E" "$M"; cmd_regles; appliquer; cmd_config "$E" --eve ;;
    etat)     cmd_etat ;;
    annuler)  cmd_annuler ;;
    *) sed -n '2,22p' "$0"; exit 1 ;;
esac
