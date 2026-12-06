# 6. Tests de l'état A (avec P6)

**Statut : prêt, pas encore lancé.** Le labo est construit et vérifié. La campagne de P6 a été essayée à blanc (`--dry`)
dans les VM : elle vise bien les adresses de l'état A. Les résultats iront dans [`resultats/etat-A/`](../../resultats/etat-A/)
et serviront à la comparaison état A / état B (section 8.2 du rapport).

Les scénarios, leurs scripts et le protocole sont ceux de P6 :
[`scenarios/catalogue-scenarios.md`](../../scenarios/catalogue-scenarios.md),
[`docs/06-validation/protocole.md`](../06-validation/protocole.md),
[`docs/06-validation/GUIDE-TESTEUR.md`](../06-validation/GUIDE-TESTEUR.md).

## 6.1 Les 4 tests demandés à P2 et leurs ID dans le catalogue

| Test | ID P6 | Depuis | Vers | Attendu état A |
|---|---|---|---|---|
| Accès au site web | **N1** | Client externe 192.168.100.20 | Serveur web 10.0.10.10 : 80/443 | Autorisé (règle WAN 10) |
| Scan de ports | **A1** | Attaquant 192.168.100.10 | Serveur web 10.0.10.10 | Seuls 80 et 443 répondent (WAN 10, puis WAN 20) |
| Brute force SSH | **A5** | Attaquant 192.168.100.10 | Serveur web 10.0.10.10 : 22 | Bloqué et journalisé (WAN 20) |
| PC piraté vers la base de données | **A4** | PC employé 2 10.0.20.11 | BD 10.0.20.50 : 3306 et 22 | Accès réussi, **aucune trace** dans le pare-feu (même réseau) |

