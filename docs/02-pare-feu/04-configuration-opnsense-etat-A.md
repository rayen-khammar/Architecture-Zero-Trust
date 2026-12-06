# 4. Configuration d'OPNsense pour l'état A

Pare-feu OPNsense 26.7 (FreeBSD 15.1) dans une VM VirtualBox, administré depuis le PC hôte Windows
(10.0.20.100, poste admin). La configuration a été faite en SSH les 3 et 4 décembre 2026.

Configuration finale (secrets masqués) : [`lab/opnsense/etat-A/fw-etatA.sanitized.xml`](../../lab/opnsense/etat-A/fw-etatA.sanitized.xml).
Scripts : [`lab/opnsense/etat-A/scripts/`](../../lab/opnsense/etat-A/scripts/).
Preuves : [`lab/opnsense/etat-A/preuves/`](../../lab/opnsense/etat-A/preuves/).

## 4.1 Cartes réseau

| Interface OPNsense | Carte | Réseau VirtualBox | Adresse | Rôle |
|---|---|---|---|---|
| WAN | em0 | Réseau interne `WAN_LAB` | 192.168.100.1/24, sans passerelle | Simule Internet |
| LAN | em1 | Host-only `VirtualBox Host-Only Ethernet Adapter #2` | 10.0.20.1/24 | Réseau interne (poste admin 10.0.20.100, BDD 10.0.20.50, PC employés) |
| OPT1 « DMZ » | em2 | Réseau interne `DMZ` | 10.0.10.1/24 | Zone démilitarisée (serveur web 10.0.10.10) |

Le détail des cartes de la VM est dans [`preuves/virtualbox-opnsense.txt`](../../lab/opnsense/etat-A/preuves/virtualbox-opnsense.txt)
(sortie de `VBoxManage showvminfo OPNsense`).

## 4.2 Système

| Paramètre | Avant | Après |
|---|---|---|
| Nom d'hôte | OPNsense | **fw-etatA** |
| Domaine | internal | **lab.local** |
| Fuseau horaire | Etc/UTC | **Africa/Tunis** |
| DNS (Unbound) | écoute sur toutes les interfaces | écoute sur le **LAN** (10.0.20.1) et la boucle locale |
| NTP (ntpd) | écoute sur toutes les interfaces | serveur NTP sur le **LAN** (10.0.20.1) et la boucle locale |
| Serveur DHCP | dnsmasq actif sur le LAN (sans plage) | **aucun** : dnsmasq désactivé, Kea déjà désactivé |
| Assistant initial | marqueur `trigger_initial_wizard` présent | supprimé (configuration faite à la main) |

## 4.3 Interfaces

- **WAN (em0)** : passage de DHCP/DHCPv6 à une adresse statique 192.168.100.1/24, sans passerelle.
  Les options *Block private networks* et *Block bogon networks* sont **désactivées**,
  car le WAN du labo utilise lui-même une plage privée (192.168.100.0/24).
  Si elles restaient actives, tout le trafic de test venant du WAN serait rejeté avant les règles.
- **LAN (em1)** : inchangé, 10.0.20.1/24.
- **OPT1 (em2)** : activée, description **DMZ**, 10.0.10.1/24.

## 4.4 Alias

| Nom | Type | Contenu | Rôle |
|---|---|---|---|
| WEB_SERVER | Host | 10.0.10.10 | Serveur web en DMZ |
| DB_SERVER | Host | 10.0.20.50 | Base de données (LAN) |
| ADMIN_PC | Host | 10.0.20.100 | Poste d'administration (PC hôte) |
| PORTS_WEB | Port | 80, 443 | Ports HTTP et HTTPS |

Les alias rendent les règles lisibles. Pour changer une adresse ou un port,
il suffit de modifier l'alias à un seul endroit, sans toucher aux règles.

## 4.5 Règles de pare-feu

Toutes les règles sont dans le modèle standard de la version 26.7. Elles s'affichent donc dans
*Firewall > Rules* (sélecteur WAN / LAN / DMZ). Chaque règle a la **journalisation activée** et une description claire.
Les règles sont évaluées de haut en bas et la première qui correspond décide (`quick`).
Chaque interface se termine par un refus explicite et journalisé : c'est le **refus par défaut**,
où seul ce qui est explicitement autorisé passe.

### WAN (em0)

| # | Action | Proto | Source | Destination | Port | Justification |
|---|---|---|---|---|---|---|
| 10 | Pass | TCP | any | WEB_SERVER | PORTS_WEB | Seul service publié : le site web de la DMZ (HTTP/HTTPS) est accessible depuis « Internet ». |
| 20 | Block (log) | any (IPv4+IPv6) | any | any | – | Tout autre trafic entrant depuis Internet est refusé et tracé. |

