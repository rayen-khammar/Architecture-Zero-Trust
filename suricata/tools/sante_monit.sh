#!/bin/sh
# Projet 6 – P4 · contrôle de santé de Suricata pour Monit (« Custom », Path sans espace)
# Code 0 = sain ; 1 = aucun événement stats depuis > 30 s (panne) ; 2 = eve.json illisible.
exec /usr/local/bin/python3 "$(dirname "$0")/surveiller_suricata.py" --once
