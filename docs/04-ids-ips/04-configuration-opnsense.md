# 4. Déploiement et configuration de Suricata sur OPNsense (P4)

> Rapport : section **4.3 Déploiement de Suricata**.
> Fichiers : [`suricata/config/`](../../suricata/config/) · contrôle : `suricata/tools/verifier_config_opnsense.sh`.
> Prérequis : OPNsense installé et l'état A (P2) ou B (P3) configuré, NTP actif sur OPNsense.

> **Version courte et automatisée** : [`GUIDE-P3-PAS-A-PAS.md`](GUIDE-P3-PAS-A-PAS.md). `suricata/tools/installer_p4.sh` fait les étapes 4 et 5 ci-dessous. Ce document-ci explique le détail de ce qu'il fait.

Chaque étape se termine par une **preuve** à conserver (capture d'écran ou sortie de commande) dans `resultats/` ou en annexe du rapport.

> **OPNsense 26.7 / Suricata 8 (labo du 2026-12-03)** : toute cette procédure est automatisée par
> `sh installer_p4.sh tout B ips` (réglages via le modèle MVC, règles ET Open en miroir local, `conf.d/projet6.yaml`, contrôle).
> Sur cette version, `custom.yaml` n'est plus inclus : la config du projet va dans `/usr/local/etc/suricata/conf.d/projet6.yaml`
> (inclus automatiquement, survit aux *Apply*), et la liste `outputs` est **complétée** à partir de celle d'OPNsense
> (Suricata remplace la liste entière lors d'un `include`). Les étapes manuelles ci-dessous restent valables pour les versions plus anciennes.

## Étape 0 – Noter les versions

```sh
opnsense-version            # ex. OPNsense 25.x
suricata -V                 # ex. 7.0.x  (décide JA4 : oui si >= 7.0.4 ; sinon JA3 seul)
```
→ Reporter dans `lab/inventaire.md` (P1) et dans le protocole de P6 : les mesures A et B doivent utiliser **les mêmes versions**.

## Étape 1 – Déchargement matériel (prérequis IPS)

*Interfaces → Settings* : cocher **Disable** pour *Hardware CRC*, *Hardware TSO*, *Hardware LRO* ; *VLAN Hardware Filtering* = **Disable**. **Redémarrer.**
Preuve : `ifconfig vtnet0 | grep options` ne contient plus `TXCSUM`, `TSO4`, `LRO`. Détails et choix de carte virtuelle : [`ips-netmap.md`](../../suricata/config/ips-netmap.md).

## Étape 2 – Jeux de règles

*Services → Intrusion Detection → Administration → Download* : activer **ET open** → `emerging-scan`, `emerging-dos`, `emerging-web_server`, `emerging-exploit`, `emerging-policy` ; **Download & Update Rules**. Pas de mise à jour planifiée pendant la campagne. Liste justifiée : [`categories-et-open.md`](../../suricata/config/categories-et-open.md).

Règles locales (fichier de P5) : voir étape 5.

## Étape 3 – Paramètres généraux

*Administration → Settings* (mode avancé) :

| Champ | État B | État A (mesure « A + IDS » seulement) |
|---|---|---|
| Enabled | ✔ | ✔ |
| IPS mode | ✔ | ✔ |
| Promiscuous mode | ✘ | ✘ |
| Pattern matcher | Hyperscan si disponible | idem |
| Interfaces | WAN, DMZ, Employés, Serveurs, Admin, WireGuard | WAN, DMZ, LAN |
| Home networks | 10.0.10.0/24, 10.0.21.0/24, 10.0.22.0/24, 10.0.23.0/24, 10.0.30.0/24 | 10.0.10.0/24, 10.0.20.0/24 |
| Enable syslog alerts | ✔ | ✔ |
| Enable eve syslog output | ✔ si P8 collecte par syslog | idem |
| Log rotate / Save logs | Daily / 7 | idem |

**Apply.**

## Étape 4 – Variables d'adresses et sortie eve.json (custom.yaml)

L'interface graphique ne permet de saisir que `HOME_NET`. Les autres variables (`EMP_NET`, `SRV_NET`, `ADM_NET`, `WG_NET`, `HTTP_SERVERS`, `SQL_SERVERS`, `FW_ADDRS`…) et les réglages Community ID / stats sont chargés par un fichier `custom.yaml`. OPNsense régénère `suricata.yaml` à chaque *Apply*, mais le modèle inclut `custom.yaml` s'il existe.

```sh
# 1. vérifier que le suricata.yaml généré inclut custom.yaml (sinon : voir « Repli » ci-dessous)
grep -n 'custom.yaml' /usr/local/etc/suricata/suricata.yaml

# 2. composer custom.yaml à partir des fichiers du dépôt (copiés sur OPNsense, ex. dans /root/p4/)
ETAT=B   # ou A
{ cat /root/p4/vars-etat-$ETAT.yaml;
  sed -n '/^stats:/,$p' /root/p4/eve-log.yaml | grep -v '^%YAML' ; } > /usr/local/etc/suricata/custom.yaml

# 3. redémarrer Suricata puis contrôler
configctl ids restart
sh /root/p4/verifier_config_opnsense.sh $ETAT --test
```

> La commande ne garde que l'en-tête `%YAML 1.1` / `---` du fichier de variables : `custom.yaml` n'en a qu'un, comme Suricata l'exige.
>
> ⚠ La liste `outputs` de `custom.yaml` **remplace** celle du modèle. Si les journaux disparaissent après *Apply*, retirer le bloc `outputs:` de `custom.yaml`. Régler ensuite les types eve dans l'interface graphique (*eve log* : alert, flow, tls, stats si proposés) et laisser P8 recalculer le Community ID avec `community_id.py` (contrat § 5.5).

**Changer d'état (A ↔ B)** = régénérer `custom.yaml` avec l'autre fichier de variables, ajuster *Interfaces* et *Home networks* (étape 3), redémarrer, relancer le contrôle. **Aucune règle ne change.**

**Repli si `custom.yaml` n'est pas inclus** : écrire les règles locales sans variables propres au projet (adresses en clair) et le signaler dans la section 9 (la reproductibilité « une seule règle, deux jeux de variables » n'est alors plus démontrée).

## Étape 5 – Règles locales (avec P5)

OPNsense charge des jeux de règles décrits par un fichier XML de métadonnées dans `/usr/local/opnsense/scripts/suricata/metadata/rules/`. Modèle : [`suricata/config/opnsense-regles-locales.xml.example`](../../suricata/config/opnsense-regles-locales.xml.example). Le fichier `p5-local.rules` est servi par HTTP sur OPNsense lui-même (127.0.0.1:8000, `installer_p4.sh regles`), puis il apparaît dans *Download* comme les catégories ET Open.

Avant chargement : `python3 suricata/tools/lint_regles.py suricata/rules/p5-local.rules` (0 erreur). Après chargement : `verifier_config_opnsense.sh --test` (`suricata -T` valide règles + variables).

## Étape 6 – Contrôle final et preuves

```sh
sh /root/p4/verifier_config_opnsense.sh B --test          # 0 ECHEC attendu
python3 /root/p4/surveiller_suricata.py --once             # {"etat": "SAIN", …}
```

Test fonctionnel minimal depuis l'Attaquant (labo isolé uniquement) :

```sh
sudo nmap -sN -Pn -p 22 10.0.10.10        # attendu : SID 1000004, "action":"blocked"
```

```sh
grep '"signature_id":1000004' /var/log/suricata/eve.json | tail -1 | python3 -m json.tool
python3 /root/p4/valider_eve.py /var/log/suricata/eve.json    # CONFORME
```

Preuves à joindre à 4.3 : capture des écrans *Settings* et *Download*, sortie de `verifier_config_opnsense.sh`, une alerte `blocked` formatée, extrait `stats` avec `kernel_drops`.

## Étape 7 – Supervision (avec P8)

- Monit d'OPNsense (*Services → Monit*) : ajouter un test *Custom* qui exécute `python3 /root/p4/surveiller_suricata.py --once` toutes les 30 s ; code ≠ 0 ⇒ alerte. Ou bien P8 applique la même règle (« pas de `stats` depuis 30 s ») dans Grafana.
- Optionnel : `surveiller_suricata.py --sortie /var/log/suricata/sante.json --syslog` en continu, collecté par P8 (événements `PANNE`, `RETABLI`, `PERTES`).

## Récapitulatif des fichiers fournis

| Fichier | Rôle |
|---|---|
| `suricata/config/vars-etat-A.yaml`, `vars-etat-B.yaml` | variables d'adresses (seule différence entre A et B) |
| `suricata/config/eve-log.yaml` | sortie eve.json de référence (contrat) |
| `suricata/config/categories-et-open.md` | catégories ET Open retenues et exclues |
| `suricata/config/ips-netmap.md` | prérequis IPS, vérification, repli IDS |
| `suricata/config/opnsense-regles-locales.xml.example` | chargement des règles locales dans OPNsense |
| `suricata/tools/verifier_config_opnsense.sh` | contrôle de la configuration effective |
