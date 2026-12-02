# Mode IPS via netmap – mise en œuvre et repli (P4)

> Décision (point de cohérence 7, avec P5) : **mode IPS en ligne (netmap)**, action `drop` réservée à 5 signatures de très haute confiance, tout le reste en `alert`.
> Repli si netmap échoue dans le labo : **mode IDS** (pcap), blocage assuré par la réponse automatique de P5.

## 1. Prérequis (à faire AVANT d'activer l'IPS)

| # | Réglage OPNsense | Où | Valeur |
|---|---|---|---|
| 1 | Hardware CRC | *Interfaces → Settings* | **Disable** coché |
| 2 | Hardware TSO | *Interfaces → Settings* | **Disable** coché |
| 3 | Hardware LRO | *Interfaces → Settings* | **Disable** coché |
| 4 | VLAN Hardware Filtering | *Interfaces → Settings* | **Disable** |
| 5 | Redémarrage | *Power → Reboot* | obligatoire après 1–4 |

Pourquoi : netmap prend les trames **avant** la pile réseau. Avec TSO/LRO, la carte fusionne ou découpe les segments TCP et Suricata voit des paquets qui n'existent pas sur le fil (ou des sommes de contrôle fausses) : faux positifs, réassemblage cassé, voire perte de trafic.

### Cartes virtuelles (Proxmox / GNS3)

- **Recommandation P4 : un réseau virtuel (une carte) par segment plutôt que des VLAN** sur une seule carte. P3 l'autorise (« un VLAN peut être remplacé par un réseau virtuel distinct ») et c'est la configuration la plus sûre pour netmap : en mode IPS, netmap s'attache à l'interface physique ; sur des sous-interfaces VLAN, le comportement dépend de la version et doit être vérifié.
- Modèle de carte : tester d'abord **virtio (vtnet)** avec le déchargement désactivé ; en cas de pertes ou de blocage, passer en **e1000 (em)**, qui a un pilote netmap natif.
- Consigner le modèle de carte retenu dans `lab/inventaire.md` (P1).

## 2. Activation

*Services → Intrusion Detection → Administration → Settings* (mode avancé) :

| Champ | Valeur | Remarque |
|---|---|---|
| Enabled | ✔ | |
| IPS mode | ✔ | global à toutes les interfaces : la granularité est l'action de chaque règle |
| Promiscuous mode | ✘ | inutile : OPNsense est la passerelle de chaque segment |
| Pattern matcher | Hyperscan si proposé, sinon Aho-Corasick | noter le choix (impact CPU, section 8.3) |
| Interfaces | État B : WAN, DMZ, Employés, Serveurs, Admin, WireGuard (wg0) — État A : WAN, DMZ, LAN | voir `docs/04-ids-ips/01-placement.md` |
| Home networks | valeur de `HOME_NET` de `vars-etat-A.yaml` / `vars-etat-B.yaml` | identique au fichier de variables |
| Enable syslog alerts | ✔ | copie syslog pour P8 en plus d'eve.json |
| Enable eve syslog output | ✔ si P8 collecte par syslog | sinon P8 lit le fichier |
| Log rotate | Daily, garder ≥ 7 fichiers | P5 lit en suivant la rotation |

Puis **Apply** et contrôle : `sh suricata/tools/verifier_config_opnsense.sh`.

## 3. Vérifier que l'IPS bloque vraiment

Depuis l'Attaquant (lab uniquement) :

```sh
# 1 sonde NULL -> règle 1000004 (drop au premier paquet)
sudo nmap -sN -p 22 -Pn 10.0.10.10
```

Sur OPNsense :

```sh
grep '"signature_id":1000004' /var/log/suricata/eve.json | tail -1 | python3 -m json.tool
# attendu : "action": "blocked"   (mode IPS effectif)
#           "action": "allowed"   => Suricata est en IDS (netmap inactif) -> voir § 4
```

## 4. Repli : mode IDS

Symptômes qui déclenchent le repli : interfaces qui ne passent plus de trafic après *Apply*, `capture.kernel_drops` qui croît en continu (`suricata/tools/surveiller_suricata.py`), `"action":"allowed"` sur une règle `drop`, ou message `netmap` d'erreur dans `/var/log/suricata/suricata.log`.

1. Décocher **IPS mode**, *Apply* → Suricata passe en pcap (IDS) : les règles `drop` sont alors traitées comme `alert` (`"action":"allowed"`).
2. P5 ajoute les 5 SID `drop` à sa liste de quarantaine immédiate : le blocage est fait par l'alias `QUARANTAINE` (≈ MTTR de P5, objectif < 5 s) au lieu d'être en ligne (≈ 0 s).
3. Consigner le repli dans `resultats/` et dans la section 9 (menace à la validité : le délai de blocage augmente, la détection est inchangée).

## 5. Comportement en panne

Voir [`docs/04-ids-ips/06-panne-degradation.md`](../../docs/04-ids-ips/06-panne-degradation.md) : un arrêt **propre** de Suricata libère netmap (fail-open) ; un Suricata **bloqué** peut retenir les paquets (fail-closed de fait). Test F1 à faire avec P6.
