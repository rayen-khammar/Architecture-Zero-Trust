#!/usr/bin/env bash
# Phase 4 - Creates the OPNsense VM in VirtualBox and boots its installer.
# The install itself takes 5 clicks in the console (OPNsense has no unattended installer):
# the script prints them, waits for the VM to power off, then removes the ISO.
#
# Usage: ./lab/hyperviseur/04-create-opnsense-vm.sh [--force]
source "$(dirname "$0")/lib.sh"
not_root
need_cmd VBoxManage

FORCE=0
for arg in "$@"; do
  case $arg in
    --force) FORCE=1 ;;
    -h|--help) sed -n '2,6p' "$0"; exit 0 ;;
    *) die "Unknown option: $arg" ;;
  esac
done

ISO="$ISO_DIR/opnsense-dvd.iso"
[[ -e $ISO ]] || die "No OPNsense ISO in $ISO_DIR. Run ./lab/hyperviseur/02-download-isos.sh first."
ISO=$(readlink -f "$ISO")

if vm_exists "$OPN_VM"; then
  if (( FORCE )); then
    warn "Deleting existing VM '$OPN_VM' (--force)"
    delete_vm "$OPN_VM"
  else
    die "VM '$OPN_VM' already exists. Use --force to rebuild it."
  fi
fi

step "Creating VM '$OPN_VM' (FreeBSD 64-bit, ICH9, BIOS, ${OPN_RAM} MB, ${OPN_CPUS} CPU, ${OPN_DISK_MB} MB disk)"
VBoxManage createvm --name "$OPN_VM" --ostype FreeBSD_64 --register >/dev/null
# ICH9 chipset: allows more than 4 network cards. BIOS mode, no EFI.
# 5 cards already: em0 = NAT, em1-em4 not connected. GNS3 rewires all 5 later; having them now
# means OPNsense sees em0..em4 from its very first boot.
VBoxManage modifyvm "$OPN_VM" \
  --memory "$OPN_RAM" --cpus "$OPN_CPUS" --vram 16 \
  --chipset ich9 --firmware bios --rtcuseutc on --ioapic on \
  --boot1 disk --boot2 dvd --boot3 none --boot4 none \
  --nic1 nat  --nictype1 "$NIC_TYPE" \
  --nic2 null --nictype2 "$NIC_TYPE" \
  --nic3 null --nictype3 "$NIC_TYPE" \
  --nic4 null --nictype4 "$NIC_TYPE" \
  --nic5 null --nictype5 "$NIC_TYPE"
DISK="$(vm_folder)/$OPN_VM/$OPN_VM.vdi"
VBoxManage createmedium disk --filename "$DISK" --size "$OPN_DISK_MB" --format VDI --variant Standard >/dev/null
VBoxManage storagectl "$OPN_VM" --name SATA --add sata --controller IntelAhci --portcount 2
VBoxManage storageattach "$OPN_VM" --storagectl SATA --port 0 --device 0 --type hdd --medium "$DISK"
VBoxManage storageattach "$OPN_VM" --storagectl SATA --port 1 --device 0 --type dvddrive --medium "$ISO"
ok "VM created"

VBoxManage startvm "$OPN_VM" --type gui >/dev/null
step "Install OPNsense in the VirtualBox window"
cat <<'EOF'
    1. Wait for the login prompt (1-2 min). Log in with:  installer / opnsense
    2. Keymap: pick yours (or keep the default) -> Continue
    3. Choose  "Install (UFS)"  -> select the disk -> confirm
    4. Set a ROOT PASSWORD and WRITE IT DOWN -> "Complete Install"
    5. The VM reboots from the disk. Log in as root, choose  5) Power off system  -> y
EOF
info "(From another terminal you can also run:  VBoxManage controlvm $OPN_VM acpipowerbutton)"
wait_poweroff "$OPN_VM"

step "Removing the ISO"
eject_dvds "$OPN_VM"
ok "OPNsense is installed, powered off, without ISO."
info "Next: start the 'gns3' GUI once, then ./lab/hyperviseur/05-gns3-build-topology.sh"
