#!/usr/bin/env bash
# Runs INSIDE the debian-lab template, once, as root. Does section 3.3 of the plan:
# installs the lab packages, the lab tools and the OPNsense config, disables nginx/MariaDB,
# boots without desktop, and resets machine-id so every GNS3 clone gets its own.
#
#   manual mode:  sudo mount LABEL=LABTOOLS /mnt && sudo bash /mnt/template-prep.sh && sudo poweroff
#   auto mode:    run automatically by the Debian installer (with --no-apt)
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo "Run with sudo." >&2; exit 1; }

SRC="$(cd "$(dirname "$0")" && pwd)"
LAB_USER=lab
# shellcheck disable=SC1091
[[ -f $SRC/lab.conf ]] && . "$SRC/lab.conf"

PKGS=(curl netcat-openbsd nmap tcpdump iproute2 iputils-ping ifupdown nginx mariadb-server
      wireguard-tools firefox-esr python3 sudo)

if [[ ${1:-} != --no-apt ]]; then
  echo "==> Installing lab packages (needs the NAT adapter / internet)"
  apt-get update
  DEBIAN_FRONTEND=noninteractive apt-get install -y "${PKGS[@]}"
  if ! dpkg -s xfce4 >/dev/null 2>&1; then
    echo "==> Xfce / SSH missing (software selection skipped?): installing them (plan 3.4)"
    DEBIAN_FRONTEND=noninteractive apt-get install -y tasksel
    tasksel install standard ssh-server xfce-desktop
  fi
fi

echo "==> sudo rights for $LAB_USER"
usermod -aG sudo "$LAB_USER"

echo "==> Lab tools -> /usr/local/sbin"
install -m 0755 "$SRC/lab-setup.sh" /usr/local/sbin/lab-setup
install -m 0755 "$SRC/lab-tests.sh" /usr/local/sbin/lab-tests
install -m 0755 "$SRC/wg-client.sh" /usr/local/sbin/wg-client

if [[ -d $SRC/opnsense ]] && [[ -n $(ls -A "$SRC/opnsense" 2>/dev/null) ]]; then
  echo "==> OPNsense config -> /home/$LAB_USER/opnsense-config"
  mkdir -p "/home/$LAB_USER/opnsense-config"
  cp -r "$SRC/opnsense/." "/home/$LAB_USER/opnsense-config/"
  chown -R "$LAB_USER:$LAB_USER" "/home/$LAB_USER/opnsense-config"
fi

echo "==> Services off by default (each clone enables only what it needs)"
systemctl disable nginx mariadb 2>/dev/null || true
systemctl set-default multi-user.target

echo "==> Short GRUB menu"
sed -i 's/^GRUB_TIMEOUT=.*/GRUB_TIMEOUT=1/' /etc/default/grub
update-grub 2>/dev/null || true

echo "==> Unique machine-id per clone"
truncate -s 0 /etc/machine-id
rm -f /var/lib/dbus/machine-id
ln -sf /etc/machine-id /var/lib/dbus/machine-id

apt-get clean
echo "==> Template ready. Power it off and never start it again in VirtualBox."
