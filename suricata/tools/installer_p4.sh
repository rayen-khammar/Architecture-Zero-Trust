#!/bin/sh
# Projet 6 – Zero Trust · P4 · installation de la configuration Suricata sur OPNsense
#
# À lancer sur OPNsense (shell root), depuis /root/p4 (archive de empaqueter_p4.sh) :
#
#   sh installer_p4.sh config B          variables état B + stats + JA3 -> custom.yaml, redémarre, vérifie
#   sh installer_p4.sh config A          idem pour l'état A
#   sh installer_p4.sh config B --eve    idem + bloc outputs eve.json (Community ID) – voir guide étape 8
#   sh installer_p4.sh regles            publie rules/p5-local.rules pour l'onglet Download d'OPNsense
#   sh installer_p4.sh etat              contrôle rapide (config + santé)
#   sh installer_p4.sh annuler           retire custom.yaml et le jeu de règles projet6, redémarre
#
# À RELANCER après chaque « Apply » dans Services > Intrusion Detection.

set -eu
ICI="$(cd "$(dirname "$0")" && pwd)"
SURI=/usr/local/etc/suricata
YAML="$SURI/suricata.yaml"
CUSTOM="$SURI/custom.yaml"
META=/usr/local/opnsense/scripts/suricata/metadata/rules
XML="$META/projet6-local.xml"
ETAT_FICHIER="$ICI/.etat"

die() { echo "ERREUR : $*" >&2; exit 1; }
[ "$(id -u)" -eq 0 ] || die "lancer en root"

# Extrait des blocs de premier niveau (ex. "stats app-layer") de eve-log.yaml
extraire() {
    awk -v cles="$1" '
        BEGIN { n = split(cles, k, " "); for (i = 1; i <= n; i++) w[k[i]] = 1 }
        /^%YAML/ || /^---/ { next }
        /^[A-Za-z_-]+:/ { cle = $1; sub(":.*", "", cle); garder = (cle in w) }
        garder' "$ICI/eve-log.yaml"
}

redemarrer() {
    echo "-> redémarrage de Suricata (configctl ids restart)…"
    configctl ids restart >/dev/null 2>&1 || service suricata restart
    i=0
    while [ $i -lt 60 ]; do
        pgrep -q suricata && [ -s /var/log/suricata/eve.json ] && break
        sleep 2; i=$((i + 2))
    done
    sleep 12   # laisser passer au moins un événement stats (toutes les 8 s)
}

cmd_config() {
    E="${1:-}"; EVE="${2:-}"
    case "$E" in A|B) ;; *) die "usage : installer_p4.sh config A|B [--eve]" ;; esac
    [ -f "$ICI/vars-etat-$E.yaml" ] || die "vars-etat-$E.yaml absent de $ICI"
    [ -f "$YAML" ] || die "$YAML absent : activer d'abord l'IDS dans l'interface (guide étape 6)"
    if ! grep -q 'custom.yaml' "$YAML"; then
        echo "ATTENTION : $YAML n'inclut pas custom.yaml sur cette version d'OPNsense."
        echo "            Les variables du projet ne seront PAS chargées -> prévenir P4 (guide, dépannage D3)."
    fi
    if [ -f "$CUSTOM" ] && [ ! -f "$CUSTOM.avant-p4" ] && ! grep -q 'Projet 6' "$CUSTOM"; then
        cp "$CUSTOM" "$CUSTOM.avant-p4"
        echo "-> ancien custom.yaml sauvegardé dans $CUSTOM.avant-p4"
    fi
    {
        cat "$ICI/vars-etat-$E.yaml"
        echo ""
        extraire "stats app-layer"
        if [ "$EVE" = "--eve" ]; then echo ""; extraire "outputs"; fi
    } > "$CUSTOM.nouveau"
    mv "$CUSTOM.nouveau" "$CUSTOM"
    cp "$CUSTOM" "$ICI/custom.yaml.installe"
    echo "$E" > "$ETAT_FICHIER"
    echo "-> $CUSTOM écrit pour l'état $E${EVE:+ (avec outputs eve)}"
    redemarrer
    sh "$ICI/verifier_config_opnsense.sh" "$E" --test || true
    echo ""
    echo "Lis les lignes ECHEC ci-dessus. 0 échec = étape terminée."
}

cmd_regles() {
    [ -f "$ICI/rules/p5-local.rules" ] || die "rules/p5-local.rules absent (refaire l'archive)"
    [ -d "$META" ] || die "$META absent : version d'OPNsense différente, prévenir P4"
    cat > "$XML" <<'EOF'
<?xml version="1.0"?>
<ruleset documentation_url="https://github.com/rayen-khammar/Architecture-Zero-Trust">
    <location url="http://127.0.0.1:8000/" prefix="projet6"/>
    <files>
        <file description="Projet 6 - regles locales (SID 1000001-1000999)">p5-local.rules</file>
    </files>
</ruleset>
EOF
    echo "-> $XML écrit"
    python3 -m http.server 8000 --bind 127.0.0.1 --directory "$ICI/rules" >/dev/null 2>&1 &
    SRV=$!
    trap 'kill $SRV 2>/dev/null || true' EXIT
    sleep 1
    echo ""
    echo "=== MAINTENANT, dans l'interface web d'OPNsense : ==="
    echo "  1. Services > Intrusion Detection > Administration > onglet Download"
    echo "  2. Recharger la page (F5) ; cocher la ligne « projet6/p5-local.rules »"
    echo "  3. Cliquer « Enable selected », puis « Download & Update Rules »"
    echo "  4. Attendre la fin (la date « last updated » apparaît sur la ligne)"
    printf "Quand c'est fait, appuie sur Entrée ici… "
    read -r _
    kill $SRV 2>/dev/null || true
    trap - EXIT
    if grep -rqs 'sid:1000001;' "$SURI/opnsense.rules/" "$SURI/rules/" 2>/dev/null; then
        echo "OK : les règles du projet sont installées."
    else
        echo "ECHEC : règles introuvables dans $SURI/opnsense.rules/ (guide, dépannage D4)"
        exit 1
    fi
    # Après Download & Update, OPNsense régénère suricata.yaml : on remet custom.yaml
    if [ -f "$ETAT_FICHIER" ]; then
        E=$(cat "$ETAT_FICHIER")
        echo "-> réapplication de la config état $E"
        if grep -q '^outputs:' "$ICI/custom.yaml.installe" 2>/dev/null; then cmd_config "$E" --eve; else cmd_config "$E"; fi
    fi
}

cmd_etat() {
    E=$(cat "$ETAT_FICHIER" 2>/dev/null || echo B)
    sh "$ICI/verifier_config_opnsense.sh" "$E" || true
    python3 "$ICI/surveiller_suricata.py" --once || true
}

cmd_annuler() {
    if [ -f "$CUSTOM.avant-p4" ]; then mv "$CUSTOM.avant-p4" "$CUSTOM"; else rm -f "$CUSTOM"; fi
    rm -f "$XML" "$ETAT_FICHIER"
    echo "-> custom.yaml et jeu projet6 retirés"
    redemarrer
}

case "${1:-}" in
    config)  shift; cmd_config "$@" ;;
    regles)  cmd_regles ;;
    etat)    cmd_etat ;;
    annuler) cmd_annuler ;;
    *) sed -n '2,15p' "$0"; exit 1 ;;
esac
