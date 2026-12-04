# P5 : règles Suricata et réponse automatique (quarantaine)

Projet 6 Zero Trust. Détail de la conception : `Rôle-P5-règles-Suricata-et-réponse-automatique.pdf`.

## Fichiers

| Fichier | Rôle |
|---|---|
| [`suricata/rules/p5-local.rules`](../suricata/rules/p5-local.rules) | 18 règles Suricata locales (SID 1000001 à 1000018), chargées à côté d'ET Open. |
| [`soar/reponse_auto.py`](reponse_auto.py) | Script de quarantaine. Il tourne sur OPNsense, lit les alertes de Suricata en direct et isole la source par l'API OPNsense. |
| [`soar/rc.d/reponse_auto`](rc.d/reponse_auto) | Service FreeBSD (`daemon -r`), lancé au démarrage. |
| [`soar/config.example.json`](config.example.json) | Réglages facultatifs (`/usr/local/etc/reponse_auto/config.json`). |
| [`soar/opnsense/`](opnsense/) | Installation sans GUI : alias, règles 0a/0b, utilisateur API, service, vérification. |
| [`soar/tests/campagne_labo_p5.sh`](tests/campagne_labo_p5.sh) | Campagne de tests en labo (sur OPNsense). |

Conception, tableau attaque → réponse → MITRE et diagrammes : [`docs/05-reponse-auto/`](../docs/05-reponse-auto/README.md).

## 1. Règles Suricata (`p5-local.rules`)

- Charger le fichier comme jeu de règles local dans Suricata (OPNsense, mode IPS), à côté d'ET Open (catégories scan, dos, web_server, exploit et info). Sur OPNsense, `installer_p4.sh regles` (P4) le publie et l'active.
- Le même fichier sert aux deux états du réseau : seules les variables changent. Leurs valeurs pour l'État A et l'État B sont en tête du fichier :
  `HOME_NET`, `HTTP_SERVERS`, `SQL_SERVERS`, `DMZ_NET`, `EMP_NET`, `SRV_NET`, `ADM_NET`, `WG_NET`.
- En État A, `WG_NET` n'existe pas : la règle 1000017 reste inactive.
- **À adapter :** la règle 1000007 surveille l'URL `/login`. La changer si la page de connexion du site déployé a une autre adresse.

## 2. Script de quarantaine (`reponse_auto.py`)

Python 3, bibliothèque standard uniquement (pas de `pip` sur OPNsense).

### Installation sur OPNsense (sans GUI)

Copier à plat dans `/root/p5` : `reponse_auto.py`, `rc.d/reponse_auto`, `opnsense/configurer_p5.php`, `opnsense/installer_p5.sh` (et `config.json` si besoin), puis :

```sh
cd /root/p5 && sh installer_p5.sh tout      # alias, règles 0a/0b, utilisateur API, clé, CA, service, vérification
sh installer_p5.sh verifier                 # à tout moment : 0 ECHEC attendu
sh installer_p5.sh annuler                  # retire tout
```

Ce que fait `configurer_p5.php` (modèle MVC d'OPNsense 26.7, comme le GUI) :

| Élément | Valeur |
|---|---|
| Alias | `QUARANTAINE`, type *External (advanced)* : son contenu n'est géré que par l'API |
| Règle flottante 0a | block, quick, toutes interfaces, source ∈ `QUARANTAINE`, journalisée, avant la matrice des flux |
| Règle flottante 0b | idem, destination ∈ `QUARANTAINE` |
| Utilisateur | `reponse-auto`, mot de passe aléatoire inconnu, privilèges `page-diagnostics-tables` (alias_util) et `page-diagnostics-showstates` (query_states, del_state) |
| Clé d'API | `/usr/local/etc/reponse_auto/api.key` (ligne 1 : key, ligne 2 : secret ; root, 600) |
| Certificat | autorité du certificat web → `/usr/local/etc/reponse_auto/opnsense-ca.pem` |

Le service démarre par `/usr/local/etc/rc.d/reponse_auto` (`daemon -r -R 5` : relancé 5 s après un arrêt) et par le crochet `/usr/local/etc/rc.syshook.d/start/90-reponse_auto` au démarrage d'OPNsense.

**Connexions déjà ouvertes.** Sur OPNsense 26.7, `kill_states` ne convient pas : l'API retire `/` et `:` de son filtre, qui devient une recherche de texte (couper `192.168.100.10` couperait aussi `.100` à `.109`). Le script liste donc les états (`query_states`), garde les correspondances exactes de l'adresse, puis les supprime un par un (`del_state`).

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
| 1000002, 1000012 à 1000018 | Notification seule, sans blocage |

Garde-fous :
- **Liste blanche :** le pare-feu, le serveur web, la BD, le poste admin, l'admin distant et 192.168.100.20 ne sont jamais mis en quarantaine.
- **Disjoncteur :** au-delà de 5 nouvelles quarantaines en une minute, le script notifie sans bloquer.
- **Idempotence :** une IP déjà isolée ne déclenche plus d'appel d'API.
- **Essais :** chaque appel d'API est tenté 3 fois au plus (pauses de 0,5, 1 et 2 s).

Les scénarios de test T1 à T16 sont dans la section 7 du PDF ; leurs résultats en labo sont dans [`resultats/etat-B/P5/`](../resultats/etat-B/P5/).

## 4. Tests hors labo (`soar/tests/`)

Les deux outils chargent le vrai script et remplacent l'API OPNsense par une simulation : aucune clé ni pare-feu nécessaire.

```sh
python -m unittest discover -s soar/tests -v        # 30 tests : garde-fous, levées, pannes, lecture d'eve.json
python soar/tests/rejouer_eve.py resultats/etat-B/eve-tests-B.json \
       --sortie resultats/etat-B/P5_rejeu_reponse.json --perf
```

`rejouer_eve.py` fait passer un eve.json réel dans le script, avec une horloge qui suit l'horodatage des événements. Il montre les **décisions** du script, pas le MTTR ni l'effet réel sur pf : ceux-ci se mesurent dans le labo.

Le rapport du module (`rapport/P5/`) est généré à partir de ces résultats :

```sh
python rapport/P5/figures_p5.py && python rapport/P5/generer_rapport_p5.py   # reportlab, matplotlib, pymupdf
```
