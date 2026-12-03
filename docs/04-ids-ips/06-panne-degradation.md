# 6. Panne de Suricata – scénario F1 (P4 avec P6, P7, P8)

> Rapport : contribution à la section **7.4 Pannes et dégradation**.
> Diagramme : [`sequence-panne-suricata.svg`](diagrams/sequence-panne-suricata.svg).

## 6.1 Décision : fail-open

**Si Suricata s'arrête, le trafic passe.** La politique Zero Trust ne dépend pas de lui : le pare-feu applique toujours la matrice de P3 et le refus par défaut. **On perd la détection, pas le filtrage**, et le site public reste disponible (exigence de disponibilité du livrable 1).

Le choix inverse (fail-closed : tout bloquer quand l'IPS tombe) couperait le site public et l'administration à chaque panne de Suricata. Ce serait un déni de service qu'un attaquant pourrait provoquer en surchargeant l'IPS.

![Séquence de dégradation](diagrams/sequence-panne-suricata.svg)

## 6.2 Détection de la panne

- Règle commune P4/P8 : **aucun événement `stats` depuis plus de 30 s** ⇒ Suricata en panne. Suricata écrit un `stats` toutes les 8 s : 30 s ≈ 3 intervalles manqués, sans fausse alerte sur un retard ponctuel.
- Outils : `surveiller_suricata.py` (continu ou `--once` pour Monit) et `valider_eve.py` (après coup : liste des « trous » de `stats` > 30 s).
- Redémarrage visible : `stats.uptime` repart de 0.

## 6.3 Point à vérifier en labo : arrêt propre ≠ blocage

| Cas | Comportement attendu | Risque |
|---|---|---|
| Arrêt propre (`configctl ids stop`, ou processus tué) | netmap libère les interfaces, la pile reprend : **fail-open** | aucun |
| Suricata **bloqué** (processus vivant, ne traite plus : surcharge, interblocage) | les paquets restent dans les anneaux netmap : **fail-closed de fait** | coupure de tout le trafic inspecté |

Le second cas ne se voit pas avec `pgrep` (le processus existe). C'est pourquoi la supervision repose sur les `stats` et non sur la présence du processus.

## 6.4 Protocole de test F1 (à exécuter avec P6)

Conditions : état B, IPS actif, NTP synchronisé, P8 capture sur WAN (C1) et DMZ (C2).

| t | Action | Où | Résultat attendu |
|---|---|---|---|
| T0 − 60 s | `python3 surveiller_suricata.py --sortie /root/F1_sante.json` | OPNsense | `stats` reçus |
| T0 − 30 s | trafic légitime continu : `while :; do curl -s -o /dev/null -w '%{http_code} %{time_total}\n' http://10.0.10.10/; sleep 0.5; done` | Client externe | 200 |
| T0 − 20 s | scan lent : `nmap -sS -Pn -p 1-1000 --scan-delay 200ms 10.0.10.10` | Attaquant | alertes 1000001 `blocked` |
| **T0** | `configctl ids stop` (arrêt propre) **ou** `kill -STOP $(pgrep -o suricata)` (blocage simulé, essai séparé) | OPNsense | — |
| T0 → T0 + 90 s | observer curl et nmap | Client, Attaquant | arrêt propre : curl reste à 200 ; le scan n'est plus détecté mais le pare-feu refuse toujours |
| T0 + 30 s | — | supervision | `PANNE` émis (délai de détection ≈ 30 s + ≤ 8 s) |
| T0 + 90 s | `configctl ids start` (ou `kill -CONT …`) | OPNsense | `RETABLI`, `uptime` remis à 0 |

À consigner pour P7 (dans `resultats/etat-B/F1_*.csv`) :

1. **durée de la panne** (T0 → premier `stats` après redémarrage) ;
2. **délai de détection** de la panne (T0 → événement `PANNE`) ;
3. **attaques non détectées** pendant la fenêtre : sondes du scan visibles en capture C1 sans alerte correspondante ;
4. **disponibilité du site** : proportion de requêtes curl réussies et latence pendant la panne ;
5. pour `kill -STOP` : le trafic est-il coupé ? Si oui, consigner le fail-closed de fait en section 9 et proposer à P8 l'alerte « stats absents » **et** une sonde HTTP active.

Sécurité de l'essai : `kill -STOP` peut couper l'accès à l'interface web d'OPNsense depuis les segments inspectés. Garder une console (Proxmox/GNS3) ouverte sur OPNsense pour faire `kill -CONT`.

## 6.5 Lien avec la réponse automatique (F3, propriétaire P5)

Si c'est la réponse automatique qui s'arrête (F3), Suricata continue de faire les `drop` en ligne : seules les quarantaines s'interrompent. Si c'est Suricata qui s'arrête (F1), la réponse automatique ne reçoit plus d'alerte : il n'y a pas de nouvelle quarantaine, mais les quarantaines existantes restent appliquées par le pare-feu (alias `QUARANTAINE`).
