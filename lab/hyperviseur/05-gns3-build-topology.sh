#!/usr/bin/env bash
# Phases 5 + 6 - Creates the two GNS3 templates (debian-lab as linked base, OPNsense with 5
# adapters) and the ZeroTrust-Lab project: 5 switches, OPNsense cabled in the right order,
# and the Debian clones on their switches. Uses the GNS3 2.2 REST API of your local server.
#
# Before: start the 'gns3' GUI (it starts the local server), both VMs powered off.
#
# Usage: ./lab/hyperviseur/05-gns3-build-topology.sh [--vms "admin pc1 ..."] [--recreate]
#   --vms       machines to add (default: all of them). The plan starts with "admin pc1";
#               run again later with more names: existing nodes are kept, new ones are added.
#   --recreate  delete the ZeroTrust-Lab project first and rebuild it
#
# Close the project in the GUI before running, then reopen it (File > Open project).
source "$(dirname "$0")/lib.sh"
not_root
need_cmd curl jq VBoxManage

ALL_VMS="admin attaquant client-ext web pc1 pc2 db"
VMS=$ALL_VMS; RECREATE=0
while (( $# )); do
  case $1 in
    --vms) VMS=$2; shift ;;
    --recreate) RECREATE=1 ;;
    -h|--help) sed -n '2,14p' "$0"; exit 0 ;;
    *) die "Unknown option: $1" ;;
  esac
  shift
done

# Machine -> switch, and canvas positions
declare -A VM_SWITCH=([admin]=ADMIN [attaquant]=WAN [client-ext]=WAN [web]=DMZ [pc1]=EMP [pc2]=EMP [db]=SERV)
declare -A POS=(
  [OPNsense]="0 0"
  [WAN]="0 -220"   [ADMIN]="-320 0" [DMZ]="320 0" [EMP]="-200 220" [SERV]="200 220"
  [attaquant]="-120 -380" [client-ext]="120 -380" [admin]="-560 0" [web]="560 0"
  [pc1]="-320 400" [pc2]="-120 400" [db]="200 400"
)
# OPNsense adapter -> switch (adapter 0 = em0 = WAN, 1 = em1 = LAN/ADMIN, 2 = DMZ, 3 = EMP, 4 = SERV)
OPN_LINKS=(WAN ADMIN DMZ EMP SERV)

for vm in $VMS; do
  [[ -n ${VM_SWITCH[$vm]:-} ]] || die "Unknown machine '$vm'. Valid: $ALL_VMS"
done

