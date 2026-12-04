#!/usr/bin/env bash
# wg-client - WireGuard helper for client-ext (plan, section 11.2).
# Installed in the template as /usr/local/sbin/wg-client.
#
#   sudo wg-client keys                 create the client key pair, print the PUBLIC key
#                                       -> paste it in OPNsense: VPN > WireGuard > Peers
#   sudo wg-client up <OPNSENSE_PUBKEY> write /etc/wireguard/wg0.conf and start the tunnel
#   sudo wg-client down                 stop the tunnel
#   sudo wg-client status               wg show + routes
#   sudo wg-client boot                 start the tunnel automatically at every boot
#
# Environment overrides: ENDPOINT (192.168.100.1:51820), ADDRESS (10.0.30.2/32),
#                        ALLOWED (10.0.30.0/24, 10.0.23.100/32, 10.0.22.50/32, 10.0.10.10/32)
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo "Run with sudo." >&2; exit 1; }

DIR=/etc/wireguard
ENDPOINT=${ENDPOINT:-192.168.100.1:51820}
ADDRESS=${ADDRESS:-10.0.30.2/32}
ALLOWED=${ALLOWED:-10.0.30.0/24, 10.0.23.100/32, 10.0.22.50/32, 10.0.10.10/32}

keys() {
  mkdir -p "$DIR"; chmod 700 "$DIR"
  if [[ ! -s $DIR/priv ]]; then
    (umask 077; wg genkey > "$DIR/priv")
    wg pubkey < "$DIR/priv" > "$DIR/pub"
    echo "New key pair created in $DIR."
  fi
  echo
  echo "client-ext PUBLIC key (give this one to OPNsense, peer 'client-ext', Allowed IPs 10.0.30.2/32):"
  echo
  echo "    $(cat "$DIR/pub")"
  echo
}

case ${1:-} in
  keys) keys ;;
  up)
    [[ -n ${2:-} ]] || { echo "Usage: sudo wg-client up <OPNsense instance public key>" >&2; exit 1; }
    [[ -s $DIR/priv ]] || keys
    (umask 077; cat > "$DIR/wg0.conf" <<EOF
[Interface]
PrivateKey = $(cat "$DIR/priv")
Address = $ADDRESS

[Peer]
PublicKey = $2
Endpoint = $ENDPOINT
AllowedIPs = $ALLOWED
PersistentKeepalive = 25
EOF
)
    wg-quick down wg0 2>/dev/null || true
    wg-quick up wg0
    sleep 3
    wg show wg0
    echo
    echo "Look for a 'latest handshake' line above. Then: ping -c 3 10.0.30.1 ; lab-tests"
    ;;
  down) wg-quick down wg0 ;;
  status) wg show; echo; ip route | grep -E 'wg0|10\.' || true ;;
  boot) systemctl enable wg-quick@wg0 && echo "wg0 will start at boot." ;;
  *) sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'; exit 1 ;;
esac
