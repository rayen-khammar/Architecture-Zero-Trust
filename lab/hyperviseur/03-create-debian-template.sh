#!/usr/bin/env bash
# Phase 3 - Creates the Debian template VM "debian-lab" in VirtualBox.
#
# Usage: ./lab/hyperviseur/03-create-debian-template.sh [--auto | --manual] [--headless] [--force]
#   --auto      (default) hands-free install: a preseeded copy of the netinst ISO installs
#               Debian + Xfce + SSH + every lab package + the lab tools, then powers off.
#   --manual    attaches the normal netinst ISO + a small "LABTOOLS" CD. You install Debian by
#               hand (plan, section 3.2), then run the tools from the CD (the script tells you how).
#   --headless  no VirtualBox window during the auto install (it shows nothing useful anyway)
#   --force     delete an existing "debian-lab" VM first
#
# What ends up in the template (both modes):
#   /usr/local/sbin/lab-setup    turns a clone into admin / web / db / pc1 / ... in one command
#   /usr/local/sbin/lab-tests    runs the Phase 13 tests for the current machine
#   /usr/local/sbin/wg-client    WireGuard helper for client-ext
#   ~lab/opnsense-config/        the OPNsense config files from lab/opnsense/ (for the admin PC)
source "$(dirname "$0")/lib.sh"
not_root
need_cmd VBoxManage xorriso cpio gzip

MODE=auto; START_TYPE=gui; FORCE=0
for arg in "$@"; do
  case $arg in
    --auto) MODE=auto ;;
    --manual) MODE=manual ;;
    --headless) START_TYPE=headless ;;
    --force) FORCE=1 ;;
    -h|--help) sed -n '2,19p' "$0"; exit 0 ;;
    *) die "Unknown option: $arg" ;;
  esac
done

SRC_ISO="$ISO_DIR/debian-netinst.iso"
[[ -e $SRC_ISO ]] || die "No Debian ISO in $ISO_DIR. Run ./lab/hyperviseur/02-download-isos.sh first."
SRC_ISO=$(readlink -f "$SRC_ISO")
mkdir -p "$BUILD_DIR"

if vm_exists "$DEBIAN_VM"; then
  if (( FORCE )); then
    warn "Deleting existing VM '$DEBIAN_VM' (--force)"
    delete_vm "$DEBIAN_VM"
  else
    die "VM '$DEBIAN_VM' already exists. Use --force to rebuild it (this breaks existing GNS3 clones)."
  fi
fi