### LAN (em1)

| # | Action | Proto | Source | Destination | Port | Justification |
|---|---|---|---|---|---|---|
| auto | Pass | TCP | any | Ce pare-feu | 22, 80, 443 | **Anti-lockout** (règle automatique conservée) : garantit l'accès à la GUI et au SSH depuis le LAN, quelles que soient les règles ci-dessous. |
| 110 | Pass | TCP | LAN net | WAN net | PORTS_WEB | Les postes du LAN peuvent naviguer en HTTP/HTTPS vers le WAN. |
| 120 | Pass | UDP | LAN net | Ce pare-feu | 53 | Résolution DNS par Unbound sur le pare-feu. |
| 130 | Pass | UDP | LAN net | Ce pare-feu | 123 | Synchronisation de l'heure avec ntpd sur le pare-feu. |
| 140 | Pass | TCP | ADMIN_PC | WEB_SERVER | 22 | Seul le poste d'administration peut administrer le serveur web en SSH. |
| 150 | Block (log) | any (IPv4+IPv6) | any | any | – | Tout le reste est refusé et tracé, y compris le ping vers d'autres réseaux. |

Les règles par défaut *Default allow LAN to any rule* (IPv4) et *Default allow LAN IPv6 to any rule*
ont été **supprimées** : elles autorisaient tout.

### DMZ (em2 / opt1)

| # | Action | Proto | Source | Destination | Port | Justification |
|---|---|---|---|---|---|---|
| 210 | Pass | TCP | WEB_SERVER | DB_SERVER | 3306 | Le serveur web interroge sa base MySQL, et rien d'autre. |
| 220 | Block (log) | any (IPv4+IPv6) | any | any | – | Une DMZ compromise ne peut joindre ni le LAN ni Internet, sauf le flux MySQL ci-dessus. |

## 4.6 Vérification avec pfctl (extrait de `pfctl -sr`)

```
pass in log quick on em1 proto tcp from any to (self) port = ssh   ... label "..."   (anti-lockout)
pass in log quick on em1 proto tcp from any to (self) port = http  ...
pass in log quick on em1 proto tcp from any to (self) port = https ...
pass in log quick on em0 inet proto tcp from any to <WEB_SERVER> port = http  flags S/SA keep state
pass in log quick on em0 inet proto tcp from any to <WEB_SERVER> port = https flags S/SA keep state
block drop in log quick on em0 inet all
block drop in log quick on em0 inet6 all
pass in log quick on em1 inet proto tcp from (em1:network) to (em0:network) port = http  flags S/SA keep state
pass in log quick on em1 inet proto tcp from (em1:network) to (em0:network) port = https flags S/SA keep state
pass in log quick on em1 inet proto udp from (em1:network) to (self) port = domain keep state
pass in log quick on em1 inet proto udp from (em1:network) to (self) port = ntp keep state
pass in log quick on em1 inet proto tcp from <ADMIN_PC> to <WEB_SERVER> port = ssh flags S/SA keep state
block drop in log quick on em1 inet all
block drop in log quick on em1 inet6 all
pass in log quick on em2 inet proto tcp from <WEB_SERVER> to <DB_SERVER> port = mysql flags S/SA keep state
block drop in log quick on em2 inet all
block drop in log quick on em2 inet6 all
```

`keep state` est la partie **stateful** : une connexion autorisée crée une entrée dans la table d'états,
et les réponses passent sans être comparées aux règles (voir [l'algorithme](03-algorithme-pare-feu.md)).

Tables d'alias chargées : `WEB_SERVER = 10.0.10.10`, `DB_SERVER = 10.0.20.50`, `ADMIN_PC = 10.0.20.100`.
Services : Unbound écoute sur `10.0.20.1:53` et `127.0.0.1:53`, ntpd sur `10.0.20.1:123` et `127.0.0.1:123`,
aucun processus DHCP. Il n'y a plus aucune règle de blocage *bogons* ou *réseaux privés* sur em0.
Il n'y a pas de NAT (`pfctl -sn` ne contient que les règles automatiques de l'anti-lockout) : le trafic est routé.
Sortie complète : [`preuves/verification_etatA.txt`](../../lab/opnsense/etat-A/preuves/verification_etatA.txt).
Règles d'origine, avant modification : [`preuves/pf_rules_before.txt`](../../lab/opnsense/etat-A/preuves/pf_rules_before.txt).

## 4.7 Preuve : ping bloqué et journalisé

Depuis le poste admin (10.0.20.100), `ping 192.168.100.10` : les 4 requêtes ICMP restent sans réponse.
Le 4 décembre, aucune VM n'existait encore à cette adresse (c'est aujourd'hui l'Attaquant).
Le test montre que le paquet est arrêté **par le pare-feu**, dès son entrée côté LAN.

