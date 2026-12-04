# Guide pas à pas – mettre Suricata (P4) en place dans le labo

> **Pour qui** : la personne qui a les mains sur le labo (P3).
> **Durée** : environ 2 h la première fois.
> **Règle d'or** : une étape à la fois. Tu fais **Fais**, tu compares avec **Tu dois voir**. Si ce n'est pas pareil, tu vas à **Si ça rate** ou au tableau de dépannage en bas. Tu ne passes pas à l'étape suivante tant que la précédente n'est pas ✅.
> **Pas besoin de comprendre Suricata** pour suivre ce guide. Les explications sont dans les autres fichiers de `docs/04-ids-ips/`.

Coche au fur et à mesure : `[ ]` → `[x]`.

> ⚡ **Raccourci (OPNsense ≥ 26.7, testé le 2026-12-03)** : les étapes 5 à 10 et 14 se font sans l'interface web :
> `cd /root/p4 && sh installer_p4.sh tout B ips && php configurer_monit.php /root/p4/sante_monit.sh && configctl template reload OPNsense/Monit && configctl monit restart`.
> Sans Internet, copier aussi `etopen-emerging.rules.tar.gz` (5 catégories ET Open) dans `/root/p4/`. Sur 26.7, l'étape 7 écrit `conf.d/projet6.yaml` (et non `custom.yaml`), et `emerging-policy` est remplacée par `emerging-info`.

---

## Avant de commencer – ce qu'il te faut

- [ ] OPNsense fonctionne en **état B** (tes VLAN/segments, ta matrice de flux, WireGuard).
- [ ] Tu as la **console** d'OPNsense dans Proxmox/GNS3 (l'écran noir avec le menu 0 à 13). Garde-la ouverte : c'est ta roue de secours.
- [ ] Tu as l'**interface web** d'OPNsense ouverte dans un navigateur.
- [ ] Tu as ce dépôt Git sur ton PC.
- [ ] Les VM Attaquant, Client externe, PC employé 2 et Serveur web sont allumées.
- [ ] L'heure est juste partout (NTP sur OPNsense).

📸 **Preuves** : à chaque 📸, fais une capture d'écran et range-la dans un dossier `preuves-p4/` avec le numéro de l'étape dans le nom (ex. `etape05-settings.png`). Tu enverras ce dossier à P4 à la fin.

---

## Étape 1 – Noter les versions

**Fais** : dans la console OPNsense, tape `8` (Shell), puis :

```sh
opnsense-version
suricata -V
```

**Tu dois voir** : deux lignes du style `OPNsense 25.7…` et `This is Suricata version 7.0.…`.

📸 ou recopie les deux lignes dans `preuves-p4/versions.txt`.

- [ ] Fait

---

## Étape 2 – Désactiver le « déchargement » des cartes réseau

C'est obligatoire pour que Suricata puisse bloquer (mode IPS).

**Fais** (interface web) :
1. Menu **Interfaces → Settings**.
2. Coche **Disable** pour : **Hardware CRC**, **Hardware TSO**, **Hardware LRO**.
3. **VLAN Hardware Filtering** : choisis **Disable**.
4. **Save** en bas.
5. **Power → Reboot**, puis attends que l'interface web revienne.

**Tu dois voir** : après redémarrage, les trois cases sont toujours cochées.

📸 `etape02-offloading.png`

- [ ] Fait

---

## Étape 3 – Préparer le paquet de fichiers P4 (sur TON PC)

**Fais** : à la racine du dépôt, sur ton PC :

```sh
git pull
sh suricata/tools/empaqueter_p4.sh
```

**Tu dois voir** : `OK -> …/p4.tar.gz (18 fichiers)`.

**Si ça rate** : `python3: not found` → installe Python 3 sur ton PC. Ou bien lance la commande depuis le poste admin (Linux), qui a Python.

- [ ] Fait

---

## Étape 4 – Copier le paquet sur OPNsense

Il faut SSH sur OPNsense.

