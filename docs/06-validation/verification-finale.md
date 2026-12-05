# Vérification finale avant commit

Date : 2026-12-04  
Portée : contrôles locaux uniquement. Aucun trafic réseau ni aucune attaque réelle n'a été lancé. Le seul fichier créé par cette vérification est le présent rapport ; aucun livrable existant n'a été modifié par cette vérification. Le changement préexistant de `scenarios/campagne.sh` a été laissé intact.

## A. Périmètre Git

1. **[OK] Fichiers modifiés dans le périmètre.**  
   Preuve : `git status --short --untracked-files=all` → seul fichier suivi modifié : `scenarios/campagne.sh`. Nouveaux fichiers non suivis : `scenarios/README.md`, `scenarios/catalogue-scenarios.md`, `docs/06-validation/audit-compatibilite.md`, `docs/06-validation/protocole.md` et le présent rapport. `git diff --stat` → `1 file changed, 23 insertions(+), 4 deletions(-)` ; `git diff --cached --stat` est vide. Aucun fichier suivi supprimé/remplacé ni changement suivi hors périmètre.  
   **[NON TESTÉ]** Git ne permet pas de savoir si un fichier non suivi a été écrasé avant le premier `git status`.

2. **[KO] Fichier de vérité de test déjà suivi.**  
   Preuve : `git ls-files -co --exclude-standard | rg 'verite_terrain\.csv'` → `soc-ia/data/samples/verite_terrain.csv`. Ce fichier est un échantillon synthétique préexistant, suivi et référencé par `soc-ia/tests/test_evaluateur_kpi.py`; il n'est pas produit par les essais temporaires de cette vérification et n'est pas modifié. Aucun `.pcap`, fichier de clé privée, marqueur `BEGIN ... PRIVATE KEY` ni signature de token connue n'a été trouvé. Les correspondances de recherche pour `password`/`secret`/`token` sont des références de code ou de variables d'environnement, sans valeur secrète littérale détectée ; `wordlist.example.txt` est la wordlist d'exemple requise.  
   Correction proposée : confirmer explicitement que cet échantillon P7 est une exception autorisée. Si l'interdiction couvre tous les CSV de test, l'exclure ou le renommer avec mise à jour des références de tests avant le commit ; ne pas le réajouter dans ce commit.

3. **[KO] CODEOWNERS et rôle du rapport.**  
   Preuve : comptage des règles actives dans `.github/CODEOWNERS` → `0` (toutes les lignes sont commentées et les handles sont des placeholders). Le README racine attribue `scenarios/` à P6, `resultats/` à P6/P7 et `rapport/` à P1 ; le commentaire CODEOWNERS prévoit docs/06-validation et scenarios pour P6, resultats pour P6/P7, rapport pour P1. Aucun de ces propriétaires n'est actuellement appliqué par CODEOWNERS. Le rapport P6 appartient donc au périmètre P1 de validation finale du rapport, pas à l'approbation propriétaire P6 seule.  
   Correction proposée : remplacer les handles placeholders par les vrais comptes et activer les règles correspondantes ; conserver P1 comme approbateur de `rapport/`.

## B. Fichiers et droits

4. **[KO] Présence des livrables demandés.**  
   Preuve : `Test-Path` sur les chemins demandés → scripts N1–N7, A1–A6, F1–F3, `config.sh`, `run_scenario.sh`, `campagne.sh`, `resume_verite.sh`, catalogue, MITRE, README de scenarios, protocole et wordlist : présents. `docs/06-validation/GUIDE-TESTEUR.md` : absent.  
   Correction proposée : ajouter/coller `GUIDE-TESTEUR.md` dans `docs/06-validation/` avant le commit.

5. **[OK] Fins de ligne.**  
   Preuve : `git ls-files --eol scenarios docs/06-validation` → scripts suivis en `i/lf w/lf`, attribut `eol=lf`; aucun `i/crlf` ni fichier CRLF dans l'arborescence vérifiée. `.gitattributes` impose `*.sh`, `*.md` et `*.csv` en LF. Les fichiers non suivis ne figurent pas encore dans `git ls-files`, mais leur contenu actuel est LF.

6. **[OK] Droits d'exécution.**  
   Preuve : `git ls-files -s -- scenarios` → 20 scripts shell suivis, modes uniques `100755`; aucun script non exécutable.

## C. Syntaxe et exécution locale