```
Pinging 192.168.100.10 with 32 bytes of data:
Request timed out.
Request timed out.
Request timed out.
Request timed out.

Ping statistics for 192.168.100.10:
    Packets: Sent = 4, Received = 0, Lost = 4 (100% loss),
```

Le journal du pare-feu (`/var/log/filter/latest.log`) contient les 4 requêtes, toutes **entrantes sur em1 (LAN)**
et **bloquées** par la règle `588c4d31-…`, c'est-à-dire la règle LAN 150 « bloquer et journaliser tout le reste » :

```
2026-12-04T12:07:08+01:00 fw-etatA.lab.local filterlog ... 588c4d31-b20e-40cd-86af-20addcb83ae1,em1,match,block,in,4,...,icmp,60,10.0.20.100,192.168.100.10,datalength=40
2026-12-04T12:07:13+01:00 ...  (même règle, même action, une requête toutes les 5 s)
2026-12-04T12:07:18+01:00 ...
2026-12-04T12:07:23+01:00 ...

block drop in log quick on em1 inet all label "588c4d31-b20e-40cd-86af-20addcb83ae1"
```

Aucune règle LAN n'autorise l'ICMP : la règle de refus par défaut s'applique et le paquet est journalisé.
La capture [`figures/07_live_log.png`](figures/07_live_log.png) (*Firewall > Log Files > Live View*, filtre `dst is 192.168.100.10`)
montre ces entrées avec l'action **block** et la description de la règle.
Un second ping tournait pendant la capture, d'où 8 lignes au lieu de 4.
Fichiers : [`preuves/ping_192.168.100.10.txt`](../../lab/opnsense/etat-A/preuves/ping_192.168.100.10.txt) (sortie du ping)
et [`preuves/ping_firewall_log.txt`](../../lab/opnsense/etat-A/preuves/ping_firewall_log.txt) (extrait du journal).
L'horloge du pare-feu a environ une heure d'avance (voir le problème 7) : ces pings ont eu lieu vers 11:10, heure de Tunis.

## 4.8 Méthode et commandes

### Accès SSH

```powershell
ssh-keygen -t ed25519 -N "" -C "etatA-admin@10.0.20.100" -f C:\P2-etatA\id_ed25519_opnsense
icacls C:\P2-etatA\id_ed25519_opnsense /inheritance:r /grant:r "$($env:USERNAME):F"
```