**Fais** :
1. Interface web : **System → Settings → Administration → Secure Shell** : coche **Enable Secure Shell**, **Permit root user login**, **Permit password login**. **Save**.
2. Depuis une machine qui peut joindre OPNsense (le **poste admin** 10.0.23.100 par exemple, en visant **10.0.23.1**) :

```sh
scp p4.tar.gz root@10.0.23.1:/root/
```

3. Dans le shell d'OPNsense (console, option 8, ou `ssh root@10.0.23.1`) :

```sh
mkdir -p /root/p4 && tar -xzf /root/p4.tar.gz -C /root/p4 && ls /root/p4
```

**Tu dois voir** : une liste avec `installer_p4.sh`, `vars-etat-B.yaml`, `rules`…

**Si ça rate** : `Connection refused` ou `timed out` → ta matrice bloque Admin → pare-feu en TCP 22. Ajoute une règle temporaire sur l'interface Admin : source 10.0.23.100, destination « This Firewall », TCP 22. Retire-la à la fin du guide.

- [ ] Fait

---

## Étape 5 – Activer les règles ET Open

**Fais** (interface web) :
1. **Services → Intrusion Detection → Administration**, onglet **Download**.
2. Dans la recherche, tape `emerging-` puis coche **exactement** ces 5 lignes (toutes « ET open ») :
   - `emerging-scan`
   - `emerging-dos`
   - `emerging-web_server`
   - `emerging-exploit`
   - `emerging-policy`
3. Bouton **Enable selected**.
4. Bouton **Download & Update Rules**, puis attends.

**Tu dois voir** : une date dans la colonne « last updated » des 5 lignes.

**Ne fais pas** : n'active pas d'autres catégories et ne touche pas à l'onglet *Policy*.

📸 `etape05-download.png`

- [ ] Fait

---

## Étape 6 – Réglages généraux de Suricata

**Fais** : onglet **Settings**, bascule en **advanced mode** (petit interrupteur en haut à gauche du formulaire).

| Champ | Mets |
|---|---|
| Enabled | ✅ |
| IPS mode | ✅ |
| Promiscuous mode | ❌ |
| Pattern matcher | **Hyperscan** s'il existe, sinon **Aho-Corasick** |
| Interfaces | **WAN, DMZ, Employés, Serveurs, Admin, WireGuard (wg0)** : les 6 |
| Home networks | `10.0.10.0/24,10.0.21.0/24,10.0.22.0/24,10.0.23.0/24,10.0.30.0/24` |
| Enable syslog alerts | ✅ |
| Enable eve syslog output | ✅ |
| Log rotate | Daily |
| Save logs | 7 |

Puis clique **Apply**.

**Tu dois voir** : en haut, « Intrusion Detection » passe au vert (running). Les sites marchent toujours : depuis le client externe, `curl http://10.0.10.10/` répond.

**Si ça rate** :
- Plus rien ne passe sur le réseau → décoche **IPS mode**, **Apply**, puis note-le pour P4. On continue en mode IDS : c'est le repli prévu, tout le reste du guide reste valable.
- Une interface manque dans la liste → elle n'est pas « assignée » dans OPNsense. Assigne-la, puis reviens.

📸 `etape06-settings.png` (tout le formulaire)

- [ ] Fait

---

## Étape 7 – Installer la config P4 (variables + statistiques)

**Fais** (shell OPNsense) :

```sh
cd /root/p4
sh installer_p4.sh config B
```

**Tu dois voir** : le script travaille environ 30 s puis affiche des lignes `OK …` et, à la fin, `== 0 échec(s) ==`.

**Si ça rate** :
- `ATTENTION : … n'inclut pas custom.yaml` → dépannage **D3**.
- Une ligne `ECHEC  community-id absent` → c'est normal ici, c'est l'objet de l'étape 8.
- Une ligne `ECHEC  … déchargement encore actif` → refais l'étape 2 (et le reboot).
- Une ligne `ECHEC  variable …` → dépannage **D3**.
- D'autres `ECHEC` → copie toute la sortie dans `preuves-p4/etape07.txt` et envoie-la à P4.

