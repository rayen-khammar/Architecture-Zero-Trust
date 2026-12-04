#!/usr/bin/env bash
# lab-tests - runs the Phase 13 tests that belong to this machine and prints PASS / FAIL.
# Installed in the template as /usr/local/sbin/lab-tests. The role comes from /etc/lab-role
# (written by lab-setup) or from the first argument.
#
#   lab-tests            run the tests of this machine
#   lab-tests web        run them as if this machine were "web"
#
# A log is saved in ~/evidence/ for the report. Keep Firewall > Log Files > Live View open
# on the admin PC while it runs: the blocked tests show up there with the rule that blocked them.
set -uo pipefail

ROLE=${1:-$(cat /etc/lab-role 2>/dev/null || hostname)}
RUN_AS=${SUDO_USER:-$(id -un)}
EVID="$(getent passwd "$RUN_AS" | cut -d: -f6)/evidence"
mkdir -p "$EVID"
[[ $EUID -eq 0 ]] && chown "$RUN_AS:" "$EVID"
LOG="$EVID/tests-$ROLE-$(date +%Y%m%d-%H%M%S).log"
exec > >(tee "$LOG") 2>&1

PASS=0; FAIL=0
if [[ -t 1 ]]; then G=$'\e[32m'; R=$'\e[31m'; N=$'\e[0m'; else G=""; R=""; N=""; fi
result() { # ok? description detail
  if [[ $1 == 1 ]]; then PASS=$((PASS+1)); printf '%sPASS%s  %-46s %s\n' "$G" "$N" "$2" "$3"
  else FAIL=$((FAIL+1)); printf '%sFAIL%s  %-46s %s\n' "$R" "$N" "$2" "$3"; fi
}

# port <host> <port> <open|blocked> <description>
port() {
  local out
  out=$(nc -vz -w 3 "$1" "$2" 2>&1); local rc=$?
  if [[ $3 == open ]]; then
    [[ $rc == 0 ]] && result 1 "$4" "connected" || result 0 "$4" "expected open: ${out##*: }"
  else
    if [[ $rc == 0 ]]; then result 0 "$4" "connected, but should be blocked"
    elif [[ $out == *refused* ]]; then result 0 "$4" "refused: packet reached the host, firewall did not block"
    else result 1 "$4" "timeout (blocked by the firewall)"; fi
  fi
}

# http <url> <ok|blocked> <description>
http() {
  local code
  code=$(curl -ks -o /dev/null -m 5 -w '%{http_code}' "$1"); local rc=$?
  if [[ $2 == ok ]]; then
    [[ $rc == 0 && $code =~ ^[23] ]] && result 1 "$3" "HTTP $code" || result 0 "$3" "expected an answer, got ${code:-nothing} (curl $rc)"
  else
    [[ $rc != 0 ]] && result 1 "$3" "no answer (blocked)" || result 0 "$3" "HTTP $code, should be blocked"
  fi
}

# ping <host> <ok|blocked> <description>
pingt() {
  if ping -c 3 -W 2 "$1" >/dev/null 2>&1; then
    [[ $2 == ok ]] && result 1 "$3" "replies" || result 0 "$3" "replies, should be blocked"
  else
    [[ $2 == ok ]] && result 0 "$3" "no reply" || result 1 "$3" "no reply (blocked)"
  fi
}

echo "Zero Trust lab - tests for '$ROLE' - $(date)"
echo "$(ip -br addr | grep -v '^lo')"
echo "------------------------------------------------------------------------------"

