#!/bin/bash
# A lancer apres create_base.sh : attend la fin de cloud-init dans etatA-base, la "scelle" puis l'eteint.
# Ordre complet de reconstruction : create_base.sh -> seal_base.sh -> build_clones.sh -> verify_vms.sh
set -euo pipefail
source /c/P2-etatA/scripts/vms/labenv.sh
vm_wait 2230 || { echo "etatA-base ne repond pas en SSH" >&2; exit 1; }
vm 2230 'cloud-init status --wait >/dev/null; cloud-init status'

vmsh 2230 <<'EOF'
set -e
export DEBIAN_FRONTEND=noninteractive
apt-get install -y -q curl netcat-openbsd tcpdump iputils-ping traceroute nano less bind9-dnsutils >/dev/null
# Carte 2 (NAT, gestion) en DHCP par son nom, valable pour tous les clones
rm -f /etc/netplan/50-cloud-init.yaml
cat > /etc/netplan/60-mgmt.yaml <<'Y'
network:
  version: 2
  ethernets:
    enp0s8:
      dhcp4: true
      dhcp6: false
      optional: true
Y
chmod 600 /etc/netplan/60-mgmt.yaml
touch /etc/cloud/cloud-init.disabled
cat > /etc/systemd/system/ssh-hostkeys.service <<'U'
[Unit]
Description=Generate SSH host keys if missing
Before=ssh.service
ConditionPathExists=!/etc/ssh/ssh_host_ed25519_key
[Service]
Type=oneshot
ExecStart=/usr/bin/ssh-keygen -A
[Install]
WantedBy=multi-user.target
U
systemctl enable ssh-hostkeys.service
apt-get clean
rm -f /etc/ssh/ssh_host_*
truncate -s0 /etc/machine-id
rm -f /var/lib/dbus/machine-id
echo sealed
EOF

"$VB" controlvm etatA-base acpipowerbutton
for i in $(seq 1 30); do
  "$VB" showvminfo etatA-base --machinereadable | tr -d '\r' | grep -q '^VMState="poweroff"' && break
  ping -n 3 127.0.0.1 >/dev/null
done
"$VB" storageattach etatA-base --storagectl SATA --port 1 --device 0 --type dvddrive --medium emptydrive
echo "etatA-base prete pour le clonage"