7. **[OK] Syntaxe Bash ; [NON TESTÉ] ShellCheck.**  
   Preuve : boucle `find . -type f -name '*.sh'` avec `bash -n` → `BASH_N scripts=20 failures=0`. `command -v shellcheck` → absent ; aucun paquet n'a été installé.

8. **[KO] Campagnes DRY : commandes et répétitions.**  
   Preuve : les 42 combinaisons (A/B × 7 rôles × 3 phases) avec `ETAT=<A|B> bash ./campagne.sh <role> <phase> --dry` ont retourné `rc=0`. Les IDs affichés existent au catalogue et les scripts correspondants existent ; aucun scénario ni trafic n'a été lancé. Exemple : `ETAT=B bash ./campagne.sh attaquant attaques --dry` affiche A1×3, A2, A5 et A6. Écarts mesurés face au protocole : N4, N5 et N6 sont affichés à 10 essais au lieu des 30 nominaux ; les variantes NULL et Xmas de A1 sont à 3 essais chacune au lieu des 5 attaques prescrites.  
   Correction proposée : aligner ces répétitions sur le protocole ou documenter et faire approuver explicitement les dérogations. Les destinations/ports résumés par commande sont détaillés au point 13.

9. **[OK] Refus sans ETAT.**  
   Preuve : `unset ETAT; bash ./campagne.sh serveur_web nominal` → code `1`, message `ETAT non défini (ou invalide)` et exemple d'utilisation. Aucun réseau n'est sollicité.

10. **Tests `run_scenario.sh` avec fichiers temporaires hors dépôt.**

   a. **[OK] `true`.** `VERITE=<temp> ... run_scenario.sh ... true` → exit `0`, ligne CSV avec `code_retour=0`.

   b. **[OK] `false`.** Même test avec `false` → exit `0`, ligne CSV avec `code_retour=1`, comme spécifié.

   c. **[KO] Commande inexistante.**  
   Preuve : commande sentinelle inexistante → message `command not found`, exit `0`, une ligne écrite avec `code_retour=127` ; le résultat attendu était exit `3` et aucune ligne.  
   Correction proposée : traiter les statuts 126/127 avant l'écriture, afficher l'erreur et quitter avec 3.

   d. **[KO] Fichier `VERITE` précréé vide.**  
   Preuve : `touch <temp>/empty.csv`, puis scénario `true` → `header=NO`, une seule ligne de données.  
   Correction proposée : créer l'en-tête quand le fichier est absent **ou vide**.

   e. **[OK] Répétitions.** `REPS=3` → 3 lignes de données, essais `01,02,03`.

   f. **[OK] Horodatages.** Le contrôle regex sur les champs début/fin → `ISO8601_ms_tz=PASS` sur les lignes enregistrées.

   g. **[KO] Contrat des colonnes.** Le header observé comporte bien 10 champs : `horodatage_debut,horodatage_fin,ip_src,ip_dst,port,scenario,type,etat,essai,code_retour`. Mais `protocole.md` ne contient pas de section « 6 bis » ni de définition de ce schéma : la comparaison demandée est impossible.  
   Correction proposée : ajouter dans le protocole la section 6 bis avec les 10 noms, leur ordre et leur signification.

11. **[OK] Totaux de `resume_verite.sh`.**  
   Preuve : CSV temporaire contenant deux lignes `legitime` et une `malveillant` → `total legitime 2`, `total malveillant 1`, exit `0`.

## D. Cohérence documentaire

12. **[OK] Catalogue, scripts et IDs de campagne.**  
   Preuve : comparaison des lignes du catalogue aux chemins de scripts → `catalogue rows=16, scripts=16`, aucun script manquant, aucun ID de script hors catalogue. Les IDs appelés par `campagne.sh` appartiennent tous au catalogue. F1–F3 sont des scripts guidés, non exécutés par la campagne DRY.

13. **[KO] IP conformes, mais métadonnées de flux incomplètes.**  
   Preuve : les valeurs de `config.sh` correspondent à `CONVENTIONS.md` pour A et B (WAN, DMZ, LAN/VLANs, WireGuard). `ETAT=B bash ./campagne.sh client_externe nominal --dry` affiche N1 en `10.0.10.10:443`, alors que `nominal/n1_web.sh` teste 80 et 443 ; `ETAT=B bash ./campagne.sh pc1 nominal --dry` n'inscrit que FW_EMP:53, alors que le test couvre DNS 53 et NTP 123. Les lignes DRY de N4 et N7 ne déclarent que WEB:22, alors que leurs scripts testent aussi DB:22 ; A4 ne déclare que DB:3306 alors que son script teste également DB:22, ADMIN:22 et ping.  
   Correction proposée : représenter chaque flux destination/port dans les métadonnées et la vérité terrain, ou définir explicitement dans le protocole que ces champs ne désignent que le flux principal. Ne pas supprimer les flux déjà attendus au catalogue.

