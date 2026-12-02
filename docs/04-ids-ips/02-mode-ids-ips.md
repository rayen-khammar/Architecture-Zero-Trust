# 2. Mode IDS ou IPS (P4, avec P5 – point de cohérence 7)

> Rapport : sections **2.3** et **4.3**.

## 2.1 Décision

**Mode IPS (en ligne, via netmap), avec l'action `drop` réservée à 5 signatures de très haute confiance. Toutes les autres règles restent en `alert`.**

Dans OPNsense, le mode IPS est **global** à toutes les interfaces : on ne peut pas mettre WAN en IPS et Employés en IDS. **La granularité réelle est donc l'action de chaque règle**, pas l'interface.

## 2.2 Action par signature

| SID | Signature | Action | Raison | Quarantaine P5 |
|---|---|---|---|---|
| 1000001 | Scan SYN depuis le WAN (20 SYN en 5 s, hors 80/443) | **drop** | source réelle (poignée de main jamais finie), seuil net | oui |
| 1000004 | Scan NULL | **drop** | aucun trafic légitime n'envoie un segment TCP sans drapeau | oui |
| 1000005 | Scan Xmas (FIN+PSH+URG) | **drop** | idem | oui |
| 1000008 | Injection SQL dans l'URI vers 10.0.10.10 | **drop** | signature précise, seul service exposé | oui |
| 1000009 | Traversée de répertoire vers 10.0.10.10 | **drop** | idem | oui |
| 1000003, 1000010, 1000011 | Violations de la matrice de P3 depuis Employés | alert | le pare-feu bloque déjà ; Suricata détecte sans faux positif | oui (A4) |
| 1000006 | Force brute SSH depuis le WAN | alert | le pare-feu refuse déjà SSH hors tunnel | oui |
| 1000007 | Force brute du formulaire web | alert | seuil dépendant de l'application : FP possible | oui |
| 1000002 | Inondation SYN | alert | **sources usurpables** : la limitation se fait au pare-feu | **jamais** |
| 1000012–1000017 | Machines vitales qui initient un flux interdit | alert | décision humaine : on n'isole pas une machine vitale | non (notification) |
| 1000018 | Tunnel DNS (proposé, A3) | alert | heuristique : FP possibles | non (assistant IA) |
| ET Open (5 catégories) | règles génériques | alert | FP inconnus sur le labo | selon P5 |

Le tableau complet par scénario est dans [`08-regles-par-scenario.md`](08-regles-par-scenario.md).

## 2.3 Critère de passage `alert` → `drop`

Une règle passe en `drop` **seulement si** :

1. elle ne déclenche **aucun** faux positif sur le trafic légitime de référence (phase 1 du protocole P7 : N1–N7 rejoués, IPS désactivé, au moins 30 min de trafic) ;
2. sa source ne peut pas être usurpée (TCP avec poignée de main, ou paquet qui n'a aucun usage légitime) ;
3. P5 l'ajoute à la liste `drop` de `suricata/tools/lint_regles.py --drop-autorises`, et le test `test_cinq_drop_exactement` est mis à jour.

Inversement, une règle `drop` qui produit un FP en campagne repasse en `alert` (consigné dans `resultats/`).

## 2.4 Pourquoi pas tout en IPS, ni tout en IDS

- **Tout en `drop`** : une seule signature ET Open trop large suffirait à casser N1 (site public) ou N2 (web → BD). La disponibilité est une exigence non fonctionnelle (« le site public reste joignable »).
- **Tout en `alert` (IDS pur)** : chaque blocage passerait par la réponse automatique, donc MTTR > 0 (objectif < 5 s). Pour les attaques certaines, le `drop` en ligne bloque **dès le paquet** qui déclenche la règle, et le flux reste supprimé ensuite.

## 2.5 Repli si netmap échoue

Mode **IDS** (pcap) : les 5 règles `drop` sont alors traitées comme `alert` (`"action":"allowed"` dans eve.json) et **P5 les place en quarantaine immédiate**. Seul le délai de blocage augmente ; la détection est identique. Procédure : [`suricata/config/ips-netmap.md`](../../suricata/config/ips-netmap.md) § 4.