📸 `etape07.txt` : copie toute la sortie (sélectionne le texte, colle-le dans un fichier).

- [ ] Fait

---

## Étape 8 – Activer le Community ID (pour P8)

Si l'étape 7 n'a donné **aucun** `ECHEC community-id`, saute cette étape.

**Fais** :

```sh
sh installer_p4.sh config B --eve
```

**Tu dois voir** : `== 0 échec(s) ==`.

**Puis vérifie que les journaux arrivent toujours** :

```sh
tail -n 3 /var/log/suricata/eve.json
```

→ des lignes JSON récentes (l'heure est celle d'il y a quelques secondes).

**Si ça rate** (`eve.json` ne bouge plus, ou erreurs) → reviens en arrière :

```sh
sh installer_p4.sh config B
```

et dis à P4/P8 : « Community ID impossible, P8 le recalcule avec `community_id.py` ». Ce n'est pas bloquant.

- [ ] Fait (ou sauté)

---

## Étape 9 – Charger les règles du projet (une règle par attaque)

**Fais** (shell OPNsense) :

```sh
sh installer_p4.sh regles
```

Le script attend. **Pendant qu'il attend**, dans l'interface web :
1. **Services → Intrusion Detection → Administration → Download**
2. **F5** pour recharger la page.
3. Coche la ligne **`projet6/p5-local.rules`**, puis **Enable selected**.
4. **Download & Update Rules**, puis attends la date dans « last updated ».
5. Reviens dans le shell et appuie sur **Entrée**.

**Tu dois voir** : `OK : les règles du projet sont installées.` Le script réapplique ensuite la config de l'étape 7 et finit par `== 0 échec(s) ==`.

**Si ça rate** : la ligne `projet6` n'apparaît pas → dépannage **D4**.

📸 `etape09-download-projet6.png`

- [ ] Fait

---

## Étape 10 – Contrôle complet

**Fais** :

```sh
sh installer_p4.sh etat
```

**Tu dois voir** :
- `OK     mode IPS (netmap)` (ou `AVERT mode IDS` si tu as dû désactiver l'IPS à l'étape 6) ;
- `OK     6 interface(s) inspectée(s)` ;
- `== 0 échec(s) ==` ;
- une dernière ligne `{"etat": "SAIN", …}`.

📸 `etape10.txt` (copie de la sortie)

- [ ] Fait

---

## Étape 11 – Test : le trafic normal ne déclenche rien