# ---- Lab tools (same content for both modes) ------------------------------------------------
step "Collecting lab tools (lab/hosts, lab/wireguard, lab/opnsense)"
TOOLS="$BUILD_DIR/labtools"
rm -rf "$TOOLS"; mkdir -p "$TOOLS/opnsense"
cp "$LAB_ROOT"/hosts/{template-prep,lab-setup,lab-tests}.sh "$LAB_ROOT"/wireguard/wg-client.sh "$TOOLS/"
shopt -s nullglob
opn_files=("$LAB_ROOT"/opnsense/*)
shopt -u nullglob
if (( ${#opn_files[@]} )); then
  cp -r "${opn_files[@]}" "$TOOLS/opnsense/"
  ok "OPNsense config files included: $(cd "$LAB_ROOT/opnsense" && ls | tr '\n' ' ')"
else
  warn "lab/opnsense/ is empty: the admin PC will not get a config to restore."
fi
printf 'LAB_USER=%q\n' "$LAB_USER" > "$TOOLS/lab.conf"

# ---- Build the ISO(s) -------------------------------------------------------------------
if [[ $MODE == auto ]]; then
  step "Building the preseeded installer ISO"
  WORK="$BUILD_DIR/debian-iso"
  rm -rf "$WORK"; mkdir -p "$WORK/stage"
  xorriso -osirrox on -indev "$SRC_ISO" -extract /install.amd/initrd.gz "$WORK/initrd.gz" 2>/dev/null
  chmod u+w "$WORK/initrd.gz"

  # Fill the preseed template
  preseed=$(<"$LAB_ROOT/hosts/preseed.cfg")
  preseed=${preseed//@HOSTNAME@/$DEBIAN_VM}
  preseed=${preseed//@USER@/$LAB_USER}
  preseed=${preseed//@PASSWORD@/$LAB_PASSWORD}
  preseed=${preseed//@KEYMAP@/$KEYMAP}
  preseed=${preseed//@TIMEZONE@/$TIMEZONE}
  printf '%s\n' "$preseed" > "$WORK/stage/preseed.cfg"
  cp -r "$TOOLS" "$WORK/stage/labtools"

  # Append preseed.cfg and labtools/ to the installer's initrd (Debian's documented method)
  gunzip "$WORK/initrd.gz"
  (cd "$WORK/stage" && find preseed.cfg labtools | cpio -H newc -o -A -F "$WORK/initrd" 2>/dev/null)
  gzip -9 "$WORK/initrd"

  # Boot menus that start the install immediately (BIOS = isolinux, EFI = grub)
  cat > "$WORK/isolinux.cfg" <<'EOF'
default autoinstall
prompt 0
timeout 0
label autoinstall
  kernel /install.amd/vmlinuz
  append initrd=/install.amd/initrd.gz priority=critical --- quiet
EOF
  cat > "$WORK/grub.cfg" <<'EOF'
set timeout=1
set default=0
menuentry 'Zero Trust lab - automated install' {
  linux /install.amd/vmlinuz priority=critical --- quiet
  initrd /install.amd/initrd.gz
}
EOF
  INSTALL_ISO="$BUILD_DIR/debian-lab-auto.iso"
  rm -f "$INSTALL_ISO"
  xorriso -indev "$SRC_ISO" -outdev "$INSTALL_ISO" \
    -map "$WORK/initrd.gz" /install.amd/initrd.gz \
    -map "$WORK/isolinux.cfg" /isolinux/isolinux.cfg \
    -map "$WORK/grub.cfg" /boot/grub/grub.cfg \
    -boot_image any replay 2>&1 | grep -iE 'error|fail' || true
  [[ -s $INSTALL_ISO ]] || die "ISO build failed"
  ok "Built $INSTALL_ISO"
else
  step "Building the LABTOOLS CD"
  INSTALL_ISO="$SRC_ISO"
  TOOLS_ISO="$BUILD_DIR/lab-tools.iso"
  rm -f "$TOOLS_ISO"
  xorriso -as mkisofs -quiet -V LABTOOLS -J -R -o "$TOOLS_ISO" "$TOOLS"
  ok "Built $TOOLS_ISO"
fi

# ---- Create the VM (3.1) ----------------------------------------------------------------
step "Creating VM '$DEBIAN_VM' (${DEBIAN_RAM} MB, ${DEBIAN_CPUS} CPU, ${DEBIAN_DISK_MB} MB disk, NAT)"
VBoxManage createvm --name "$DEBIAN_VM" --ostype Debian_64 --register >/dev/null
VBoxManage modifyvm "$DEBIAN_VM" \
  --memory "$DEBIAN_RAM" --cpus "$DEBIAN_CPUS" --vram 32 \
  --graphicscontroller vmsvga --firmware bios --rtcuseutc on --mouse usbtablet \
  --boot1 disk --boot2 dvd --boot3 none --boot4 none \
  --nic1 nat --nictype1 "$NIC_TYPE"
DISK="$(vm_folder)/$DEBIAN_VM/$DEBIAN_VM.vdi"
VBoxManage createmedium disk --filename "$DISK" --size "$DEBIAN_DISK_MB" --format VDI --variant Standard >/dev/null
VBoxManage storagectl "$DEBIAN_VM" --name SATA --add sata --controller IntelAhci --portcount 3
VBoxManage storageattach "$DEBIAN_VM" --storagectl SATA --port 0 --device 0 --type hdd --medium "$DISK"
VBoxManage storageattach "$DEBIAN_VM" --storagectl SATA --port 1 --device 0 --type dvddrive --medium "$INSTALL_ISO"
if [[ $MODE == manual ]]; then
  VBoxManage storageattach "$DEBIAN_VM" --storagectl SATA --port 2 --device 0 --type dvddrive --medium "$TOOLS_ISO"
fi
ok "VM created"

# ---- Install (3.2 - 3.4) ----------------------------------------------------------------
VBoxManage startvm "$DEBIAN_VM" --type "$START_TYPE" >/dev/null
if [[ $MODE == auto ]]; then
  step "Automated install running (15-40 min, depends on your connection)"
  info "Nothing to click. The VM powers itself off when the template is ready."
else
  step "Manual install"
  cat <<EOF
    In the VirtualBox window, follow the plan, section 3.2:
      Install (text) / hostname ${DEBIAN_VM} / empty root password / user ${LAB_USER}
      Software selection: Xfce + SSH server + standard system utilities (uncheck GNOME)
    Then, at the first boot, log in as ${LAB_USER} and run:
      sudo mount LABEL=LABTOOLS /mnt && sudo bash /mnt/template-prep.sh && sudo poweroff
    (template-prep.sh does all of section 3.3 for you.)
EOF
fi
wait_poweroff "$DEBIAN_VM"

# ---- Clean up (3.5) ---------------------------------------------------------------------
step "Removing the ISOs from the VM"
eject_dvds "$DEBIAN_VM"
ok "Template '$DEBIAN_VM' is ready."
warn "Do NOT start '$DEBIAN_VM' again in VirtualBox: GNS3 clones depend on it."
info "Next: ./lab/hyperviseur/04-create-opnsense-vm.sh"
