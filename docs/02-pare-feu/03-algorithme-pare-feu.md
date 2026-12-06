# 3. Algorithme du pare-feu stateful

Troisième livrable de P2 : **comment le pare-feu décide pour chaque paquet.**
Document d'origine : [`docs/pdf/P2-adressage-et-flux.pdf`](../pdf/P2-adressage-et-flux.pdf).

## 3.1 Principe

Pour chaque paquet reçu :

1. Si le paquet appartient à une connexion déjà autorisée (table d'états) → le laisser passer.
2. Sinon, parcourir les règles de haut en bas. La première qui correspond (source, destination, port) décide : autoriser ou bloquer.
3. Si aucune règle ne correspond → bloquer.
4. Si le paquet est autorisé → enregistrer la connexion dans la table d'états, pour laisser revenir les réponses.

## 3.2 Pseudo-code

```
pour chaque paquet p reçu sur une interface i :

    // 1. Table d'états : la connexion est-elle déjà connue ?
    si (proto, src, sport, dst, dport) de p, ou le sens inverse, est dans la table d'états :
        mettre à jour l'entrée (compteurs, délai d'expiration, état TCP)
        laisser passer p
        fin

    // 2. Moteur de règles : la première règle qui correspond décide
    pour chaque règle r de l'interface i, de haut en bas :
        si r.protocole ∋ p.proto
           et r.source ∋ p.src
           et r.destination ∋ p.dst
           et r.port ∋ p.dport :
            si r.journaliser : écrire une ligne dans le journal du pare-feu
            si r.action = autoriser :
                ajouter (proto, src, sport, dst, dport) à la table d'états
                laisser passer p
            sinon :
                bloquer p (rejet silencieux)
            fin

    // 3. Aucune règle ne correspond : refus par défaut
    bloquer p
```

## 3.3 Diagramme d'activité

Source : [`diagrams/activite-pare-feu-stateful.drawio`](diagrams/activite-pare-feu-stateful.drawio) · export : [`diagrams/activite-pare-feu-stateful.svg`](diagrams/activite-pare-feu-stateful.svg)

![Diagramme d'activité du pare-feu stateful](diagrams/activite-pare-feu-stateful.svg)

## 3.4 Correspondance avec OPNsense (pf)

| Étape de l'algorithme | Dans OPNsense / pf | Où le voir |
|---|---|---|
| Table d'états | Chaque règle *pass* porte `keep state` : la connexion est mémorisée et les réponses passent sans relire les règles | `pfctl -ss`, *Firewall > Diagnostics > States* |
| Règles de haut en bas, la première décide | Toutes les règles sont `quick` : la première qui correspond arrête l'évaluation | `pfctl -sr`, *Firewall > Rules* |
| Critères (source, destination, port) | Alias `WEB_SERVER`, `DB_SERVER`, `ADMIN_PC`, `PORTS_WEB` ; réseaux `LAN net`, `WAN net` | *Firewall > Aliases* |
| Journalisation | Option *log* sur chaque règle → `filterlog` | `/var/log/filter/latest.log`, *Firewall > Log Files > Live View* |
| Refus par défaut | Dernière règle de chaque interface : `block drop in log quick ... all` (IPv4 et IPv6) | règles WAN 20, LAN 150, DMZ 220 |

Exemple concret, le flux nominal N2 (serveur web → base de données) :

1. Le SYN de 10.0.10.10 vers 10.0.20.50:3306 arrive sur em2 (DMZ). Il n'est dans aucune entrée de la table d'états.
2. Règle DMZ 210 : TCP, source `WEB_SERVER`, destination `DB_SERVER`, port 3306 → elle correspond, action *pass*.
3. La ligne est journalisée, la connexion est ajoutée à la table d'états, le paquet passe.
4. La réponse de la BD (10.0.20.50:3306 → 10.0.10.10) arrive sur em1 (LAN). Elle correspond à l'entrée de la table d'états :
   elle passe sans être comparée aux règles du LAN, même si la règle LAN 150 bloque tout le reste.
