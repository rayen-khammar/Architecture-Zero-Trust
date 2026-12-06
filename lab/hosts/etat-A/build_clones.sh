#!/bin/bash
# Cree les 5 VM clientes de l'etat A a partir de etatA-base (clones complets) et applique leur role.
# Usage : build_clones.sh [nom_vm ...]   (sans argument : les 5)
set -euo pipefail
source /c/P2-etatA/scripts/vms/labenv.sh
LOGS='C:\P2-etatA\build\logs'
HOSTONLY='VirtualBox Host-Only Ethernet Adapter #2'

# nom VM | role | hostname | reseau (intnet:<nom> ou hostonly) | ip/cidr | passerelle | dns | port SSH gestion
VMS='etatA-client-externe|client|client-externe|intnet:WAN_LAB|192.168.100.20/24|192.168.100.1||2231
etatA-attaquant|attaquant|attaquant|intnet:WAN_LAB|192.168.100.10/24|192.168.100.1||2232
etatA-srv-web|web|srv-web|intnet:DMZ|10.0.10.10/24|10.0.10.1||2233
etatA-srv-bdd|bdd|srv-bdd|hostonly|10.0.20.50/24|10.0.20.1|10.0.20.1|2234
etatA-pc-employe2|pc2|pc-employe2|hostonly|10.0.20.11/24|10.0.20.1|10.0.20.1|2235'

want=" $* "
while IFS='|' read -r NAME ROLE HN NET ADDR GW DNS PORT <&3; do
  [ "$want" = "  " ] || [[ "$want" == *" $NAME "* ]] || continue
  echo "=== $NAME ($ROLE, $ADDR)"
  if ! "$VB" showvminfo "$NAME" >/dev/null 2>&1; then
    "$VB" clonevm etatA-base --name "$NAME" --groups "/P2-etatA" --register
  fi
  if [ "${NET%%:*}" = intnet ]; then
    NICARGS=(--nic1 intnet --intnet1 "${NET#intnet:}")
  else
    NICARGS=(--nic1 hostonly --host-only-adapter1 "$HOSTONLY")
  fi
  "$VB" modifyvm "$NAME" --memory 512 --cpus 1 "${NICARGS[@]}" --nictype1 82540EM --cable-connected1 on \
    --uart-mode1 file "$LOGS\\$NAME-serial.log" \
    --description "Labo etat A - $HN ($ADDR, passerelle $GW). Carte 2 = NAT de gestion (SSH 127.0.0.1:$PORT)."
  "$VB" modifyvm "$NAME" --natpf2 delete ssh 2>/dev/null || true
  "$VB" modifyvm "$NAME" --natpf2 "ssh,tcp,127.0.0.1,$PORT,,22"
  "$VB" startvm "$NAME" --type headless
  vm_wait "$PORT" </dev/null || { echo "pas de SSH sur $NAME" >&2; exit 1; }
  vmsh "$PORT" "$ROLE" "$HN" "$ADDR" "$GW" "$DNS" < /c/P2-etatA/scripts/vms/role_setup.sh
done 3<<<"$VMS"
