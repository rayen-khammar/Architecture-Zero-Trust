#!/usr/bin/env bash
# campagne.sh – enchaîne tous les scénarios d'une VM : UNE seule commande par VM.
#
# Usage :   ETAT=A|B ./campagne.sh <role> [nominal|attaques|tout] [--dry]
# Rôles :   client_externe | serveur_web | pc1 | pc2 | bd | poste_admin | attaquant
# --dry :   affiche les commandes sans rien lancer (l'argument survit à sudo,
#           contrairement à une variable d'environnement).
#
# ETAT est OBLIGATOIRE (pas de valeur par défaut) pour éviter de tester le mauvais état.
# Avec sudo, passer les variables APRÈS sudo :  sudo env ETAT=B ./campagne.sh attaquant attaques
#
# Résultat : un fichier verite_<role>.csv dans ce dossier.
# Réglages : REPS_N (défaut 30), REPS_A (défaut 5), PAUSE_A (défaut 10 s).
# En état B, pour les attaques, définir AVANT_ESSAI (levée de quarantaine, commande de P5).
cd "$(dirname "$0")" || exit 1

# ETAT doit être choisi explicitement (sudo supprime les variables : on ne veut pas
# retomber silencieusement sur B alors qu'on voulait A).
case "${ETAT:-}" in
  A|B) ;;
  *) echo "ETAT non défini (ou invalide). Exemple : ETAT=B ./campagne.sh serveur_web nominal" >&2
     echo "Avec sudo : sudo env ETAT=B ./campagne.sh attaquant attaques" >&2
     exit 1 ;;
esac
source ./config.sh

ROLE="${1:-}"; PHASE="${2:-tout}"
[ "${3:-}" = "--dry" ] && DRY=1
[ -n "$ROLE" ] || { sed -n '2,14p' "$0"; exit 1; }

REPS_N="${REPS_N:-30}"; REPS_A="${REPS_A:-5}"; PAUSE_A="${PAUSE_A:-10}"
export ETAT
export VERITE="${VERITE:-./verite_${ROLE}.csv}"

# run <ID> <type> <src> <dst> <port> <reps> <pause> <script> [args...]
run() {
  id=$1; type=$2; src=$3; dst=$4; port=$5; reps=$6; pause=$7; shift 7
  echo "=== $id ($type) : $src -> $dst:$port, $reps essai(s) ==="
  if [ "${DRY:-0}" = "1" ]; then
    echo "REPS=$reps PAUSE=$pause ./run_scenario.sh $id $type $src $dst $port $*"
  else
    REPS=$reps PAUSE=$pause bash ./run_scenario.sh "$id" "$type" "$src" "$dst" "$port" "$@"
  fi
}

nominaux() {
  case "$ROLE" in
    client_externe)
      run N1 legitime "$CLIENT_EXT" "$WEB" 443 "$REPS_N" 1 bash ./nominal/n1_web.sh
      [ "$ETAT" = "B" ] && run N4 legitime "$WG_ADMIN" "$WEB" 22 "$REPS_N" 1 bash ./nominal/n4_admin_wireguard.sh ;;
    serveur_web)  run N2 legitime "$WEB" "$DB" 3306 "$REPS_N" 1 bash ./nominal/n2_site_bd.sh ;;
    pc1)          run N3 legitime "$PC1" "$FW_EMP" 53 "$REPS_N" 1 bash ./nominal/n3_dns_ntp.sh ;;
    pc2)          run N5 legitime "$PC2" "$PC1" 0 "$REPS_N" 1 bash ./nominal/n5_pc2_pc1.sh ;;
    bd)           run N6 legitime "$DB" "$CLIENT_EXT" 80 "$REPS_N" 1 bash ./nominal/n6_bd_initie.sh ;;
    poste_admin)  run N7 legitime "$ADMIN" "$WEB" 22 "$REPS_N" 1 bash ./nominal/n7_poste_admin.sh ;;
  esac
}

attaques() {
  if [ "$ETAT" = "B" ] && [ -z "${AVANT_ESSAI:-}" ]; then
    echo "ATTENTION : AVANT_ESSAI n'est pas défini. En état B, la quarantaine faussera" >&2
    echo "les essais 2 à 5. Demande à P5 la commande de levée (voir protocole.md, section 5)." >&2
  fi
  case "$ROLE" in
    attaquant)
      run A1 malveillant "$ATTAQUANT" "$WEB" 0   "$REPS_A" "$PAUSE_A" bash ./attaques/a1_scan_syn.sh syn
      run A1 malveillant "$ATTAQUANT" "$WEB" 0   "$REPS_A" "$PAUSE_A" bash ./attaques/a1_scan_syn.sh null
      run A1 malveillant "$ATTAQUANT" "$WEB" 0   "$REPS_A" "$PAUSE_A" bash ./attaques/a1_scan_syn.sh xmas
      run A2 malveillant "$ATTAQUANT" "$WEB" 443 "$REPS_A" "$PAUSE_A" bash ./attaques/a2_syn_flood.sh
      run A5 malveillant "$ATTAQUANT" "$WEB" 22  "$REPS_A" "$PAUSE_A" bash ./attaques/a5_bruteforce_ssh.sh
      run A6 malveillant "$ATTAQUANT" "$WEB" 80  "$REPS_A" "$PAUSE_A" bash ./attaques/a6_attaques_web.sh all
      echo "Rappels : A2 usurpé = SPOOF=1 à lancer à la main ; F1, F2, F3 sont guidés (dossier pannes/)." ;;
    pc2)
      run A3 malveillant "$PC2" "$FW_EMP" 53   "$REPS_A" "$PAUSE_A" bash ./attaques/a3_tunnel_dns.sh
      run A4 malveillant "$PC2" "$DB"     3306 "$REPS_A" "$PAUSE_A" bash ./attaques/a4_mouvement_lateral.sh ;;
  esac
}

case "$ROLE" in
  client_externe|serveur_web|pc1|pc2|bd|poste_admin|attaquant) ;;
  *) echo "Rôle inconnu : $ROLE" >&2; exit 1 ;;
esac
echo ">>> ROLE=$ROLE  PHASE=$PHASE  ETAT=$ETAT  DRY=${DRY:-0}  VERITE=$VERITE"
case "$PHASE" in
  nominal)  nominaux ;;
  attaques) attaques ;;
  tout)     nominaux; attaques ;;
  *) echo "Phase inconnue : $PHASE (nominal|attaques|tout)" >&2; exit 1 ;;
esac
echo "Terminé. Vérité terrain : $VERITE"
