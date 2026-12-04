#!/usr/bin/env bash
# N4 – Admin distant en SSH à travers WireGuard (tunnel 10.0.30.2).
# Lancer depuis : Client externe, tunnel wg0 actif.
# Attendu A : sans objet.  Attendu B : SSH autorisé vers serveur web et BD ;
#             tout autre flux du tunnel est signalé.
source "$(dirname "$0")/../config.sh"
if [ "$ETAT" = "A" ]; then echo "N4 sans objet dans l'état A."; exit 0; fi
ok=0
teste_port "$WEB" 22 5 || ok=1
teste_port "$DB" 22 5 || ok=1
exit $ok
