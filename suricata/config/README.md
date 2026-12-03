# `suricata/config/` – configuration Suricata (P4)

| Fichier | Rôle |
|---|---|
| `vars-etat-A.yaml` | variables d'adresses de l'état A (LAN unique) |
| `vars-etat-B.yaml` | variables d'adresses de l'état B (Zero Trust) |
| `eve-log.yaml` | sortie eve.json de référence : types, Community ID, stats toutes les 8 s, JA3 |
| `categories-et-open.md` | catégories ET Open activées / exclues, et pourquoi |
| `ips-netmap.md` | prérequis IPS (déchargement), vérification, repli en IDS |
| `opnsense-regles-locales.xml.example` | déclaration des règles locales de P5 dans OPNsense |

**Principe** : un seul fichier de règles pour A et B. Passer de A à B ne change **que** le fichier de variables (exigence de reproductibilité du livrable 1). Les deux fichiers définissent les mêmes noms de variables, ce que vérifie `suricata/tools/tests` (`test_memes_variables_dans_a_et_b`).

## Chargement

OPNsense régénère `suricata.yaml` à chaque *Apply* : on ne l'édite jamais. Les variables et la sortie eve.json passent par `/usr/local/etc/suricata/custom.yaml`, composé à partir de ces fichiers. Procédure complète : [`docs/04-ids-ips/04-configuration-opnsense.md`](../../docs/04-ids-ips/04-configuration-opnsense.md), étape 4.

## Contrôle

```sh
python3 suricata/tools/lint_regles.py <fichier.rules>          # toutes les $VARIABLES existent dans A et B
sh suricata/tools/verifier_config_opnsense.sh B --test        # sur OPNsense, config effective
```

Toute modification d'adresse se fait **d'abord** dans `CONVENTIONS.md` (P1), puis ici.
