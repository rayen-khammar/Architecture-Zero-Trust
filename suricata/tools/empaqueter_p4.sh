#!/bin/sh
# Projet 6 – Zero Trust · P4 · fabrique l'archive p4.tar.gz à copier sur OPNsense
#
# À lancer sur ton PC, à la racine du dépôt :   sh suricata/tools/empaqueter_p4.sh
# Résultat : ./p4.tar.gz  (tous les fichiers P4 à plat + dossier rules/)
# Sur OPNsense :  mkdir -p /root/p4 && tar -xzf /root/p4.tar.gz -C /root/p4

set -eu
RACINE="$(cd "$(dirname "$0")/../.." && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

cp "$RACINE"/suricata/tools/*.py "$RACINE"/suricata/tools/*.sh "$RACINE"/suricata/tools/*.php "$TMP"/
cp "$RACINE"/suricata/config/opnsense-et-open-miroir.xml "$TMP"/
cp "$RACINE"/suricata/config/*.yaml "$TMP"/
mkdir -p "$TMP/rules"
if [ -f "$RACINE/suricata/rules/p5-local.rules" ]; then
    cp "$RACINE/suricata/rules/p5-local.rules" "$TMP/rules/p5-local.rules"
    echo "règles : suricata/rules/p5-local.rules (version P5)"
else
    cp "$RACINE/docs/04-ids-ips/regles-proposees.rules" "$TMP/rules/p5-local.rules"
    echo "règles : docs/04-ids-ips/regles-proposees.rules (proposition P4 : P5 n'a pas encore livré)"
fi
python3 "$RACINE/suricata/tools/lint_regles.py" "$TMP/rules/p5-local.rules" >/dev/null \
    || { echo "ERREUR : le fichier de règles ne passe pas lint_regles.py"; exit 1; }
tar -czf "$RACINE/p4.tar.gz" -C "$TMP" .
echo "OK -> $RACINE/p4.tar.gz ($(tar -tzf "$RACINE/p4.tar.gz" | wc -l | tr -d ' ') fichiers)"