14. **[OK] SIDs des scripts.**  
   Preuve : recherche `rg -n -i 'SID|1000[0-9]{3}' scenarios --glob '*.sh'` comparée à `catalogue-scenarios.md` : les SIDs cités pour A1, A2, A4, A5 et A6 concordent. F2 ne cite pas de SID dans son script ; le catalogue lui attribue 1000002. A3 et N4 restent explicitement « à compléter avec P5 » ; aucun SID n'a été inventé.

15. **[OK] Structure et couverture de `mitre-mapping.csv` ; [NON TESTÉ] validation externe.**  
   Preuve : comptage des champs → 7 colonnes sur chaque ligne ; A1–A6 présents. Quatre lignes restent signalées « à vérifier » : A3/T1041, A4/T1018 et les deux lignes A6/T1190 et A6/T1110. Leur validation sur MITRE ATT&CK n'a pas été faite dans cette vérification.

16. **[KO] Commandes documentées non synchronisées.**  
   Preuve : `scenarios/README.md` ne documente pas `campagne.sh`, `--dry`, l'obligation de `ETAT` ni `sudo env ETAT=B ...`. `protocole.md` utilise encore des commandes directes `run_scenario.sh`, notamment `sudo ETAT=B ...`, et n'explique pas la nouvelle interface de campagne. Le `GUIDE-TESTEUR.md` attendu est absent.  
   Correction proposée : mettre à jour README et protocole avec les mêmes commandes que `campagne.sh`, préciser `ETAT` obligatoire, `--dry` et `sudo env ETAT=B ...`, puis fournir le guide testeur cohérent.

17. **[KO] Rapport P6 absent.**  
   Preuve : `Test-Path rapport/sections/p6-validation.md` et `.tex` → `False`; le Markdown requis n'existe donc pas et les tableaux 2–4 / colonnes « Observé » ne peuvent pas être contrôlés.  
   Correction proposée : ajouter le livrable P6 avant le commit et laisser chaque cellule « Observé » à `À COMPLÉTER` tant qu'aucune observation vérifiée n'existe.

## E. Sécurité

18. **[OK] Contrôle statique ; [NON TESTÉ] comportement réseau réel.**  
   Preuve : `rg` sur `attaques/*.sh` → les six scripts appellent `avertissement` ; les seules adresses littérales trouvées sont dans un commentaire de machine source, les destinations sont référencées par les variables de `config.sh`. La recherche de commandes destructrices (`rm -rf`, `mkfs`, `dd`, `shutdown`, `reboot`, flush de règles) n'a pas trouvé de commande correspondante. Aucun script d'attaque n'a été exécuté ; les tests réseau réels restent non testés, conformément à la consigne. `AVANT_ESSAI` reste une commande shell arbitraire fournie par l'opérateur et ne doit recevoir qu'une valeur de confiance.

## Résumé

Comptage des marqueurs de checklist (les sous-cas 10a–10g et les limites explicitement séparées sont comptés individuellement) :

- **[OK] : 14**
- **[KO] : 10**
- **[NON TESTÉ] : 4**

KO à traiter avant commit :
1. Confirmer l'exception ou l'exclusion du fixture `soc-ia/data/samples/verite_terrain.csv`.
2. Activer les règles CODEOWNERS avec de vrais handles et conserver P1 comme propriétaire de `rapport/`.
3. Ajouter `docs/06-validation/GUIDE-TESTEUR.md`.
4. Aligner les répétitions de campagne avec le protocole.
5. Corriger le traitement commande inexistante et fichier VERITE vide.
6. Ajouter la spécification CSV en section 6 bis du protocole.
7. Aligner les métadonnées de flux/ports avec les scénarios du catalogue.
8. Synchroniser README et protocole avec l'interface actuelle de campagne.
9. Ajouter `rapport/sections/p6-validation.md` et compléter les tableaux sans inventer d'observations.
