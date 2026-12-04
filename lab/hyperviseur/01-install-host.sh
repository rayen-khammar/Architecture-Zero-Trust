#!/usr/bin/env bash
# Phase 1 - Installs VirtualBox, GNS3 and the tools the other scripts need, then adds you
# to the vboxusers / ubridge / wireshark groups.
#
# Usage: ./lab/hyperviseur/01-install-host.sh [--unload-kvm] [--blacklist-kvm]
#   --unload-kvm     unload the KVM modules now (until the next reboot)
#   --blacklist-kvm  unload them and keep them off for good (/etc/modprobe.d/blacklist-kvm.conf)
source "$(dirname "$0")/lib.sh"
not_root

UNLOAD_KVM=0; BLACKLIST_KVM=0
for arg in "$@"; do
  case $arg in
    --unload-kvm)    UNLOAD_KVM=1 ;;
    --blacklist-kvm) UNLOAD_KVM=1; BLACKLIST_KVM=1 ;;
    -h|--help) sed -n '2,8p' "$0"; exit 0 ;;
    *) die "Unknown option: $arg" ;;
  esac
done

step "Asking for sudo once"
sudo -v

step "Base tools (curl, jq, xorriso, cpio, bzip2, mokutil...)"
sudo apt-get update
sudo apt-get install -y software-properties-common curl wget jq xorriso cpio bzip2 gzip mokutil

step "1.1 VirtualBox"
sudo add-apt-repository -y multiverse >/dev/null
sudo apt-get update
# Secure Boot: the installer asks for a MOK password here. Write it down!
sudo apt-get install -y virtualbox
ok "VirtualBox $(VBoxManage --version 2>/dev/null || echo '(version check needs a reboot if Secure Boot is on)')"

step "1.2 GNS3 (PPA ppa:gns3/ppa)"
sudo add-apt-repository -y ppa:gns3/ppa
sudo apt-get update
# Pre-answer the Wireshark question (non-root capture = yes); ubridge may still ask: answer YES.
echo "wireshark-common wireshark-common/install-setuid boolean true" | sudo debconf-set-selections
sudo apt-get install -y gns3-gui gns3-server

step "Groups: vboxusers, ubridge, wireshark"
for g in vboxusers ubridge wireshark; do
  if getent group "$g" >/dev/null; then
    sudo usermod -aG "$g" "$USER"
    ok "added $USER to $g"
  else
    warn "group $g does not exist (package not installed?)"
  fi
done

if (( UNLOAD_KVM )); then
  step "1.3 Unloading KVM"
  if grep -q vmx /proc/cpuinfo; then kmod=kvm_intel; else kmod=kvm_amd; fi
  sudo modprobe -r "$kmod" kvm || warn "Could not unload KVM (a VM using it may still be running)."
  if (( BLACKLIST_KVM )); then
    printf 'blacklist %s\nblacklist kvm\n' "$kmod" | sudo tee /etc/modprobe.d/blacklist-kvm.conf >/dev/null
    ok "KVM blacklisted permanently (/etc/modprobe.d/blacklist-kvm.conf)"
  fi
fi

step "1.4 Check"
info "VBoxManage: $(VBoxManage --version 2>&1 | head -1)"
info "GNS3      : $(gns3 --version 2>/dev/null || echo installed)"
free -h | sed 's/^/    /'

cat <<EOF

${C_BLD}Done.${C_RST} Before going further:
  1. ${C_YLW}Log out and log back in${C_RST} (or reboot) so the new groups apply.
     Check with:  groups   -> must list vboxusers and ubridge
  2. If Secure Boot is on: reboot, choose "Enroll MOK" on the blue screen, type the password.
  3. Start 'gns3' once, choose "Run appliances on my local computer", and check that
     Edit > Preferences > VirtualBox finds VBoxManage.

Next: ./lab/hyperviseur/02-download-isos.sh
EOF
