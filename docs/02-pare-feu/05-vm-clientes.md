# 5. VM clientes de l'état A

Pour tester le pare-feu, il faut des machines de part et d'autre. Ce document décrit les 5 VM Debian 13
placées autour d'OPNsense, construites le 6 décembre 2026.
Scripts : [`lab/hosts/etat-A/`](../../lab/hosts/etat-A/). Vérification : [`lab/hosts/etat-A/verification_vms_etatA.txt`](../../lab/hosts/etat-A/verification_vms_etatA.txt).

## 5.1 Les machines

| VM VirtualBox | Nom d'hôte | Zone | Réseau VirtualBox | Adresse | Passerelle | DNS | Rôle |
|---|---|---|---|---|---|---|---|
| `etatA-attaquant` | attaquant | WAN | Réseau interne `WAN_LAB` | 192.168.100.10/24 | 192.168.100.1 | – | Attaquant externe : nmap, hping3, hydra |
| `etatA-client-externe` | client-externe | WAN | Réseau interne `WAN_LAB` | 192.168.100.20/24 | 192.168.100.1 | – | Visiteur Internet légitime |
| `etatA-srv-web` | srv-web | DMZ | Réseau interne `DMZ` | 10.0.10.10/24 | 10.0.10.1 | – | Serveur web nginx (HTTP 80, HTTPS 443) |
| `etatA-srv-bdd` | srv-bdd | LAN | Host-only `#2` | 10.0.20.50/24 | 10.0.20.1 | 10.0.20.1 | Base de données MariaDB (port MySQL 3306) |
| `etatA-pc-employe2` | pc-employe2 | LAN | Host-only `#2` | 10.0.20.11/24 | 10.0.20.1 | 10.0.20.1 | Poste employé, supposé compromis (A3, A4) |
| *(PC hôte Windows)* | – | LAN | Host-only `#2` | 10.0.20.100/24 | – | – | Poste admin (`ADMIN_PC`) |

