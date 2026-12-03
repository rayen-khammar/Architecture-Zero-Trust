# 3. Algorithme de Suricata (P4)

> Rapport : section **2.3** (fonctionnement) et **4.3**.
> Diagramme d'activité : [`activite-suricata.svg`](diagrams/activite-suricata.svg) (source `activite-suricata.drawio`).

## 3.1 Pseudo-code (traitement d'un paquet)

```
ALGORITHME Suricata_Traiter_Paquet(p, interface I)
  décoder p (Ethernet, IP, TCP/UDP/ICMP)
  f ← table_des_flux[(IP src, IP dst, port src, port dst, proto)]
  SI f absent ALORS
      créer f ; f.community_id ← hash(quintuplet)        // clé de jointure Zeek (P8)
  SI f.verdict = SUPPRIMER ALORS RETOURNER SUPPRIMER     // flux déjà condamné
  réassembler TCP ; identifier le protocole (HTTP, TLS + JA3, DNS, SSH)

  M ← ∅
  POUR CHAQUE règle r DANS préfiltre(p) :                // moteur multi-motifs
      SI conditions(r) vraies ET seuil(r) atteint ALORS M ← M ∪ {r}
  SI M = ∅ ALORS RETOURNER PASSER
  SI ∃ r ∈ M tel que r.action = pass ALORS RETOURNER PASSER   // sans alerte

  verdict ← PASSER
  POUR CHAQUE r DANS trier(M)                            // drop avant alert
      SI r.action = drop ET mode = IPS ALORS a ← "blocked" ; verdict ← SUPPRIMER
      SINON a ← "allowed"
      écrire_alerte(eve.json, r, p, f, a)                // AVANT le verdict
  SI verdict = SUPPRIMER ALORS f.verdict ← SUPPRIMER
  RETOURNER verdict
```

`seuil(r)` correspond aux mots-clés `detection_filter` (la règle ne correspond qu'à partir du N-ième paquet dans la fenêtre) et `threshold` (limite le nombre d'alertes). Ils transforment des SYN isolés en détection de scan.

### Correction par rapport à la première version du rôle P4

La version initiale écrivait aussi une alerte pour une règle `pass` et s'arrêtait au premier `drop`. Ce n'est pas le comportement de Suricata, et le pseudo-code ci-dessus est corrigé sur deux points :

- une règle `pass` correspondante **arrête l'inspection sans alerte** (ordre d'action par défaut : `pass` > `drop` > `reject` > `alert`) ;
- **toutes** les règles correspondantes du paquet sont journalisées, avec `alert.action = "blocked"` pour un `drop` en mode IPS et `"allowed"` sinon (même un `drop` en mode IDS).

## 3.2 Diagramme d'activité

![Diagramme d'activité de Suricata](diagrams/activite-suricata.svg)

## 3.3 Les trois propriétés qui comptent pour l'équipe

| Propriété | Conséquence | Qui en dépend |
|---|---|---|
| **Un flux supprimé l'est pour tous ses paquets suivants** | sous attaque, le coût par paquet devient très faible (un seul test de table) | P7 (charge CPU sous attaque, § 8.3) |
| **Les seuils transforment des événements isolés en détection** | 1 SYN = rien, 20 SYN en 5 s = scan ; règle de matrice sans seuil = 1 SYN suffit | P5 (seuils définitifs), P6 (paramètres d'attaque) |
| **L'alerte est écrite avant le verdict** | tout blocage laisse une preuve horodatée dans eve.json | P8 (forensique), P7 (MTTD) |

Enfin, netmap place Suricata **avant** le moteur de règles du pare-feu : un scan que le refus par défaut aurait bloqué est quand même détecté.

## 3.4 Ce que l'algorithme ne fait pas

- Il ne déchiffre pas TLS : sur 443, seuls la poignée de main (SNI, version, JA3/JA3S) et les métadonnées de flux sont visibles.
- Il ne décide pas de la quarantaine : c'est P5, qui lit `alert.severity` et `alert.signature_id` dans eve.json.
- Il ne voit que ce qui traverse une interface d'OPNsense (angles morts : [`01-placement.md`](01-placement.md) § 1.4).
