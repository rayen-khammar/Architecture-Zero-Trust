# 5. Contrat de sortie eve.json (P4 → P5, P7, P8)

> Rapport : section **4.3** (et entrée de 4.5, 4.6, 7.5).
> Diagramme : [`flux-eve-json.svg`](diagrams/flux-eve-json.svg).
> Vérification exécutable : `python3 suricata/tools/valider_eve.py <eve.json>` (code 0 = conforme).
> Échantillons conformes : [`suricata/samples/`](../../suricata/samples/).

## 5.1 Qui lit quoi (point de cohérence 3)

![Circulation d'eve.json](diagrams/flux-eve-json.svg)

| Lecteur | Copie lue | Mode |
|---|---|---|
| P5 – Réponse automatique | `/var/log/suricata/eve.json` **sur OPNsense** | en direct (tail, avec rotation) |
| P8 – Collecte centralisée | copie expédiée (syslog ou expéditeur de fichier) | en continu |
| P7 – Évaluation, assistant | **la copie centrale de P8** (jamais le fichier d'OPNsense) | après la campagne |

## 5.2 Champs garantis

| Champ | Type | Utilisé par | Pour quoi |
|---|---|---|---|
| `timestamp` | chaîne ISO 8601, µs, fuseau `+0100` | P5, P7, P8 | MTTD, MTTR, chronologie |
| `event_type` | `alert` · `flow` · `tls` · `stats` (+ `http`, `dns`, `anomaly`) | tous | filtrage |
| `src_ip`, `dest_ip`, `proto` | chaînes | P5, P8 | source à isoler, corrélation |
| `src_port`, `dest_port` | entiers (TCP/UDP) | P5, P8 | corrélation |
| `community_id` | `1:<base64>` (graine 0) | P8 | jointure avec Zeek `conn.log` |
| `flow_id` | entier | P8 | regrouper alert / flow / tls d'un même flux |
| `alert.signature_id`, `alert.rev`, `alert.signature` | entier, entier, chaîne | P5, P7 | règle et scénario |
| `alert.severity` | 1 (haute) … 3 (basse) | P5 | **décision de quarantaine** (1 = éligible) |
| `alert.action` | `allowed` \| `blocked` | P7 | taux de blocage en ligne |
| `alert.category` | chaîne (classtype) | P7, assistant | contexte |
| `flow.start`, `flow.end`, compteurs, `flow.alerted` | — | P7, P8 | volume de trafic légitime (TN, FPR) |
| `tls.version` (+ `tls.ja3.hash`, `tls.sni` si présent) | — | P8 | caractériser le HTTPS sans le déchiffrer |
| `stats.capture.kernel_packets`, `stats.capture.kernel_drops` | entiers cumulés | P7, P8 | **séparer une perte de paquets d'une règle absente** |
| `stats.uptime` | secondes | P8 | redémarrage de Suricata (repart de 0) |

Exemple (alerte bloquée, A1 – extrait de `suricata/samples/eve-etat-B-campagne.sample.json`, sous-objet `flow` omis) :

```json
{"timestamp":"2026-11-30T14:00:10.512000+0100","flow_id":1786390808164164,"in_iface":"vtnet0",
 "event_type":"alert","src_ip":"192.168.100.10","src_port":41234,"dest_ip":"10.0.10.10","dest_port":22,
 "proto":"TCP","community_id":"1:2BVuuZt3wHhk0MFofnc9tPtNHNQ=",
 "alert":{"action":"blocked","gid":1,"signature_id":1000001,"rev":2,
          "signature":"P4 A1 scan SYN depuis le WAN","category":"Attempted Information Leak","severity":1}}
```

## 5.3 Règles d'interprétation (à lire par P5, P7, P8)

1. **Format d'horodatage** : Suricata écrit `+0100` (sans deux-points) alors que `CONVENTIONS.md` impose `+01:00`. Les deux désignent le même instant ; tout lecteur doit accepter les deux (`suricata/tools/eve_contrat.py:lire_horodatage`). **Ne pas réécrire** eve.json (c'est une preuve).
2. **Une alerte = une règle qui correspond, pas une attaque.** Un scan produit plusieurs alertes (`detection_filter` alerte à chaque paquet au-delà du seuil). P7 regroupe par (scénario, source, fenêtre) avant de compter TP/FN.
3. `alert.action = "blocked"` ⇒ le paquet a été supprimé **en ligne** par Suricata. `"allowed"` ne veut pas dire « l'attaque a réussi » : le pare-feu ou la quarantaine ont pu bloquer ensuite.
4. **Après un `drop`**, les paquets suivants du même flux sont supprimés **sans nouvelle alerte** : ne pas conclure qu'une attaque s'est arrêtée parce que les alertes cessent.
5. `stats.capture.kernel_drops` qui augmente pendant une attaque ⇒ un FN peut venir d'une **perte de paquets** et non d'une règle manquante. P7 le signale dans la section 9.
6. `stats` absent depuis > 30 s ⇒ Suricata en panne (règle commune P4/P8, voir [`06-panne-degradation.md`](06-panne-degradation.md)).
7. Horloge : OPNsense est l'unique source NTP ; eve.json est écrit avec l'horloge d'OPNsense, la même que celle de la réponse automatique (MTTR cohérent, point 8).

## 5.4 Recommandations à P5 (pour que la quarantaine ne se retourne pas contre le réseau)

- **Jamais de quarantaine automatique** pour : les `.1` du pare-feu, 192.168.100.1, le serveur web 10.0.10.10, la BD (10.0.22.50 / 10.0.20.50), le poste admin (10.0.23.100 / 10.0.20.100), l'admin distant 10.0.30.2, le client externe 192.168.100.20.
- **Aucune quarantaine sur la catégorie `dos` ni sur le SID 1000002** : un attaquant qui usurpe 192.168.100.20 ferait isoler le client légitime (scénario A2).
- Décider sur `alert.severity = 1` **et** une liste de SID (double condition) : une règle ET Open de sévérité 1 inattendue ne doit pas déclencher seule une quarantaine.
- Disjoncteur : au-delà de 5 quarantaines par minute, notifier seulement (usurpation massive probable).

## 5.5 Configuration qui produit ce contrat

Référence : [`suricata/config/eve-log.yaml`](../../suricata/config/eve-log.yaml) : types `alert`, `flow`, `tls`, `stats` (+ `http`, `dns`, `ssh`, `anomaly`) ; `community-id: true` (graine 0) ; `stats.interval: 8` ; `payload: no`. JA3 activé ; JA4 si la version de Suricata d'OPNsense le permet.

Si `community-id` ne peut pas être activé dans OPNsense, P8 le recalcule à partir du quintuplet avec `suricata/tools/community_id.py` (vérifié sur les vecteurs officiels de la spécification). La jointure reste exacte.
