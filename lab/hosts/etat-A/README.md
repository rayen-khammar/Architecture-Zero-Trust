# VM clientes – état A (P2)

Scripts qui construisent les 5 VM Debian 13 placées autour du pare-feu de l'état A :
- attaquant et client externe sur le WAN ;
- serveur web nginx en DMZ ;
- base de données MariaDB et PC employé 2 sur le LAN.

Explications complètes : [`docs/02-pare-feu/05-vm-clientes.md`](../../../docs/02-pare-feu/05-vm-clientes.md).

## Ordre d'exécution (Git Bash, sur le PC hôte Windows)

| Étape | Script | Ce qu'il fait |
|---|---|---|
| 1 | [`create_base.sh`](create_base.sh) | Crée la VM modèle `etatA-base` à partir de l'image cloud Debian 13 et la démarre avec l'ISO cloud-init ([`cloud-init/`](cloud-init/), produit par [`make_seed.py`](make_seed.py)) |
| 2 | [`seal_base.sh`](seal_base.sh) | Attend la fin de cloud-init, « scelle » le modèle (cloud-init désactivé, machine-id et clés SSH régénérés dans chaque clone), l'éteint |
| 3 | [`build_clones.sh`](build_clones.sh) | Clone les 5 VM, les branche sur le bon réseau VirtualBox et leur applique [`role_setup.sh`](role_setup.sh) |
| 4 | [`verify_vms.sh`](verify_vms.sh) | Vérifie chaque VM sans lancer les scénarios. Résultat : [`verification_vms_etatA.txt`](verification_vms_etatA.txt) |
| – | [`readdress.sh`](readdress.sh) | Change l'adresse d'une VM déjà construite et met à jour `/etc/hosts` (ajout de paquets possible) |
| – | [`labenv.sh`](labenv.sh) | Fonctions SSH vers les VM par leur carte NAT de gestion (`vm <port> commande`, `vmsh <port> < script`) |
| – | [`lab.ps1`](lab.ps1) | Démarrer, arrêter ou voir l'état du labo (OPNsense + 5 VM) |

## Prérequis

- Windows avec VirtualBox 7.2, Git Bash, OpenSSH (inclus dans Windows) et Python avec `pycdlib`.
- Dossier de travail `C:\P2-etatA`, avec les scripts dans `C:\P2-etatA\scripts\vms` et la clé `C:\P2-etatA\id_ed25519_lab`.
  Les chemins sont écrits en dur dans les scripts.
- Le disque `C:\P2-etatA\build\deb13-generic.vdi`, converti depuis l'image cloud officielle (SHA-512 vérifié).
  Les images et disques ne sont pas versionnés (voir `.gitignore`).
- Les réseaux VirtualBox du pare-feu : réseaux internes `WAN_LAB` et `DMZ`, host-only `#2` en 10.0.20.100/24.

Les mots de passe présents dans les scripts sont ceux du labo isolé (compte `lab`, compte MariaDB `webapp`).