**Avant** : la réponse automatique de P5 doit être **arrêtée** pendant les étapes 11 à 13 (demande à P5, ou ne l'installe pas encore).

**Fais** :
1. Copie `suricata/tools/test_detection.sh` sur le **Client externe**, l'**Attaquant** et le **PC employé 2** (clé USB, `scp`, ou copier-coller dans un éditeur).
2. Sur le **Client externe** :

```sh
sh test_detection.sh legitime
```

**Tu dois voir** : vingt fois `200`.

3. Sur OPNsense :

```sh
grep '"event_type":"alert"' /var/log/suricata/eve.json | grep -c 192.168.100.20
```

→ `0` (aucune alerte venant du client légitime).

**Si ça rate** : un nombre > 0 → envoie la sortie de `grep '"event_type":"alert"' /var/log/suricata/eve.json | grep 192.168.100.20 | tail -5` à P4 (c'est un faux positif à corriger).

- [ ] Fait

---

## Étape 12 – Test : les attaques depuis le WAN sont détectées et bloquées

⚠ **Labo isolé uniquement.**

**Fais** : sur l'**Attaquant** :

```sh
sudo sh test_detection.sh wan
```

Puis sur OPNsense :

```sh
python3 /root/p4/valider_eve.py /var/log/suricata/eve.json | grep -E 'alertes par|CONFORME'
```

**Tu dois voir** : dans `alertes par SID`, au moins **1000001, 1000004, 1000005, 1000006, 1000008, 1000009** ; dans `alertes par action`, des `blocked` ; et `CONFORME`.

Preuve « bloqué » en une ligne :

```sh
grep '"signature_id":1000004' /var/log/suricata/eve.json | tail -1 | python3 -m json.tool
```

→ `"action": "blocked"`.

**Si ça rate** :
- Tout est `allowed`, rien n'est `blocked` → Suricata est en mode IDS. Normal si tu as désactivé l'IPS à l'étape 6 ; sinon dépannage **D5**.
- 1000008 et 1000009 manquent → le site n'écoute pas sur le port 80, ou le test HTTP n'est pas passé. Vérifie `curl http://10.0.10.10/` depuis l'Attaquant.
- Aucune alerte du tout → dépannage **D4** (règles du projet pas chargées).

📸 `etape12.txt` (les deux sorties)

- [ ] Fait

---

## Étape 13 – Test : le mouvement latéral est détecté (état B)

**Fais** : sur le **PC employé 2** (10.0.21.11) :

```sh
sh test_detection.sh employe
```

(les `nc` échouent : c'est normal, le pare-feu bloque). Puis sur OPNsense, la même commande `valider_eve.py` qu'à l'étape 12.

**Tu dois voir** : **1000003, 1000010, 1000011, 1000018** en plus.

📸 `etape13.txt`

- [ ] Fait

---

## Étape 14 – Surveillance automatique (Monit)

**Fais** (interface web), **Services → Monit → Settings** :
1. Onglet **Service Tests Settings** → **+** : Name `CodeRetourNonNul`, Condition `status != 0`, Action `Alert`. **Save**.
2. Onglet **Service Settings** → **+** :
   - Name : `suricata_sante`
   - Type : **Custom**
   - Path : `/usr/local/bin/python3 /root/p4/surveiller_suricata.py --once`
   - Tests : `CodeRetourNonNul`
   - **Save**.
3. Onglet **General Settings** : **Enable Monit** ✅, Polling interval `30`. **Apply**.

**Tu dois voir** : dans **Services → Monit → Status**, `suricata_sante` est **OK**.

📸 `etape14-monit.png`

- [ ] Fait

---

## Étape 15 – Test de panne F1 (avec P6 si possible, 10 min)

**Fais** :
1. Sur le **Client externe**, laisse tourner :

```sh
while :; do curl -s -o /dev/null -w '%{http_code} ' http://10.0.10.10/; sleep 1; done
```

2. Sur OPNsense : note l'heure (`date`), puis arrête Suricata :

```sh
date; configctl ids stop
```

3. Attends **60 secondes**. Regarde le client externe et Monit.
4. Relance :

```sh
date; configctl ids start
```

**Tu dois voir** :
- le client externe affiche **toujours `200`** pendant la panne (le site reste disponible) ;
- Monit passe `suricata_sante` en **échec** après environ 30 à 60 s, puis revient à OK après la relance.

Puis :

```sh
python3 /root/p4/valider_eve.py /var/log/suricata/eve.json | grep TROU
```

→ une ligne `TROU stats > 30 s` d'environ 60 s.

**Si ça rate** : le client affiche `000` pendant la panne → le trafic est coupé (fail-closed). Relance tout de suite avec `configctl ids start`, puis note-le pour P4 : c'est un **résultat important** pour le rapport, pas une faute de ta part.

📸 `etape15.txt` (heures, sortie TROU, capture de Monit)

- [ ] Fait

---

## Étape 16 – Mesures de performance (avec P7)

Suis [`07-performance.md`](07-performance.md) § 7.3. En bref, il faut déposer `perf-10M.bin` sur le serveur web, puis :
- sur le **Client externe** : `sh mesure_perf.sh B ips-off 200`, puis la même chose avec `ips-on` après avoir activé IPS mode ;
- en même temps, sur OPNsense : `sh /root/p4/collecter_charge.sh B ips-off 120` (puis `ips-on`).

Donne les fichiers `.csv` à P7.

- [ ] Fait

---

## Étape 17 – (Seulement si P1 le demande) Mesure « A + IDS »

En état A : même chose, mais à l'étape 6 les interfaces sont **WAN, DMZ, LAN** et Home networks vaut `10.0.10.0/24,10.0.20.0/24`. À l'étape 7, lance `sh installer_p4.sh config A`. Sinon, en état A de référence, **désactive Suricata** (Settings → Enabled ❌ → Apply).

- [ ] Fait / pas demandé

---

## Fin – ce que tu renvoies à P4

- [ ] le dossier `preuves-p4/` (captures + fichiers `.txt` des étapes 1, 2, 5, 6, 7, 9, 10, 12, 13, 14, 15) ;
- [ ] une copie de `/var/log/suricata/eve.json` **prise juste après l'étape 13** :
  `cp /var/log/suricata/eve.json /root/eve-tests-B.json`, puis récupère le fichier par `scp root@10.0.23.1:/root/eve-tests-B.json .` ;
- [ ] la liste de ce qui a raté (mode IDS au lieu d'IPS ? Community ID ? fail-closed ?) : même un « ça n'a pas marché » est utile au rapport ;
- [ ] si tu as ajouté la règle SSH temporaire à l'étape 4, **supprime-la**.

**Important, à garder en tête** : après **chaque** clic sur **Apply** dans *Intrusion Detection* (et après chaque mise à jour d'OPNsense), relance :

```sh
sh /root/p4/installer_p4.sh config B     # (ajoute --eve si tu l'as utilisé à l'étape 8)
```

OPNsense réécrit sa configuration, et ça remet la nôtre.

---

## Dépannage

| Code | Symptôme | Quoi faire |
|---|---|---|
| **D1** | Plus rien ne passe après *Apply* en IPS | Console OPNsense, option 8 : `configctl ids stop` → le trafic revient. Puis interface web : décoche **IPS mode**, **Apply** (repli IDS). Préviens P4. |
| **D2** | Je ne peux plus ouvrir l'interface web | Console OPNsense → option 8 → `configctl ids stop`. Si ça ne suffit pas : option **5** (reboot). |
| **D3** | « n'inclut pas custom.yaml » ou `ECHEC variable …` | Envoie à P4 la sortie de `grep -n include /usr/local/etc/suricata/suricata.yaml` et de `ls /usr/local/etc/suricata/`. Continue le guide en attendant : les règles ET Open marchent quand même. |
| **D4** | `projet6` absent de l'onglet Download, ou « règles introuvables » | Vérifie que le fichier existe : `ls /usr/local/opnsense/scripts/suricata/metadata/rules/`. Il doit y avoir `projet6-local.xml` à côté d'autres `.xml`. Si oui : refais l'étape 9 en rechargeant la page avec Ctrl+F5. Sinon : envoie la sortie de `ls` à P4. |
| **D5** | IPS coché mais tout est `allowed` | `ps ax \| grep suricata` : s'il y a `--pcap` au lieu de `--netmap`, l'IPS n'est pas actif. Refais l'étape 2 (reboot compris) puis **Apply**. Si ça ne change rien : repli IDS, préviens P4. |
| **D6** | `ECHEC … déchargement encore actif (TSO4 …)` | Étape 2, **puis reboot**. Si ça persiste sur une interface virtio (`vtnet`), demande à P1 de passer la carte de la VM en **e1000**. |
| **D7** | `aucun stats depuis > 30 s` alors que Suricata tourne | `tail -n 20 /var/log/suricata/suricata.log` → envoie à P4. Relance `configctl ids restart`. |
| **D8** | Tout est cassé, je veux revenir à zéro | `sh /root/p4/installer_p4.sh annuler`, puis interface web : décoche *Enabled*, **Apply**. Le pare-feu redevient comme avant le guide. |

Pas d'inquiétude : rien dans ce guide ne touche à **tes** règles de pare-feu ni à WireGuard. En cas de souci, la commande `configctl ids stop` rétablit toujours le trafic.