case $ROLE in
  admin)
    pingt 10.0.23.1                  ok      "Gateway (ADMIN 10.0.23.1)"
    http  https://10.0.23.1          ok      "OPNsense web UI (anti-lockout)"
    port  10.0.10.10 22   open       "Admin -> web SSH (ADMIN-to-SSH)"
    port  10.0.22.50 22   open       "Admin -> db SSH (ADMIN-to-SSH)"
    port  10.0.21.10 22   blocked    "Admin -> pc1 SSH (not in SSH_NETS)"
    port  10.0.22.50 3306 blocked    "Admin -> db 3306 (only SSH allowed)"
    ;;
  web)
    pingt 10.0.10.1                  ok      "Gateway (DMZ 10.0.10.1)"
    port  10.0.22.50 3306 open       "Web -> DB 3306 (WEB-to-DB)"
    port  10.0.23.100 22  blocked    "Web -> admin SSH (DMZ-deny)"
    http  http://192.168.100.20      blocked "Web -> WAN HTTP (DMZ-deny)"
    ;;
  pc1|pc2)
    pingt 10.0.21.1                  ok      "Gateway (EMP 10.0.21.1)"
    port  10.0.22.50 3306 blocked    "Employee PC -> DB 3306 (EMP-block-internal)"
    http  http://10.0.10.10          blocked "Employee PC -> web DMZ (EMP-block-internal)"
    port  10.0.23.100 22  blocked    "Employee PC -> admin SSH"
    http  http://192.168.100.20      ok      "Employee PC -> WAN HTTP (EMP-to-WAN-HTTP(S))"
    ;;
  db)
    pingt 10.0.22.1                  ok      "Gateway (SERV 10.0.22.1)"
    http  http://10.0.10.10          blocked "DB -> web (no pass rule on SERV)"
    http  http://192.168.100.20      blocked "DB -> WAN (no pass rule on SERV)"
    ;;
  attaquant)
    pingt 192.168.100.1              blocked "Ping OPNsense WAN (no ICMP rule on WAN)"
    http  http://10.0.10.10          ok      "WAN -> web HTTP (WAN-to-WEB)"
    port  10.0.10.10 22   blocked    "WAN -> web SSH (only 80/443)"
    port  10.0.22.50 3306 blocked    "WAN -> db 3306 (WAN-block-internal)"
    port  10.0.23.100 22  blocked    "WAN -> admin SSH (WAN-block-internal)"
    port  10.0.21.10 22   blocked    "WAN -> pc1 SSH (WAN-block-internal)"
    ;;
  client-ext)
    if ip link show wg0 >/dev/null 2>&1; then
      # with the tunnel up, 10.0.10.10 goes through wg0 (AllowedIPs), where only SSH is allowed
      hs=$(sudo -n wg show wg0 latest-handshakes 2>/dev/null | awk '{print $2}')
      [[ -n $hs && $hs != 0 ]] && result 1 "VPN handshake (wg show)" "last $(( $(date +%s) - hs ))s ago" \
                               || result 0 "VPN handshake (wg show)" "no handshake (or run with sudo)"
      pingt 10.0.30.1                ok      "VPN -> tunnel gateway 10.0.30.1"
      port  10.0.23.100 22  open     "VPN -> admin SSH (SSH_TARGETS)"
      port  10.0.22.50 22   open     "VPN -> db SSH (SSH_TARGETS)"
      port  10.0.10.10 22   open     "VPN -> web SSH (SSH_TARGETS)"
      port  10.0.22.50 3306 blocked  "VPN -> db 3306 (only port 22 allowed)"
      echo "      (WAN -> web HTTP is tested with the tunnel down: sudo wg-client down)"
    else
      echo "      (wg0 is down: VPN tests skipped. Bring it up with: sudo wg-client up <key>)"
      http  http://10.0.10.10        ok      "WAN -> web HTTP (WAN-to-WEB)"
      port  10.0.22.50 3306 blocked  "WAN -> db 3306 without VPN"
    fi
    ;;
  *) echo "Unknown role '$ROLE'. Run sudo lab-setup <role> first, or: lab-tests <role>"; exit 2 ;;
esac

echo "------------------------------------------------------------------------------"
echo "$PASS passed, $FAIL failed.  Log: $LOG"
(( FAIL == 0 ))
