#!/usr/bin/env bash
# run_scenario.sh – lance un scénario et enregistre la vérité terrain.
#
# Usage :
#   [ETAT=A|B] [REPS=n] [PAUSE=s] [AVANT_ESSAI="commande"] [VERITE=fichier.csv] \
#   ./run_scenario.sh <ID> <legitime|malveillant> <ip_src> <ip_dst> <port> <commande> [args...]
#
# Exemple :
#   ETAT=B REPS=5 ./run_scenario.sh A1 malveillant 192.168.100.10 10.0.10.10 0 ./attaques/a1_scan_syn.sh syn
#
# Une ligne est écrite dans le CSV par essai, avec l'heure de début et de fin.
# IMPORTANT : à lancer SUR la machine source du scénario.
set -u

if [ "$#" -lt 6 ]; then
  sed -n '2,13p' "$0"
  exit 1
fi

ID="$1"; TYPE="$2"; SRC="$3"; DST="$4"; PORT="$5"
shift 5   # il ne reste que la commande à exécuter dans "$@"

case "$TYPE" in
  legitime|malveillant) ;;
  *) echo "Type invalide : '$TYPE' (attendu : legitime ou malveillant)" >&2; exit 1 ;;
esac

ETAT="${ETAT:-B}"
REPS="${REPS:-1}"
PAUSE="${PAUSE:-1}"
VERITE="${VERITE:-./verite_terrain.csv}"

# Horodatage ISO 8601, fuseau et millisecondes : 2026-11-30T14:00:02.987+01:00
# (on n'utilise pas "date -Ims" car il met une virgule dans certaines locales)
horodatage() { date +%Y-%m-%dT%H:%M:%S.%3N%:z; }

# En-tête du CSV, créé une seule fois
if [ ! -s "$VERITE" ]; then   # -s : crée l'en-tête aussi si le fichier existe mais est vide
  echo "horodatage_debut,horodatage_fin,ip_src,ip_dst,port,scenario,type,etat,essai,code_retour" > "$VERITE"
fi

for i in $(seq 1 "$REPS"); do
  # Numéro d'essai = lignes déjà écrites pour ce scénario et cet état, plus 1
  n=$(awk -F, -v id="$ID" -v e="$ETAT" 'NR>1 && $6==id && $8==e {c++} END{print c+1}' "$VERITE")
  essai=$(printf '%02d' "$n")

  # Remise à zéro éventuelle avant l'essai (ex. levée de quarantaine, voir README)
  if [ -n "${AVANT_ESSAI:-}" ]; then
    bash -c "$AVANT_ESSAI"
  fi

  debut=$(horodatage)
  "$@"                 # <-- le test lui-même
  code=$?
  fin=$(horodatage)

  # 126/127 = commande introuvable ou non exécutable : RIEN n'a été lancé.
  # On n'écrit pas la ligne (sinon la vérité terrain contiendrait une attaque
  # qui n'a jamais eu lieu, comptée ensuite comme "manquée" par P7) et on s'arrête.
  if [ "$code" -eq 126 ] || [ "$code" -eq 127 ]; then
    echo "[run_scenario] ERREUR : commande introuvable ou non exécutable (code $code)." >&2
    echo "[run_scenario] Outil manquant ? Fichier sans droit d'exécution ? Essai NON enregistré." >&2
    exit 3
  fi

  echo "$debut,$fin,$SRC,$DST,$PORT,$ID,$TYPE,$ETAT,$essai,$code" >> "$VERITE"
  id_min=$(echo "$ID" | tr 'A-Z' 'a-z')
  echo "[run_scenario] $ID essai $essai (code $code) – capture suggérée : ${ETAT}_${id_min}_${essai}_C<n>.pcap"

  if [ "$i" -lt "$REPS" ]; then sleep "$PAUSE"; fi
done

exit 0   # 0 = tous les essais ont été lancés et enregistrés (le code de chaque essai est dans le CSV)
