#!/usr/bin/env bash
# lab-setup - turns a fresh debian-lab clone into one of the lab machines (plan, phase 8).
# Installed in the template as /usr/local/sbin/lab-setup.
#
#   sudo lab-setup <role>     role = admin | attaquant | client-ext | web | pc1 | pc2 | db
#   lab-setup --list          show the addressing plan
#
# It sets the hostname, a static IP (persistent, in /etc/network/interfaces), the gateway or
# the WAN route (persistent too, no need to redo it after a reboot), new SSH host keys, and
# starts the service the role needs (nginx, the 3306 listener, the HTTP server...).
set -euo pipefail

# role      switch  address/mask           gateway       extra
TABLE='
admin       ADMIN   10.0.23.100/24         10.0.23.1     desktop
attaquant   WAN     192.168.100.10/24      -             wanroute
client-ext  WAN     192.168.100.20/24      -             wanroute,http
web         DMZ     10.0.10.10/24          10.0.10.1     nginx
pc1         EMP     10.0.21.10/24          10.0.21.1     -
pc2         EMP     10.0.21.11/24          10.0.21.1     -
db          SERV    10.0.22.50/24          10.0.22.1     dblistener
'
# WAN machines have no default gateway: they reach the 10.0.0.0/8 lab networks through
# OPNsense's WAN address. (The plan routes only 10.0.10.0/24; routing all of 10/8 makes
# "WAN -> internal" tests end in a firewall timeout logged by OPNsense, instead of
# "network unreachable" on the attacker itself.)
WAN_ROUTE_NET=10.0.0.0/8
WAN_ROUTE_GW=192.168.100.1

usage() { sed -n '2,11p' "$0" | sed 's/^# \{0,1\}//'; exit "${1:-0}"; }

case ${1:-} in
  ""|-h|--help) usage ;;
  --list) printf '%-11s %-7s %-22s %-13s %s\n' ROLE SWITCH ADDRESS GATEWAY EXTRA; echo "$TABLE" | sed '/^$/d'; exit 0 ;;
esac
[[ $EUID -eq 0 ]] || { echo "Run with sudo: sudo lab-setup $1" >&2; exit 1; }

ROLE=$1
LINE=$(awk -v r="$ROLE" '$1==r' <<<"$TABLE")
[[ -n $LINE ]] || { echo "Unknown role '$ROLE'." >&2; usage 1; }
read -r _ SWITCH ADDR GW EXTRA <<<"$LINE"
has() { [[ ,$EXTRA, == *,$1,* ]]; }

NIC=$(ip -o link show | awk -F': ' '$2 != "lo" {sub(/@.*/, "", $2); print $2; exit}')
[[ -n $NIC ]] || { echo "No network card found." >&2; exit 1; }

echo "==> $ROLE  ($SWITCH switch)  $NIC = $ADDR  gateway ${GW/-/none}"

echo "==> Hostname"
hostnamectl set-hostname "$ROLE"
if grep -q '^127\.0\.1\.1' /etc/hosts; then
  sed -i "s/^127\.0\.1\.1.*/127.0.1.1\t$ROLE/" /etc/hosts
else
  printf '127.0.1.1\t%s\n' "$ROLE" >> /etc/hosts
fi

echo "==> Network ($NIC static, managed by ifupdown)"
# NetworkManager comes with Xfce; it would fight ifupdown for the card
if systemctl is-enabled NetworkManager >/dev/null 2>&1; then
  systemctl disable --now NetworkManager >/dev/null 2>&1 || true
fi
{
  echo "# Written by lab-setup ($ROLE) - $(date -I)"
  echo "source /etc/network/interfaces.d/*"
  echo
  echo "auto lo"
  echo "iface lo inet loopback"
  echo
  echo "auto $NIC"
  echo "iface $NIC inet static"
  echo "    address $ADDR"
  [[ $GW != - ]] && echo "    gateway $GW"
  if has wanroute; then
    echo "    post-up ip route add $WAN_ROUTE_NET via $WAN_ROUTE_GW || true"
    echo "    pre-down ip route del $WAN_ROUTE_NET via $WAN_ROUTE_GW || true"
  fi
} > /etc/network/interfaces
pkill -f "dhclient.*$NIC" 2>/dev/null || true
ip addr flush dev "$NIC"
systemctl restart networking || ifup "$NIC"

echo "==> New SSH host keys (clones must not share them)"
if [[ ! -f /etc/lab-role ]]; then
  rm -f /etc/ssh/ssh_host_*
  ssh-keygen -A >/dev/null
fi
systemctl enable --now ssh >/dev/null 2>&1 || true
systemctl restart ssh 2>/dev/null || true

echo "==> Services for $ROLE"
systemctl disable --now nginx mariadb lab-db-listener lab-http >/dev/null 2>&1 || true

if has nginx; then
  echo "<h1>Zero Trust lab - web server (DMZ, $ADDR)</h1>" > /var/www/html/index.html
  systemctl enable --now nginx
  echo "    nginx listening on :80"
fi

if has dblistener; then
  cat > /etc/systemd/system/lab-db-listener.service <<'EOF'
[Unit]
Description=Zero Trust lab - test listener on TCP 3306 (stands in for MariaDB)
After=network-online.target

[Service]
ExecStart=/bin/sh -c 'exec nc -lk 3306 < /dev/null'
Restart=always

[Install]
WantedBy=multi-user.target
EOF
  systemctl daemon-reload
  systemctl enable --now lab-db-listener
  echo "    test listener on :3306 (service lab-db-listener)"
fi

if has http; then
  mkdir -p /srv/lab-http
  echo "<h1>Zero Trust lab - external site (client-ext, WAN)</h1>" > /srv/lab-http/index.html
  cat > /etc/systemd/system/lab-http.service <<'EOF'
[Unit]
Description=Zero Trust lab - "Internet" web server on TCP 80
After=network-online.target

[Service]
ExecStart=/usr/bin/python3 -m http.server 80 --directory /srv/lab-http
Restart=always

[Install]
WantedBy=multi-user.target
EOF
  systemctl daemon-reload
  systemctl enable --now lab-http
  echo "    HTTP server on :80 (service lab-http)"
fi

echo "$ROLE" > /etc/lab-role

echo
ip -br addr show "$NIC"
ip route | sed 's/^/    /'

if has desktop; then
  systemctl set-default graphical.target >/dev/null
  echo
  echo "admin uses the Xfce desktop. Reboot now with:  sudo reboot"
  echo "Then open Firefox at https://10.0.23.1 (OPNsense web UI)."
  [[ -d /home/lab/opnsense-config ]] && echo "Your OPNsense config to restore is in ~/opnsense-config/"
else
  echo
  echo "Done. Test with:  lab-tests"
fi
