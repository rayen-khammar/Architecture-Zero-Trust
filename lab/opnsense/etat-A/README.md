# OPNsense – état A (P2)

Configuration du pare-feu périmétrique de l'état A, avec les scripts qui l'ont produite et les preuves de vérification.
Explications complètes : [`docs/02-pare-feu/`](../../../docs/02-pare-feu/README.md).

## Contenu

| Fichier | Contenu |
|---|---|
| [`fw-etatA.sanitized.xml`](fw-etatA.sanitized.xml) | Configuration finale d'OPNsense 26.7 (`config.xml`). Le hash du mot de passe root, la clé privée du certificat de la GUI et la clé SSH autorisée sont remplacés par `REDACTED` |
| [`scripts/build_config.py`](scripts/build_config.py) | Produit le `config.xml` de l'état A à partir de la configuration d'origine : système, interfaces, DNS, NTP, alias, règles |
| [`scripts/fw/deploy.sh`](scripts/fw/deploy.sh) | Sur le pare-feu : installe, valide puis applique la configuration, avec restauration automatique en cas d'erreur |
| [`scripts/fw/rollback.sh`](scripts/fw/rollback.sh) | « Dead-man switch » : remet la configuration d'origine après un délai si personne ne l'annule |
| [`scripts/fw/validate.php`](scripts/fw/validate.php) | Validation par les modèles MVC d'OPNsense (même code que la GUI) |
| [`scripts/fw/apply.php`](scripts/fw/apply.php) | Application par les fonctions qu'utilise la GUI (interfaces, routage, DNS, filtre) |
| [`scripts/fw/capture_old.php`](scripts/fw/capture_old.php) | Mémorise l'état des interfaces avant le changement |
| [`scripts/env.sh`](scripts/env.sh) | Fonctions SSH/SCP vers le pare-feu (`fw`, `fwsh`, `fw_get`, `fw_put`) |
| [`scripts/screenshots.py`](scripts/screenshots.py) | Captures de la GUI avec Playwright (mot de passe lu dans `OPN_PASS`) |
| [`scripts/temp_route.ps1`](scripts/temp_route.ps1) | Route Windows temporaire vers le WAN du labo, pour la preuve du ping |
| [`scripts/sanitize_config.py`](scripts/sanitize_config.py) | Produit le `*.sanitized.xml` (secrets masqués) |
| [`preuves/`](preuves/) | `pfctl -sr` avant et après, tables d'alias, sockets, ping bloqué et son journal, journaux de déploiement, cartes VirtualBox |

## Réutiliser la configuration

Les scripts supposent le dossier de travail `C:\P2-etatA` sur le PC hôte Windows, avec Git Bash et la clé SSH du pare-feu.

Pour restaurer la configuration dans un autre OPNsense (*System > Configuration > Backups > Restore*) :
le mot de passe root et la clé privée du certificat sont masqués. Il faut donc soit restaurer seulement les zones
*Aliases* et *Firewall rules*, soit remettre un mot de passe et un certificat juste après la restauration.
