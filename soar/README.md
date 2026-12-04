# P5 : règles Suricata et réponse automatique (quarantaine)

Projet 6 Zero Trust. Détail de la conception : `Rôle-P5-règles-Suricata-et-réponse-automatique.pdf`.

## Fichiers

| Fichier | Rôle |
|---|---|
| [`suricata/rules/p5-local.rules`](../suricata/rules/p5-local.rules) | 17 règles Suricata locales (SID 1000001 à 1000017), chargées à côté d'ET Open. |
| [`soar/reponse_auto.py`](reponse_auto.py) | Script de quarantaine. Il tourne sur OPNsense, lit les alertes de Suricata en direct et isole la source par l'API OPNsense. |

## 1. Règles Suricata (`p5-local.rules`)

- Charger le fichier comme jeu de règles local dans Suricata (OPNsense, mode IPS), à côté d'ET Open (catégories scan, dos, web_server, exploit et policy).
- Le même fichier sert aux deux états du réseau : seules les variables changent. Leurs valeurs pour l'État A et l'État B sont en tête du fichier :
  `HOME_NET`, `HTTP_SERVERS`, `SQL_SERVERS`, `DMZ_NET`, `EMP_NET`, `SRV_NET`, `ADM_NET`, `WG_NET`.
- En État A, `WG_NET` n'existe pas : la règle 1000017 reste inactive.
- **À adapter :** la règle 1000007 surveille l'URL `/login`. La changer si la page de connexion du site déployé a une autre adresse.

## 2. Script de quarantaine (`reponse_auto.py`)

Python 3, bibliothèque standard uniquement (pas de `pip` sur OPNsense).

### Prérequis sur OPNsense

1. **Clé d'API**
   - Créer un utilisateur dédié `reponse-auto`, sans accès à l'interface web, avec des privilèges limités aux alias et aux états du pare-feu.
   - Écrire sa clé (ligne 1) et son secret (ligne 2) dans `/usr/local/etc/reponse_auto/api.key`, propriétaire root, droits 600 :
     ```sh
     chown root:wheel /usr/local/etc/reponse_auto/api.key
     chmod 600 /usr/local/etc/reponse_auto/api.key
     ```
2. **Certificat**
   - Copier l'autorité de certification qui a signé le certificat web d'OPNsense dans `/usr/local/etc/reponse_auto/opnsense-ca.pem`.
3. **Alias et règles du pare-feu**
   - Alias `QUARANTAINE`, de type *External (advanced)* : son contenu n'est géré que par l'API.
   - Règle flottante 0a : bloquer, *quick*, toutes les interfaces, source ∈ `QUARANTAINE`, destination any, journalisée. Elle doit être placée avant les règles de la matrice des flux.
   - Règle flottante 0b : la même règle, avec destination ∈ `QUARANTAINE`.
4. **Point d'API à vérifier**
   - L'appel `/api/diagnostics/firewall/kill_states`, qui coupe les connexions déjà ouvertes, est à vérifier sur la version d'OPNsense du labo (Diagnostics > Firewall > States).

### Lancement

Lancer le script au démarrage par un script rc, avec `daemon -r` pour qu'il soit relancé s'il s'arrête. Exemple :

```sh
daemon -r /usr/local/bin/python3 /chemin/vers/reponse_auto.py
```

Le script crée lui-même `/var/log/reponse_auto/` et `/var/db/reponse_auto/`.

### Libérer une machine

- Une source du **WAN** est libérée automatiquement au bout de 30 min.
- Une machine **interne** n'est jamais libérée automatiquement. Après analyse :
  ```sh
  python3 reponse_auto.py --liberer 10.0.21.11
  ```
  La levée a lieu au prochain cycle (30 s au plus).

### Fichiers produits

| Chemin | Contenu |
|---|---|
| `/var/log/reponse_auto/reponse.json` | Journal, une ligne JSON par événement : `quarantaine`, `notification`, `ignore_liste_blanche`, `disjoncteur`, `echec_api`, `levee`, `demarrage`, `battement`. Copie envoyée vers syslog (`local5`). |
| `/var/db/reponse_auto/quarantaines.json` | Quarantaines en cours. Elles sont réappliquées au redémarrage, car la table pf de l'alias est vidée. |

Chaque événement `quarantaine` contient `t_alerte`, `t_lue`, `t_blocage` et `mttr_ms`, qui servent à mesurer le MTTR.

## 3. Ce que fait le script

| SID | Réponse |
|---|---|
| 1000001, 1000003 à 1000011 | Quarantaine de la source |
| 1000002, 1000012 à 1000017 | Notification seule, sans blocage |

Garde-fous :
- **Liste blanche :** le pare-feu, le serveur web, la BD, le poste admin, l'admin distant et 192.168.100.20 ne sont jamais mis en quarantaine.
- **Disjoncteur :** au-delà de 5 nouvelles quarantaines en une minute, le script notifie sans bloquer.
- **Idempotence :** une IP déjà isolée ne déclenche plus d'appel d'API.
- **Essais :** chaque appel d'API est tenté 3 fois au plus (pauses de 0,5, 1 et 2 s).

Les scénarios de test T1 à T16 sont dans la section 7 du PDF.

## 4. Tests hors labo (`soar/tests/`)

Les deux outils chargent le vrai script et remplacent l'API OPNsense par une simulation : aucune clé ni pare-feu nécessaire.

```sh
python -m unittest discover -s soar/tests -v        # 25 tests : garde-fous, levées, pannes, lecture d'eve.json
python soar/tests/rejouer_eve.py resultats/etat-B/eve-tests-B.json \
       --sortie resultats/etat-B/P5_rejeu_reponse.json --perf
```

`rejouer_eve.py` fait passer un eve.json réel dans le script, avec une horloge qui suit l'horodatage des événements. Il montre les **décisions** du script, pas le MTTR ni l'effet réel sur pf : ceux-ci se mesurent dans le labo.

Le rapport du module (`rapport/P5/`) est généré à partir de ces résultats :

```sh
python rapport/P5/figures_p5.py && python rapport/P5/generer_rapport_p5.py   # reportlab, matplotlib, pymupdf
```
