#!/usr/bin/env bash
# Checks that this Ubuntu host can run the lab (CPU virtualisation, RAM, disk, Secure Boot, KVM).
# Nothing is changed. Usage: ./lab/hyperviseur/00-preflight.sh
source "$(dirname "$0")/lib.sh"
trap - ERR
set +e

problems=0

step "Operating system"
if [[ -r /etc/os-release ]]; then
  # shellcheck disable=SC1091
  . /etc/os-release
  info "$PRETTY_NAME"
  [[ ${ID:-} == ubuntu || ${ID_LIKE:-} == *ubuntu* ]] && ok "Ubuntu-based system" \
    || warn "Not Ubuntu: the GNS3 PPA used by 01-install-host.sh only exists for Ubuntu."
fi

step "CPU virtualisation (VT-x / AMD-V)"
if grep -Eq 'vmx|svm' /proc/cpuinfo; then
  ok "Supported by the CPU"
else
  warn "No vmx/svm flag: enable Intel VT-x / AMD SVM in the BIOS/UEFI setup."
  problems=$((problems + 1))
fi

step "Memory"
mem_gb=$(awk '/MemTotal/ {printf "%d", $2/1024/1024}' /proc/meminfo)
info "${mem_gb} GB of RAM"
if (( mem_gb < 8 )); then
  warn "Less than 8 GB: run only OPNsense + 2-3 VMs at a time."
else
  ok "Enough for OPNsense + several VMs"
fi

step "Free disk space in $LAB_HOME"
mkdir -p "$LAB_HOME"
free_gb=$(df -BG --output=avail "$LAB_HOME" | tail -1 | tr -dc '0-9')
info "${free_gb} GB free"
if (( free_gb < 40 )); then
  warn "About 40 GB recommended (ISOs ~3 GB, templates ~15 GB, clones grow with use)."
  problems=$((problems + 1))
else
  ok "Enough disk space"
fi

step "Secure Boot"
if command -v mokutil >/dev/null; then
  sb=$(mokutil --sb-state 2>/dev/null)
  info "${sb:-unknown}"
  if [[ $sb == *enabled* ]]; then
    warn "Secure Boot is ON: during VirtualBox install you will set a MOK password,"
    warn "then at the next reboot choose 'Enroll MOK' on the blue screen and type it."
  fi
else
  info "mokutil not installed, cannot check (01-install-host.sh installs it)."
fi

step "KVM (conflicts with VirtualBox: VERR_VMX_IN_VMX_ROOT_MODE)"
if lsmod | grep -q '^kvm'; then
  warn "KVM modules are loaded: run  ./lab/hyperviseur/01-install-host.sh --unload-kvm  (or --blacklist-kvm)."
else
  ok "KVM not loaded"
fi

step "Tools already present"
for c in VBoxManage gns3 gns3server curl jq xorriso cpio bunzip2; do
  if command -v "$c" >/dev/null; then ok "$c"; else info "missing: $c"; fi
done

echo
if (( problems )); then
  warn "$problems blocking problem(s) above. Fix them before continuing."
  exit 1
fi
ok "Host looks ready. Next: ./lab/hyperviseur/01-install-host.sh"