# ---- Connection to the GNS3 server -------------------------------------------------------
step "Connecting to the local GNS3 server"
conf=$(ls -d "$HOME"/.config/GNS3/*/gns3_server.conf 2>/dev/null | sort -V | tail -1 || true)
conf_get() { [[ -n $conf ]] && sed -n "s/^$1 *= *//p" "$conf" | head -1; }
if [[ -z $GNS3_URL ]]; then
  host=$(conf_get host || true); port=$(conf_get port || true)
  GNS3_URL="http://${host:-localhost}:${port:-3080}"
fi
if [[ -z $GNS3_USER && $(conf_get auth || true) =~ ^[Tt]rue$ ]]; then
  GNS3_USER=$(conf_get user)
  GNS3_PASSWORD=$(conf_get password)
fi
AUTH=()
[[ -n $GNS3_USER ]] && AUTH=(-u "$GNS3_USER:$GNS3_PASSWORD")

api() { # METHOD PATH [JSON]
  local out code
  out=$(curl -sS "${AUTH[@]}" -X "$1" -H 'Content-Type: application/json' \
        ${3:+-d "$3"} -w '\n%{http_code}' "$GNS3_URL/v2$2") || die "GNS3 server unreachable at $GNS3_URL. Is the gns3 GUI running?"
  code=${out##*$'\n'}; out=${out%$'\n'*}
  [[ $code == 2* ]] || die "GNS3 API $1 $2 -> HTTP $code: $out"
  printf '%s' "$out"
}

ver=$(api GET /version | jq -r .version)
ok "GNS3 server $ver at $GNS3_URL"
[[ $ver == 2.* ]] || die "This script speaks the GNS3 2.x API. With GNS3 $ver, follow README phases 5-6 by hand."

# ---- Check the VirtualBox VMs -----------------------------------------------------------
for vm in "$DEBIAN_VM" "$OPN_VM"; do
  vm_exists "$vm" || die "VirtualBox VM '$vm' not found (VBoxManage list vms). Run scripts 03/04 first."
done
# The linked base must stay off, or GNS3 cannot clone it
[[ $(vm_state "$DEBIAN_VM") =~ ^(poweroff|aborted|saved)$ ]] || die "VM '$DEBIAN_VM' must be powered off."

# ---- Phase 5: templates -----------------------------------------------------------------
step "Phase 5 - GNS3 templates"
templates=$(api GET /templates)
tpl_id() { jq -r --arg n "$1" --arg t "$2" '[.[] | select(.name==$n and .template_type==$t)][0].template_id // empty' <<<"$templates"; }

DEB_TPL=$(tpl_id "$DEBIAN_VM" virtualbox)
if [[ -z $DEB_TPL ]]; then
  DEB_TPL=$(api POST /templates "$(jq -n --arg n "$DEBIAN_VM" --arg a "$NIC_TYPE_GNS3" --argjson r "$GNS3_NODE_RAM" '{
      name:$n, vmname:$n, template_type:"virtualbox", compute_id:"local", category:"guest",
      linked_clone:true, adapters:1, adapter_type:$a, ram:$r,
      headless:false, console_type:"none", on_close:"power_off", default_name_format:"{name}-{0}"}')" | jq -r .template_id)
  ok "Template $DEBIAN_VM created (linked base, 1 adapter, ${GNS3_NODE_RAM} MB)"
else
  ok "Template $DEBIAN_VM already exists"
fi

OPN_TPL=$(tpl_id "$OPN_VM" virtualbox)
if [[ -z $OPN_TPL ]]; then
  OPN_TPL=$(api POST /templates "$(jq -n --arg n "$OPN_VM" --arg a "$NIC_TYPE_GNS3" --argjson r "$OPN_RAM" '{
      name:$n, vmname:$n, template_type:"virtualbox", compute_id:"local", category:"firewall",
      linked_clone:false, adapters:5, adapter_type:$a, ram:$r,
      headless:false, console_type:"none", on_close:"power_off"}')" | jq -r .template_id)
  ok "Template $OPN_VM created (5 adapters, not linked)"
else
  ok "Template $OPN_VM already exists"
fi

SW_TPL=$(tpl_id "Ethernet switch" ethernet_switch)
[[ -n $SW_TPL ]] || die "Built-in 'Ethernet switch' template not found."

# ---- Phase 6: project -------------------------------------------------------------------
step "Phase 6 - project $GNS3_PROJECT"
PID=$(api GET /projects | jq -r --arg n "$GNS3_PROJECT" '[.[] | select(.name==$n)][0].project_id // empty')
if [[ -n $PID && $RECREATE == 1 ]]; then
  warn "Deleting project $GNS3_PROJECT (--recreate)"
  api POST "/projects/$PID/close" >/dev/null || true
  api DELETE "/projects/$PID" >/dev/null
  PID=""
fi
if [[ -z $PID ]]; then
  PID=$(api POST /projects "$(jq -n --arg n "$GNS3_PROJECT" '{name:$n}')" | jq -r .project_id)
  ok "Project created"
else
  api POST "/projects/$PID/open" >/dev/null
  ok "Project exists, adding what is missing"
fi

nodes=$(api GET "/projects/$PID/nodes")
node_id() { jq -r --arg n "$1" '[.[] | select(.name==$n)][0].node_id // empty' <<<"$nodes"; }
declare -A NID NEW

add_node() { # name template_id
  local id x y
  id=$(node_id "$1")
  if [[ -n $id ]]; then NID[$1]=$id; return; fi
  read -r x y <<<"${POS[$1]}"
  info "adding $1 ..."
  id=$(api POST "/projects/$PID/templates/$2" \
       "$(jq -n --arg n "$1" --argjson x "$x" --argjson y "$y" '{name:$n, x:$x, y:$y, compute_id:"local"}')" | jq -r .node_id)
  # make sure the name is exactly ours (GNS3 may append a number)
  api PUT "/projects/$PID/nodes/$id" "$(jq -n --arg n "$1" '{name:$n}')" >/dev/null
  NID[$1]=$id; NEW[$1]=1
}

next_port() { # switch name -> first free port number
  local used p
  used=$(api GET "/projects/$PID/nodes/${NID[$1]}/links" \
         | jq -r --arg id "${NID[$1]}" '.[].nodes[] | select(.node_id==$id) | .port_number')
  for p in 0 1 2 3 4 5 6 7; do grep -qx "$p" <<<"$used" || { echo "$p"; return; }; done
  die "Switch $1 has no free port"
}

link() { # nodeA adapterA switch
  local port
  port=$(next_port "$3")
  api POST "/projects/$PID/links" "$(jq -n --arg a "${NID[$1]}" --argjson ad "$2" --arg s "${NID[$3]}" --argjson p "$port" \
      '{nodes:[{node_id:$a, adapter_number:$ad, port_number:0}, {node_id:$s, adapter_number:0, port_number:$p}]}')" >/dev/null
  ok "$1 (adapter $2) <-> $3 (port $port)"
}

for sw in WAN DMZ EMP SERV ADMIN; do add_node "$sw" "$SW_TPL"; done
add_node OPNsense "$OPN_TPL"
if [[ -n ${NEW[OPNsense]:-} ]]; then
  for i in "${!OPN_LINKS[@]}"; do link OPNsense "$i" "${OPN_LINKS[$i]}"; done
fi

for vm in $VMS; do
  add_node "$vm" "$DEB_TPL"
  if [[ -n ${NEW[$vm]:-} ]]; then
    if [[ $vm == admin ]]; then
      api PUT "/projects/$PID/nodes/${NID[admin]}" "$(jq -n --argjson r "$GNS3_ADMIN_RAM" '{properties:{ram:$r}}')" >/dev/null
      info "admin RAM -> ${GNS3_ADMIN_RAM} MB"
    fi
    link "$vm" 0 "${VM_SWITCH[$vm]}"
  fi
done

step "Topology ready"
cat <<EOF
    Open it in the GUI: File > Open project > $GNS3_PROJECT   (no red links should appear)

    Adapter   OPNsense   Switch
    0         em0        WAN
    1         em1 (LAN)  ADMIN
    2         em2 OPT1   DMZ
    3         em3 OPT2   EMP
    4         em4 OPT3   SERV

Next: README phase 7 (start OPNsense, assign interfaces in its console).
EOF