Les adresses sont celles du [plan d'adressage](01-plan-adressage.md) et de [`CONVENTIONS.md`](../../CONVENTIONS.md).
Les règles du pare-feu n'ont **pas** été modifiées pour ces VM.
Il n'y a pas de NAT : chaque machine voit les vraies adresses des autres.
Le **PC employé 1** (10.0.20.10) n'a pas été construit (voir [`06-tests-etat-A.md`](06-tests-etat-A.md)).

Chaque VM a 512 Mo de RAM et 1 vCPU. Elles sont rangées dans le groupe VirtualBox `/P2-etatA`.
Les outils demandés par le guide de P6 sont présents : curl, netcat, dig (`bind9-dnsutils`), nmap, hping3, hydra (sur les VM qui lancent des attaques).

## 5.2 Comptes (labo uniquement)

| Où | Compte | Mot de passe | Remarque |
|---|---|---|---|
| Les 5 VM (console et SSH) | `lab` (sudo) | `Lab-EtatA-2026` | Connexion SSH par clé depuis le PC hôte |
| MariaDB sur srv-bdd | `webapp` | `WebApp-2026` | Autorisé **seulement** depuis 10.0.10.10, sur la base `siteweb` |
| MariaDB sur srv-bdd | `root` | (aucun) | Seulement en local : `sudo mariadb` |

La base `siteweb` contient une table `clients` avec 3 lignes fictives.
Sur srv-web, `~/.my.cnf` contient les identifiants de `webapp` : la commande `mariadb` s'y connecte directement à srv-bdd.
Sur l'attaquant et sur pc-employe2, `~/users.txt` et `~/wordlist.txt` (20 mots de passe courants) servent au brute force.
Le vrai mot de passe n'en fait pas partie.

## 5.3 Construction

1. **Image** : image cloud officielle Debian 13 « generic » amd64 (`debian-13-generic-amd64.tar.xz`).
   Son empreinte SHA-512 a été vérifiée avec le fichier `SHA512SUMS` de cloud.debian.org.
   Le disque brut a été converti en disque VirtualBox :
   `VBoxManage convertfromraw disk.raw deb13-generic.vdi --format VDI`.
2. **VM modèle `etatA-base`** ([`create_base.sh`](../../lab/hosts/etat-A/create_base.sh)) : premier démarrage avec un ISO cloud-init *NoCloud*
   ([`cloud-init/user-data`](../../lab/hosts/etat-A/cloud-init/user-data), ISO produit par [`make_seed.py`](../../lab/hosts/etat-A/make_seed.py)).
   Il crée le compte `lab`, sa clé SSH et son mot de passe, règle le fuseau Africa/Tunis et installe les outils de base
   (curl, netcat, tcpdump, dig…).
3. **Scellement** ([`seal_base.sh`](../../lab/hosts/etat-A/seal_base.sh)) :
   - cloud-init est désactivé ;
   - le `machine-id` est vidé (chaque clone en génère un nouveau) ;
   - les clés d'hôte SSH sont supprimées, et un service les régénère au premier démarrage de chaque clone.
4. **5 clones complets** ([`build_clones.sh`](../../lab/hosts/etat-A/build_clones.sh)), horloge matérielle en UTC
   (`--rtc-use-utc on`, pour éviter le décalage d'une heure vu sur OPNsense).
   Chaque clone reçoit son rôle ([`role_setup.sh`](../../lab/hosts/etat-A/role_setup.sh)) :
   - nom d'hôte, et `/etc/hosts` avec tout le plan d'adressage ;
   - LLMNR et mDNS désactivés, pour ne pas remplir le journal du pare-feu de diffusions ;
   - paquets du rôle :

     | VM | Paquets ajoutés |
     |---|---|
     | srv-web | nginx (certificat HTTPS auto-signé), client MariaDB |
     | srv-bdd | MariaDB, qui écoute sur toutes les interfaces |
     | attaquant | nmap, hping3, hydra, client MariaDB |
     | pc-employe2 | nmap, hydra, client MariaDB, ntpdate (scénario N3) |
     | client-externe | aucun (curl est déjà là) |

   - réseau final avec netplan.
5. **Vérification** ([`verify_vms.sh`](../../lab/hosts/etat-A/verify_vms.sh)), sans lancer les scénarios de test :
   - adresse et route par défaut ;
   - absence d'Internet en IPv4 et en IPv6 ;
   - passerelle OPNsense joignable en ARP ;
   - ports en écoute ;
   - DNS par le pare-feu pour le LAN ;
   - flux normal srv-web → srv-bdd:3306 (règle DMZ 210) : la requête renvoie bien les 3 clients.

### Les deux cartes réseau de chaque VM

| Carte | Interface Debian | Rôle |
|---|---|---|
| Carte 1 | `enp0s3` | **Réseau du labo** (WAN_LAB, DMZ ou host-only #2), adresse fixe, route par défaut vers OPNsense |
| Carte 2 | `enp0s8` | **Gestion** : NAT VirtualBox, seulement pour la construction et pour le SSH depuis le PC hôte (127.0.0.1:2231 à 2235) |

Après la construction, la carte de gestion ne fournit **ni route, ni DNS, ni IPv6** :
`use-routes: false`, `use-dns: false` et `accept-ra: false` dans `/etc/netplan/60-mgmt.yaml`.
Les VM n'ont donc pas accès à Internet, et **tout le trafic de test passe par le réseau du labo, donc par OPNsense**.
Pour couper aussi la carte de gestion pendant une démonstration :
`VBoxManage controlvm etatA-attaquant setlinkstate2 off` (puis `on` pour la rétablir).

| VM | Port SSH de gestion (sur le PC hôte) |
|---|---|
| etatA-client-externe | 127.0.0.1:2231 |
| etatA-attaquant | 127.0.0.1:2232 |
| etatA-srv-web | 127.0.0.1:2233 |
| etatA-srv-bdd | 127.0.0.1:2234 |
| etatA-pc-employe2 | 127.0.0.1:2235 |

### Heure des VM

Les VM prennent l'heure du PC hôte au démarrage (horloge matérielle en UTC, fuseau Africa/Tunis).
Elles n'ont pas de serveur NTP joignable : le pare-feu n'autorise le NTP que depuis le LAN (voir la [matrice des flux](02-matrice-flux-etat-A.md#23-flux-ajoutés-au-moment-de-la-configuration)).
Avant une campagne, il faut vérifier qu'elles sont à la même seconde (`date`), comme le demande le protocole de P6.

## 5.4 Démarrer et arrêter

```powershell
powershell -File C:\P2-etatA\scripts\vms\lab.ps1 start    # OPNsense puis les 5 VM, sans fenêtre
powershell -File C:\P2-etatA\scripts\vms\lab.ps1 status
powershell -File C:\P2-etatA\scripts\vms\lab.ps1 stop     # arrête proprement les 5 VM (OPNsense reste allumé)
```

Pour voir l'écran d'une VM : VirtualBox > clic droit sur la VM > *Afficher*.

## 5.5 Problèmes rencontrés

1. **Paquet `dnsutils` introuvable** : dans Debian 13, il s'appelle `bind9-dnsutils`.
2. **Fuite IPv6 par la carte de gestion** : le NAT de VirtualBox envoie des annonces de routeur IPv6.
   Les VM recevaient donc une route IPv6 par défaut, et Internet restait joignable en IPv6, **en contournant le pare-feu**.
   Solution : `accept-ra: false` sur la carte de gestion. La vérification confirme l'absence d'Internet en IPv4 et en IPv6.
3. **Application du réseau final** : `netplan apply` est lancé 3 secondes après la fin de la session SSH (`systemd-run --on-active=3`).
   Ainsi, il ne coupe pas la connexion qui l'a lancé. Une vérification faite trop tôt voit encore l'ancienne configuration.
4. **Bruit dans les journaux** : systemd-resolved diffuse des requêtes LLMNR (port 5355) sur le réseau.
   Sur le LAN, elles auraient été bloquées et journalisées par la règle 150. LLMNR et mDNS ont été désactivés.
5. **Adresses alignées sur le plan du groupe** : les VM ont d'abord reçu des adresses provisoires
   (attaquant .66, client externe .10, PC employé 2 .101). Elles ont été remises aux adresses du plan d'adressage
   avec [`readdress.sh`](../../lab/hosts/etat-A/readdress.sh), sans reconstruire les VM.
