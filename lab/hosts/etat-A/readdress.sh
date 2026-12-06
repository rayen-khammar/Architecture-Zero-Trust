#!/bin/bash
# Execute DANS une VM deja construite (root) : met a jour /etc/hosts (plan d'adressage du groupe),
# change eventuellement l'adresse du labo et installe des paquets supplementaires.
# Usage : readdress.sh <nouvelle ip/cidr | garder> [paquet ...]
set -euo pipefail
NEW=$1; shift
export DEBIAN_FRONTEND=noninteractive

if [ $# -gt 0 ]; then
  # Acces Internet temporaire par la carte NAT, le temps de l'installation (netplan apply le retire)
  ip route replace default via 10.0.3.2 dev enp0s8
  resolvectl dns enp0s8 10.0.3.3; resolvectl domain enp0s8 '~.'
  apt-get update -q >/dev/null
  apt-get install -y -q --no-install-recommends "$@" >/tmp/apt-extra.log 2>&1 || { tail -20 /tmp/apt-extra.log; exit 1; }
  resolvectl revert enp0s8
fi

sed -i '/# lab-etatA/,$d' /etc/hosts
cat >> /etc/hosts <<'EOF'
# lab-etatA : plan d'adressage
192.168.100.1  fw-wan
10.0.10.1      fw-dmz
10.0.20.1      fw-etatA fw-lan
192.168.100.10 attaquant
192.168.100.20 client-externe
10.0.10.10     srv-web
10.0.20.10     pc-employe1
10.0.20.11     pc-employe2
10.0.20.50     srv-bdd
10.0.20.100    pc-admin
EOF

if [ "$NEW" != "garder" ]; then
  sed -i "s#^      addresses: \[.*\]#      addresses: [$NEW]#" /etc/netplan/50-lab.yaml
fi
grep 'addresses: \[' /etc/netplan/50-lab.yaml
netplan generate
systemd-run --quiet --on-active=3 --unit="lab-readdress-$(date +%s)" /usr/sbin/netplan apply
echo "$(hostname) ok"
