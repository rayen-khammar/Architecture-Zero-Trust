#!/bin/bash
# Verifie que les 5 VM clientes sont pretes (sans lancer les 4 tests de l'etat A).
# Sortie : backup/verification_vms_etatA.txt
source /c/P2-etatA/scripts/vms/labenv.sh
OUT=/c/P2-etatA/backup/verification_vms_etatA.txt

check() { # port gw
  local port=$1 gw=$2
  vm "$port" "bash -s" <<EOF
echo "## \$(hostname)  -  \$(date '+%F %T %Z')"
ip -br -4 addr show enp0s3
echo "route par defaut : \$(ip -4 route show default)"
echo "route IPv6 par defaut : \$(ip -6 route show default | grep -q . && echo PRESENTE || echo aucune)"
curl -s -m 4 -o /dev/null -4 https://deb.debian.org/ && echo "Internet IPv4 : JOIGNABLE (anormal)" || echo "Internet IPv4 : non (normal, isole)"
curl -s -m 4 -o /dev/null -6 https://deb.debian.org/ && echo "Internet IPv6 : JOIGNABLE (anormal)" || echo "Internet IPv6 : non (normal, isole)"
ping -c1 -W1 $gw >/dev/null 2>&1; echo "passerelle $gw (ARP) : \$(ip neigh show $gw | awk '{print \$5, \$NF}')"
echo "ports en ecoute : \$(sudo ss -Hltn | awk '{print \$4}' | sort -u | tr '\n' ' ')"
EOF
}

{
  echo "# Verification des VM clientes - etat A ($(date '+%F %T'))"
  echo
  check 2231 192.168.100.1
  echo
  check 2232 192.168.100.1
  vm 2232 'PATH=$PATH:/usr/sbin; printf "outils : "; for t in nmap hydra hping3 mariadb; do command -v $t >/dev/null && printf "%s " $t; done; echo'
  echo
  check 2233 10.0.10.1
  vm 2233 'printf "nginx local HTTP : "; curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1/; printf "nginx local HTTPS : "; curl -sk -o /dev/null -w "%{http_code}\n" https://127.0.0.1/'
  vm 2233 'echo "flux nominal srv-web -> srv-bdd:3306 (regle DMZ 210) :"; mariadb -e "SELECT COUNT(*) AS clients FROM clients" 2>&1'
  echo
  check 2234 10.0.20.1
  vm 2234 'printf "DNS via le pare-feu : "; dig +short +time=2 @10.0.20.1 fw-etatA.lab.local'
  echo
  check 2235 10.0.20.1
  vm 2235 'printf "DNS via le pare-feu : "; dig +short +time=2 @10.0.20.1 fw-etatA.lab.local; printf "outils : "; for t in nmap hydra mariadb; do command -v $t >/dev/null && printf "%s " $t; done; echo'
} 2>&1 | tr -d '\r' | tee "$OUT"
