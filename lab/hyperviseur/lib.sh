#!/usr/bin/env bash
# Shared helpers, sourced by every script in lab/hyperviseur/. Not meant to be run directly.

set -Eeuo pipefail

HV_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LAB_ROOT="$(cd "$HV_DIR/.." && pwd)"   # the lab/ folder of the repo
export HV_DIR LAB_ROOT
# shellcheck source=config.env
source "$HV_DIR/config.env"

if [[ -t 1 ]]; then
  C_RED=$'\e[31m'; C_GRN=$'\e[32m'; C_YLW=$'\e[33m'; C_BLU=$'\e[34m'; C_BLD=$'\e[1m'; C_RST=$'\e[0m'
else
  C_RED=""; C_GRN=""; C_YLW=""; C_BLU=""; C_BLD=""; C_RST=""
fi

step() { printf '\n%s==> %s%s\n' "$C_BLD$C_BLU" "$*" "$C_RST"; }
info() { printf '    %s\n' "$*"; }
ok()   { printf '%s[ OK ]%s %s\n' "$C_GRN" "$C_RST" "$*"; }
warn() { printf '%s[WARN]%s %s\n' "$C_YLW" "$C_RST" "$*" >&2; }
die()  { printf '%s[FAIL]%s %s\n' "$C_RED" "$C_RST" "$*" >&2; exit 1; }

trap 'die "Unexpected error on line $LINENO (command: $BASH_COMMAND)"' ERR

need_cmd() {
  local c
  for c in "$@"; do
    command -v "$c" >/dev/null 2>&1 || die "'$c' is missing. Run lab/hyperviseur/01-install-host.sh first."
  done
}

not_root() {
  [[ $EUID -ne 0 ]] || die "Run this script as your normal user, not with sudo (VirtualBox VMs belong to a user)."
}

confirm() {
  local answer
  read -r -p "$1 [y/N] " answer
  [[ $answer =~ ^[YyOo]$ ]]
}

# ---- VirtualBox helpers ------------------------------------------------------
vm_exists() { VBoxManage list vms | grep -q "^\"$1\" "; }

vm_state() { VBoxManage showvminfo "$1" --machinereadable | sed -n 's/^VMState="\(.*\)"/\1/p'; }

vm_folder() {
  VBoxManage list systemproperties | sed -n 's/^Default machine folder: *//p'
}

wait_poweroff() {
  local vm=$1 s
  info "Waiting for '$vm' to power off (Ctrl+C stops the wait, not the VM)..."
  while true; do
    s=$(vm_state "$vm")
    [[ $s == poweroff || $s == aborted ]] && break
    sleep 10
  done
  ok "'$vm' is powered off."
}

# Removes the ISO from every DVD drive of the VM
eject_dvds() {
  local vm=$1 port
  for port in 1 2; do
    VBoxManage storageattach "$vm" --storagectl SATA --port "$port" --device 0 \
      --type dvddrive --medium emptydrive >/dev/null 2>&1 || true
  done
}

delete_vm() {
  local vm=$1
  [[ $(vm_state "$vm") == running ]] && VBoxManage controlvm "$vm" poweroff || true
  sleep 2
  VBoxManage unregistervm "$vm" --delete
}
