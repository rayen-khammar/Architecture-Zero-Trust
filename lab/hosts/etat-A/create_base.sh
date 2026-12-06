#!/bin/bash
# Cree la VM temporaire "etatA-base" (Debian 13 + cloud-init) qui sert de modele aux 5 VM clientes.
set -euo pipefail
export MSYS_NO_PATHCONV=1
VB="/c/Program Files/Oracle/VirtualBox/VBoxManage.exe"
NAME=etatA-base
VMDIR='C:\Users\israa\VirtualBox VMs\etatA-base'
BUILD='C:\P2-etatA\build'
PY=/c/P2-etatA/.venv/Scripts/python.exe

mkdir -p /c/P2-etatA/build/logs
"$PY" 'C:\P2-etatA\scripts\vms\make_seed.py' 'C:\P2-etatA\scripts\vms\base' "$BUILD\\seed-base.iso"

"$VB" createvm --name "$NAME" --ostype Debian13_64 --register
"$VB" modifyvm "$NAME" --memory 1024 --cpus 2 --firmware bios --rtc-use-utc on \
  --graphicscontroller vmsvga --vram 16 --audio-enabled off --usb-ohci off \
  --boot1 disk --boot2 none --boot3 none --boot4 none \
  --nic1 none \
  --nic2 nat --nictype2 82540EM --natpf2 "ssh,tcp,127.0.0.1,2230,,22" \
  --uart1 0x3F8 4 --uart-mode1 file "$BUILD\\logs\\$NAME-serial.log"
"$VB" storagectl "$NAME" --name SATA --add sata --controller IntelAhci --portcount 2
"$VB" clonemedium disk "$BUILD\\deb13-generic.vdi" "$VMDIR\\$NAME.vdi" --format VDI
"$VB" modifymedium disk "$VMDIR\\$NAME.vdi" --resize 8192
"$VB" storageattach "$NAME" --storagectl SATA --port 0 --device 0 --type hdd --medium "$VMDIR\\$NAME.vdi"
"$VB" storageattach "$NAME" --storagectl SATA --port 1 --device 0 --type dvddrive --medium "$BUILD\\seed-base.iso"
"$VB" startvm "$NAME" --type headless