- Clé publique collée dans *System > Access > Users > root > Authorized keys*.
- SSH activé dans *System > Settings > Administration > Secure Shell*, avec connexion root autorisée.
- Toutes les connexions utilisent un fichier `known_hosts` propre au dossier de travail, pour ne rien modifier dans `~/.ssh` :
  `ssh -i id_ed25519_opnsense -o UserKnownHostsFile=C:/P2-etatA/known_hosts -o IPQoS=none root@10.0.20.1`
  (fonctions d'aide dans [`scripts/env.sh`](../../lab/opnsense/etat-A/scripts/env.sh)).

### Sauvegarde avant modification

```bash
scp root@10.0.20.1:/conf/config.xml backup/config_before.xml
sha256 -q /conf/config.xml      # identique à la copie locale
```

### Préparation de la configuration (sur le PC)

```bash
python scripts/build_config.py backup/config_before.xml backup/config_etatA_candidate.xml <heure_du_pare-feu>
```

[`build_config.py`](../../lab/opnsense/etat-A/scripts/build_config.py) modifie le `config.xml` d'origine :
système, interfaces, dnsmasq, Unbound, NTP, alias et règles (avec de nouveaux UUID).
Il met aussi à jour l'attribut `persisted_at` des modèles modifiés, comme le fait OPNsense lors d'un enregistrement,
et ajoute une entrée de révision visible dans *System > Configuration > History*.

### Application sécurisée (sur le pare-feu)

```sh
# 1. retour arrière automatique (« dead-man switch ») : restaure config_before.xml dans 5 min
daemon -f /bin/sh /root/etatA/rollback.sh 300
# 2. déploiement détaché (insensible à une coupure SSH), journal dans /root/etatA/deploy.log
daemon -f /bin/sh /root/etatA/deploy.sh <revision>
```

[`deploy.sh`](../../lab/opnsense/etat-A/scripts/fw/deploy.sh) enchaîne les étapes suivantes :

1. Vérifier que le `config.xml` actif est bien celui qui a été sauvegardé.
2. Mémoriser l'état WAN/OPT1 en cours ([`capture_old.php`](../../lab/opnsense/etat-A/scripts/fw/capture_old.php)),
   nécessaire pour arrêter proprement le client DHCP du WAN.
3. Installer le candidat comme `/conf/config.xml`, avec une copie dans `/conf/backup/` pour l'historique.
4. **Valider** avec les modèles MVC d'OPNsense, c'est-à-dire le même code que la GUI
   ([`validate.php`](../../lab/opnsense/etat-A/scripts/fw/validate.php)) : alias, règles, Unbound, dnsmasq.
   Toute erreur entraîne une restauration immédiate.
5. **Appliquer** avec les fonctions qu'utilise la GUI ([`apply.php`](../../lab/opnsense/etat-A/scripts/fw/apply.php)) :
   `interface_reset()` + `interface_configure()` pour WAN/OPT1, `system_routing_configure()`,
   `system_timezone_configure()`, `system_hostname_configure()`, `system_resolver_configure()`,
   `plugins_configure('dns')` (Unbound, dnsmasq), `plugins_configure('dhcp')`, `filter_configure_sync()`.
6. Redémarrer ntpd : `pluginctl -s ntpd restart`.

Une fois l'accès à la GUI (HTTP 200) et au SSH vérifié depuis 10.0.20.100, le retour arrière automatique a été annulé.
Journaux : [`preuves/deploy-log.txt`](../../lab/opnsense/etat-A/preuves/deploy-log.txt),
[`preuves/rollback-log.txt`](../../lab/opnsense/etat-A/preuves/rollback-log.txt).

### Vérification

```sh
pfctl -sr                      # règles chargées
pfctl -t WEB_SERVER -T show    # contenu des tables d'alias
sockstat -4 -l | grep -E ':53 |:123 '
grep -n "refus par defaut" /tmp/rules.debug
```

### Captures d'écran

Playwright (Python) est installé dans un environnement virtuel local.
Il pilote Microsoft Edge, déjà présent sur le PC, en mode headless : aucun navigateur n'a été téléchargé.
Le mot de passe de la GUI est lu dans une variable d'environnement et n'est jamais écrit sur le disque
([`screenshots.py`](../../lab/opnsense/etat-A/scripts/screenshots.py)).

```powershell
$env:OPN_PASS = "<mot de passe>"
.venv\Scripts\python.exe scripts\screenshots.py
"C:\Program Files\Oracle\VirtualBox\VBoxManage.exe" showvminfo OPNsense > virtualbox-opnsense.txt
```

### Preuve du ping

```powershell
# VM démarrée sans fenêtre
& "C:\Program Files\Oracle\VirtualBox\VBoxManage.exe" startvm OPNsense --type headless
# route temporaire (droits administrateur, confirmée par l'invite UAC) :
# temp_route.ps1 ajoute la route, attend la fin du test, puis la supprime
Start-Process powershell.exe -Verb RunAs -ArgumentList '-NoProfile -ExecutionPolicy Bypass -File "C:\P2-etatA\scripts\temp_route.ps1"'
ping -n 4 192.168.100.10 | Out-File backup\ping_192.168.100.10.txt
New-Item scripts\.route_done      # signal de fin : temp_route.ps1 exécute route delete 192.168.100.0
```

```sh
grep 192.168.100.10 /var/log/filter/latest.log     # sur le pare-feu
```

### Export de la configuration pour le dépôt

```bash
python scripts/sanitize_config.py backup/config_etatA.xml lab/opnsense/etat-A/fw-etatA.sanitized.xml
```

[`sanitize_config.py`](../../lab/opnsense/etat-A/scripts/sanitize_config.py) remplace par `REDACTED` le hash du mot de passe root,
la clé privée du certificat de la GUI et la clé SSH autorisée. Il refuse d'écrire le fichier s'il reste une trace de clé privée ou de hash.

## 4.9 Problèmes rencontrés et solutions

1. **Le shell de root est csh.** Une commande avec `2>/dev/null` échouait (« Ambiguous output redirect »).
   Solution : les scripts sont envoyés à `/bin/sh -s` sur l'entrée standard.
2. **Git Bash convertit les chemins.** `/bin/sh` devenait `C:/Program Files/Git/usr/bin/sh`,
   ce qui provoquait « C:/Program: Command not found ». Solution : `MSYS_NO_PATHCONV=1`.
3. **Fausses erreurs de validation au premier essai** (« WEB_SERVER is not a valid alias »).
   OPNsense met en cache le contenu des modèles, avec pour clé l'attribut `persisted_at`.
   Comme cet attribut n'avait pas changé, le cache (sans les nouveaux alias) restait utilisé,
   y compris par les listes déroulantes de la GUI.
   Solution : mettre à jour `persisted_at` des modèles modifiés. Les alias automatiques
   (`__lan_network`, etc.) sont aussi ignorés par la validation.
4. **Coupure de la session SSH pendant ce premier essai** (« client_loop: send disconnect: Connection reset »),
   côté client Windows OpenSSH sur l'adaptateur host-only de VirtualBox.
   Le candidat était installé mais **pas appliqué** : rien n'avait été rechargé.
   Le `config.xml` d'origine a été remis immédiatement (vérifié par empreinte SHA-256),
   puis le minuteur de retour arrière a été annulé.
   Corrections : option `IPQoS=none` et keepalive SSH, et surtout déploiement **détaché**
   sur le pare-feu (`daemon`), avec la logique de restauration incluse dans le script lui-même.
   Le second essai a réussi.
5. **Le ping vers 192.168.100.10 ne passait pas par OPNsense.**
   Le PC n'avait pas de route vers 192.168.100.0/24 via 10.0.20.1 : le paquet partait par la passerelle
   par défaut du Wi-Fi, et le pare-feu n'avait rien journalisé.
   Forcer l'adresse source (`ping -S 10.0.20.100 192.168.100.10`) ne suffit pas : Windows refuse l'envoi
   (« General failure »), car aucune route de l'interface host-only ne couvre 192.168.100.0/24.
   Solution : route **temporaire** `route add 192.168.100.0 mask 255.255.255.0 10.0.20.1` (sans `-p`, donc non persistante).
   La session n'ayant pas les droits administrateur, le script [`temp_route.ps1`](../../lab/opnsense/etat-A/scripts/temp_route.ps1)
   est lancé via l'invite UAC. Il ajoute la route, attend la fin du test (10 min maximum), puis la supprime,
   même en cas d'interruption. Journal : [`preuves/temp-route-log.txt`](../../lab/opnsense/etat-A/preuves/temp-route-log.txt).
6. **Captures de la page des règles.** Changer seulement le `#interface=` de l'URL ne recharge pas la page.
   La grille (Tabulator) défile en interne, ce qui masquait l'anti-lockout et les règles LAN.
   Solution : rechargement complet entre chaque capture, puis fenêtre plus haute pour la page LAN,
   avec le groupe *Automatically generated rules* déplié.
7. **Horloge du pare-feu fausse.** VirtualBox fournit à la VM une horloge matérielle à l'heure locale
   du PC (`rtcuseutc="off"`), alors que FreeBSD la lit comme de l'UTC : la VM a donc environ une heure d'avance.
   ntpd ne peut pas corriger, car le WAN n'a pas de passerelle et donc aucun serveur NTP en amont.
   Le 4 décembre à 11:12 (heure de Tunis), le pare-feu affichait 12:08.
   Les horodatages du journal et de la capture 07 ont donc environ une heure d'avance.
   De plus, le 6 décembre, après une mise en veille du PC, l'horloge était restée au 4 décembre.
   Le filtrage n'est pas affecté.
   Correction (VM éteinte) : `VBoxManage modifyvm OPNsense --rtc-use-utc on`. À faire avant la campagne de tests.

## 4.10 Remarques pour l'analyse (limites de l'état A)

- **DMZ → LAN** : la base de données est sur le LAN. La règle DMZ 210 ouvre donc un flux de la DMZ vers le LAN.
  Si le serveur web est compromis, l'attaquant atteint directement un hôte du LAN sur le port 3306.
- **LAN plat** : à l'intérieur du LAN, les machines se parlent sans passer par le pare-feu
  (PC employé 2 → base de données, par exemple). Aucune règle ne peut l'empêcher dans l'état A.
- **Anti-lockout** : il autorise *tout* le LAN, et pas seulement ADMIN_PC, à joindre la GUI et le SSH du pare-feu.
- **Pas de NAT** : la règle WAN fonctionne par routage pur. Les hôtes du réseau 192.168.100.0/24
  doivent avoir une route vers 10.0.10.0/24 via 192.168.100.1 (c'est leur passerelle par défaut dans le labo).
- **Journalisation de toutes les règles** : pratique pour le labo, mais elle génère beaucoup d'entrées
  (diffusions du PC Windows sur le LAN, par exemple).
- Le certificat de la GUI porte toujours l'ancien nom `OPNsense.internal`. Il n'a pas été régénéré.
