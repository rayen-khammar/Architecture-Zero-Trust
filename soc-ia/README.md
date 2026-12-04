# Module P7 — SOC IA

Le module sépare l'évaluation déterministe de l'enrichissement par IA :

1. `evaluateur_kpi.py` corrèle la vérité terrain, les alertes Suricata et les
   actions de réponse. Il écrit `outputs/rapport_validation.json`.
2. `assistant_soc.py` lit uniquement les vrais positifs du rapport, recherche
   du contexte dans `kb/mitre_et_topologie.txt`, puis écrit
   `outputs/alertes_enrichies_soc.json`.

Le diagnostic IA est une aide à l'investigation, pas une commande de réponse.
Il n'est pas relié à l'API OPNsense ni au mécanisme de quarantaine.

## Utilisation

Depuis ce dossier, avec Python 3.10 ou plus récent :

```powershell
python -m pip install -r requirements.txt
python evaluateur_kpi.py
python -m unittest discover -s tests -v
```

Le moteur utilise par défaut les échantillons de `data/samples/` et écrit les
résultats dans `outputs/`. Pour une campagne réelle, les entrées peuvent être
fournies explicitement :

```powershell
python evaluateur_kpi.py `
  --ground-truth "C:\chemin\verite_terrain.csv" `
  --eve "C:\chemin\eve.json" `
  --responses "C:\chemin\reponse.json" `
  --output-dir "C:\chemin\resultats"
```

Après génération du rapport KPI, l'assistant se lance avec :

```powershell
python assistant_soc.py
```

Installez les dépendances depuis `requirements.txt`. La variable
`OPENROUTER_API_KEY` doit être fournie dans
l'environnement ou un fichier `.env` local non versionné. N'ajoutez jamais de
clé ou de journaux opérationnels réels aux exemples du dépôt.

## Contrats des entrées

- `verite_terrain.csv` : colonnes `scenario_id`, `type` (`attaque` ou
  `legitime`), `community_id`, `t_debut` horodaté avec fuseau.
- `eve.json` : JSON Lines; les événements `alert` doivent contenir `timestamp`,
  `community_id`, `src_ip`, `dest_ip` et `alert.signature_id` /
  `alert.signature`.
- `reponse.json` : JSON Lines; les événements de réponse doivent contenir
  `community_id` et `t_blocage`.

La jointure s'effectue par `community_id`. Une alerte antérieure au début du
scénario ne qualifie pas l'attaque comme détectée. Le prototype n'applique pas
encore de borne supérieure à cette fenêtre; les campagnes réelles doivent
définir et implémenter une durée de corrélation avant évaluation. Un rapport
sans observations admissibles retourne `null` pour le taux correspondant; les
fuseaux manquants ou les entrées mal formées, ainsi qu'une réponse antérieure à
son alerte, provoquent une erreur explicite.

Le calcul considère chaque ligne de vérité terrain comme une observation. Les
alertes sur une observation légitime comptent comme FP; une observation
légitime sans alerte compte comme TN. Les alertes dont le `community_id` est
absent de la vérité terrain comptent comme une observation négative FP.
`FPR = FP / (FP + TN)`. Les doublons d'alertes dans une même observation ne
multiplient pas le nombre de faux positifs.

## Protection et confiance

Le fournisseur OpenRouter est externe. Le prompt du prototype contient des
adresses IP et les détails de détection : n'utiliser des données réelles
qu'après autorisation et minimisation/anonymisation adéquate. Pour une
utilisation sans sortie de données, remplacer ce fournisseur par un modèle
hébergé dans l'environnement contrôlé. Dans tous les cas, la sortie du modèle
doit être revue par un analyste et ne déclenche aucune action automatique.

Voir aussi la [conception P7 dans l'architecture Zero Trust](../docs/07-soc-ia/README.md).