Les autres scénarios du catalogue se lancent avec les mêmes commandes. Leurs résultats attendus sont dans
la [matrice des flux, § 2.4](02-matrice-flux-etat-A.md#24-résultats-attendus-des-scénarios-de-p6-dans-létat-a).

## 6.2 Préparation

1. **Corriger l'horloge du pare-feu** (sinon les journaux auront de mauvaises dates, voir [§ 4.9, problème 7](04-configuration-opnsense-etat-A.md#49-problèmes-rencontrés-et-solutions)) :
   ```powershell
   & "C:\Program Files\Oracle\VirtualBox\VBoxManage.exe" controlvm OPNsense acpipowerbutton   # attendre l'arrêt
   & "C:\Program Files\Oracle\VirtualBox\VBoxManage.exe" modifyvm OPNsense --rtc-use-utc on
   ```
2. **Démarrer le labo** : `powershell -File C:\P2-etatA\scripts\vms\lab.ps1 start`, puis attendre une minute.
3. **Copier les scripts de P6 dans les VM.** C'est déjà fait (`~/scenarios`) ; à refaire si P6 les modifie.
   Depuis Git Bash, à la racine du dépôt :
   ```bash
   for p in 2231 2232 2233 2234 2235; do
     scp -r -P $p -i C:/P2-etatA/id_ed25519_lab -o UserKnownHostsFile=C:/P2-etatA/known_hosts_vms scenarios lab@127.0.0.1:
   done
   ```
   Puis, dans chaque VM : `cd ~/scenarios && chmod +x *.sh */*.sh`.
4. **Se connecter aux VM** : console VirtualBox (*Afficher*, compte `lab`), ou SSH depuis le PC :
   `ssh -p 2232 -i C:\P2-etatA\id_ed25519_lab -o UserKnownHostsFile=C:\P2-etatA\known_hosts_vms lab@127.0.0.1`
   (ports : 2231 client externe, 2232 attaquant, 2233 serveur web, 2234 BD, 2235 PC employé 2).
5. **Vérifier les horloges** dans chaque VM et sur le pare-feu : `date +%Y-%m-%dT%H:%M:%S.%3N%:z`.
6. Ouvrir *Firewall > Log Files > Live View* sur https://10.0.20.1 et noter l'heure de début.

## 6.3 Une commande par VM

Dans `~/scenarios` de chaque VM. Les nominaux d'abord, les attaques ensuite (ordre du protocole).

| VM | Rôle P6 | Nominaux | Attaques |
|---|---|---|---|
| etatA-client-externe | `client_externe` | `ETAT=A ./campagne.sh client_externe nominal` (N1) | – |
| etatA-srv-web | `serveur_web` | `ETAT=A ./campagne.sh serveur_web nominal` (N2) | – |
| etatA-srv-bdd | `bd` | `ETAT=A ./campagne.sh bd nominal` (N6) | – |
| etatA-pc-employe2 | `pc2` | `ETAT=A ./campagne.sh pc2 nominal` (N5) | `ETAT=A ./campagne.sh pc2 attaques` (A3, A4) |
| etatA-attaquant | `attaquant` | – | `sudo env ETAT=A ./campagne.sh attaquant attaques` (A1, A2, A5, A6) |

Pour voir ce qui sera lancé sans rien exécuter, ajouter `--dry` à la fin de la commande.

**Machines absentes de ce labo :**
- **PC employé 1** (10.0.20.10) n'existe pas. N5 (PC2 → PC1) échouera donc : c'est un résultat à noter, pas une erreur du pare-feu.
  N3 (DNS et NTP vers le pare-feu) peut être lancé depuis le PC employé 2, qui est dans le même réseau :
  `ETAT=A PC1=10.0.20.11 ./campagne.sh pc1 nominal`.
- **Poste admin** : c'est le PC hôte Windows, qui ne lance pas les scripts bash. N7 se fait à la main,
  dans un PowerShell administrateur, avec une route temporaire vers la DMZ :
  ```powershell
  route add 10.0.10.0 mask 255.255.255.0 10.0.20.1
  Test-NetConnection 10.0.10.10 -Port 22          # attendu : TcpTestSucceeded = True (règle LAN 140)
  Test-NetConnection 10.0.20.50 -Port 22          # même réseau : passe sans le pare-feu
  route delete 10.0.10.0
  ```

## 6.4 Preuves à garder

1. **Vérité terrain** : le fichier `verite_<rôle>.csv` de chaque VM, à copier dans le dépôt :
   ```bash
   scp -P 2232 -i C:/P2-etatA/id_ed25519_lab -o UserKnownHostsFile=C:/P2-etatA/known_hosts_vms \
       lab@127.0.0.1:scenarios/verite_attaquant.csv resultats/etat-A/
   ```
2. **Journal du pare-feu** pendant la campagne :
   ```bash
   ssh -i C:/P2-etatA/id_ed25519_opnsense -o UserKnownHostsFile=C:/P2-etatA/known_hosts root@10.0.20.1 \
       "grep -E '192\.168\.100\.(10|20)|10\.0\.20\.11|10\.0\.10\.10' /var/log/filter/latest.log" > resultats/etat-A/filterlog-campagne.txt
   ```
3. **Captures** de *Live View* filtrées sur la source de chaque test (`src is 192.168.100.10`, etc.).
4. Pour A4 : la sortie du script (`BD:3306 ACCESSIBLE`…) **et** l'absence de ligne correspondante dans le journal du pare-feu.
   C'est l'absence de trace qui montre la limite de l'état A.

Complément possible, hors catalogue : un brute force SSH **interne**, depuis le PC employé 2 vers la BD,
`hydra -L ~/users.txt -P ~/wordlist.txt -t 4 ssh://10.0.20.50`.
Les essais atteignent le serveur SSH sans passer par le pare-feu. Ils ne sont visibles que sur la BD :
`sudo journalctl -u ssh --since "-15min" | grep -c "Failed password"`.

## 6.5 Tableau à remplir pour la section 8.2

| ID | Test | Attendu (état A) | Obtenu | Journalisé par le pare-feu | Détecté comme attaque |
|---|---|---|---|---|---|
| N1 | Accès au site web | Autorisé | | Oui (pass) | – |
| N2 | Site → base de données | Autorisé | | Oui (pass) | – |
| A1 | Scan de ports | 80/443 ouverts, le reste filtré | | Oui (block) | Non (pas d'IDS) |
| A2 | Inondation SYN | Service dégradé | | Oui (pass) | Non |
| A3 | Tunnel DNS | Passe | | Oui (pass) | Non |
| A4 | PC piraté → BD | Accès réussi | | **Non** (même réseau) | Non |
| A5 | Brute force SSH depuis le WAN | Bloqué | | Oui (block) | Non |
| A6 | Attaques web | Passe | | Oui (pass) | Non |

**À retenir** : l'état A protège bien le **périmètre**, car tout ce qui vient du WAN est filtré, sauf le site web.
Il ne protège pas l'**intérieur** :
- le LAN est un seul réseau plat, où la base de données est joignable par n'importe quel poste ;
- la DMZ atteint le LAN sur le port 3306 ;
- aucune attaque n'est **détectée**, seulement filtrée.

C'est ce que l'état B corrige : segmentation Zero Trust (P3) et IDS/IPS Suricata (P4, P5).
