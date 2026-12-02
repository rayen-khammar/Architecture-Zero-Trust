# 7. Coût de l'inspection : protocole de mesure (P4 avec P7)

> Rapport : contribution à la section **8.3 Performance et disponibilité** (P7 en est responsable).
> Outils : `suricata/tools/mesure_perf.sh` (client externe), `suricata/tools/collecter_charge.sh` (OPNsense).

## 7.1 Ce qu'on mesure

| Indicateur | Définition | Cible (livrable 1) | Outil |
|---|---|---|---|
| ΔRTT ICMP | médiane(RTT IPS actif) − médiane(RTT IPS désactivé) | < 10 ms | `ping` |
| ΔRTT TCP | idem sur la poignée de main TCP (`time_connect`) | < 10 ms | `curl` |
| ΔTTFB | idem sur le premier octet HTTP | indicatif | `curl` |
| Débit | téléchargement de 10 Mo, Mbit/s | indicatif (baisse en %) | `curl` |
| CPU / mémoire du pare-feu | % au repos, en trafic légitime, sous attaque | < 80 % | `collecter_charge.sh` |
| CPU / RSS de Suricata | part de Suricata dans la charge | indicatif | `collecter_charge.sh` |
| `kernel_drops` | paquets perdus par la capture | 0 en trafic légitime | `stats` eve.json |

Le RTT TCP est l'indicateur principal : l'ICMP peut être traité différemment par la pile et par Suricata.

## 7.2 Conditions (identiques pour A et B)

- Même hôte physique, mêmes ressources de VM, mêmes versions, aucune autre charge.
- Cible : 10.0.10.10 (serveur web), depuis le client externe 192.168.100.20 : le chemin WAN → DMZ est inspecté dans les deux états.
- Fichier `perf-10M.bin` déposé sur le serveur web (P1). On n'utilise que le port 80 : la matrice des flux n'est pas modifiée.
- Ordre alterné pour limiter les effets de dérive : `ips-off`, `ips-on`, `ips-off`, `ips-on` (2 séries de N = 200).

## 7.3 Déroulement

```sh
# Sur OPNsense (en parallèle de chaque série)
sh collecter_charge.sh B ips-off 120 /root/charge_B_ips-off.csv
# Sur le client externe
sh suricata/tools/mesure_perf.sh B ips-off 200
# Activer IPS (Settings > IPS mode, Apply), attendre 60 s, puis :
sh collecter_charge.sh B ips-on 120 /root/charge_B_ips-on.csv
sh suricata/tools/mesure_perf.sh B ips-on 200
# Sous attaque (F2) : inondation SYN lancée par P6 pendant la mesure
sh collecter_charge.sh B ips-on-attaque 120 /root/charge_B_attaque.csv
sh suricata/tools/mesure_perf.sh B ips-on-attaque 200
```

Sorties : `resultats/performance/perf_<etat>.csv` (une ligne par mesure élémentaire) et `charge_*.csv`, transmis à P7 qui calcule les médianes, les intervalles de confiance et les graphiques.

## 7.4 Lecture des résultats (à reprendre en 8.3)

- ΔRTT < 10 ms : l'IPS est acceptable pour le site public.
- Si ΔRTT dépasse la cible : regarder d'abord `kernel_drops` (capture saturée), puis le *pattern matcher* (Hyperscan / Aho-Corasick) et le nombre de règles chargées. Retirer `emerging-policy` est la première option : catégorie la plus large.
- Sous attaque, un flux déjà supprimé ne coûte presque rien (verdict mémorisé). La charge mesurée vient surtout des **nouveaux** flux (SYN flood) : c'est cohérent avec le choix de ne **pas** mettre 1000002 en `drop`, la limitation se fait au pare-feu.
