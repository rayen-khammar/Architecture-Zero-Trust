#!/usr/bin/env bash
# config.sh – adresses des machines selon l'état (A ou B).
# Source de vérité : CONVENTIONS.md. Chaque variable peut être remplacée
# depuis l'extérieur (utile pour ton mini-lab : WEB=192.168.56.101 ./...).
#
# Choix de l'état :  ETAT=A ./run_scenario.sh ...   (défaut : B)

ETAT="${ETAT:-B}"

# --- Communs aux deux états ---
ATTAQUANT="${ATTAQUANT:-192.168.100.10}"
CLIENT_EXT="${CLIENT_EXT:-192.168.100.20}"
WEB="${WEB:-10.0.10.10}"
FW_WAN="${FW_WAN:-192.168.100.1}"
FW_DMZ="${FW_DMZ:-10.0.10.1}"

if [ "$ETAT" = "A" ]; then
  # État A : LAN unique 10.0.20.0/24
  PC1="${PC1:-10.0.20.10}"
  PC2="${PC2:-10.0.20.11}"
  DB="${DB:-10.0.20.50}"
  ADMIN="${ADMIN:-10.0.20.100}"
  FW_EMP="${FW_EMP:-10.0.20.1}"      # passerelle du LAN
else
  # État B : segments séparés
  PC1="${PC1:-10.0.21.10}"
  PC2="${PC2:-10.0.21.11}"
  DB="${DB:-10.0.22.50}"
  ADMIN="${ADMIN:-10.0.23.100}"
  FW_EMP="${FW_EMP:-10.0.21.1}"      # passerelle du segment Employés
  WG_FW="${WG_FW:-10.0.30.1}"
  WG_ADMIN="${WG_ADMIN:-10.0.30.2}"  # admin distant (sur le Client externe)
fi

avertissement() {
  echo "ATTENTION : à lancer uniquement dans le laboratoire isolé." >&2
}

# teste_port <ip> <port> [timeout] : code 0 si la connexion TCP s'établit
teste_port() {
  nc -z -v -w "${3:-3}" "$1" "$2"
}
