#!/bin/bash
# Execute DANS un clone (root) : donne a la VM son role dans le labo etat A.
# Usage : role_setup.sh <role> <hostname> <ip/cidr> <passerelle> [dns]
#   role = client | attaquant | web | bdd | pc2
set -euo pipefail
ROLE=$1 HN=$2 ADDR=$3 GW=$4 DNS=${5:-}
export DEBIAN_FRONTEND=noninteractive

# --- Nom d'hote et plan d'adressage dans /etc/hosts
hostnamectl set-hostname "$HN"
sed -i '/^127\.0\.1\.1/d;/# lab-etatA/,$d' /etc/hosts
cat >> /etc/hosts <<EOF
127.0.1.1 $HN.lab.local $HN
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

# --- Pas de LLMNR / mDNS : evite du bruit multicast dans les journaux du pare-feu
mkdir -p /etc/systemd/resolved.conf.d
printf '[Resolve]\nLLMNR=no\nMulticastDNS=no\n' > /etc/systemd/resolved.conf.d/90-lab-no-llmnr.conf
systemctl restart systemd-resolved

# --- Paquets du role (installes tant que la carte NAT donne encore Internet)
case $ROLE in
  client)    PKGS="" ;;
  attaquant) PKGS="nmap hydra hping3 mariadb-client" ;;
  web)       PKGS="nginx mariadb-client openssl" ;;
  bdd)       PKGS="mariadb-server" ;;
  pc2)       PKGS="nmap hydra mariadb-client ntpsec-ntpdate" ;;
  *) echo "role inconnu: $ROLE" >&2; exit 1 ;;
esac
if [ -n "$PKGS" ]; then
  apt-get update -q >/dev/null
  apt-get install -y -q --no-install-recommends $PKGS >/tmp/apt-role.log 2>&1 || { tail -20 /tmp/apt-role.log; exit 1; }
fi

# --- Configuration propre au role
WORDLIST='123456
password
123456789
admin
root
toor
qwerty
azerty
letmein
debian
lab
changeme
P@ssw0rd
welcome
abc123
admin123
motdepasse
soleil
iloveyou
000000'

case $ROLE in
  web)
    mkdir -p /etc/nginx/ssl
    [ -f /etc/nginx/ssl/srv-web.key ] || openssl req -x509 -nodes -newkey rsa:2048 -days 825 \
      -subj "/CN=srv-web.lab.local" -keyout /etc/nginx/ssl/srv-web.key -out /etc/nginx/ssl/srv-web.crt 2>/dev/null
    cat > /etc/nginx/sites-available/default <<'N'
server {
    listen 80 default_server;
    listen 443 ssl default_server;
    ssl_certificate     /etc/nginx/ssl/srv-web.crt;
    ssl_certificate_key /etc/nginx/ssl/srv-web.key;
    root /var/www/html;
    index index.html;
    server_name _;
    location / { try_files $uri $uri/ =404; }
}
N
    cat > /var/www/html/index.html <<'H'
<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><title>Serveur web DMZ - etat A</title></head>
<body><h1>Serveur web de la DMZ</h1>
<p>srv-web (10.0.10.10) - laboratoire pare-feu, etat A.</p></body></html>
H
    rm -f /var/www/html/index.nginx-debian.html
    systemctl enable nginx >/dev/null 2>&1
    systemctl restart nginx
    # Identifiants de l'application web pour le flux nominal web -> BDD (regle DMZ 210)
    cat > /home/lab/.my.cnf <<'C'
[client]
host=10.0.20.50
user=webapp
password=WebApp-2026
database=siteweb
C
    chown lab:lab /home/lab/.my.cnf; chmod 600 /home/lab/.my.cnf
    ;;
  bdd)
    sed -i 's/^bind-address.*/bind-address            = 0.0.0.0/' /etc/mysql/mariadb.conf.d/50-server.cnf
    systemctl enable mariadb >/dev/null 2>&1
    systemctl restart mariadb
    mariadb <<'SQL'
CREATE DATABASE IF NOT EXISTS siteweb;
CREATE TABLE IF NOT EXISTS siteweb.clients (
  id INT AUTO_INCREMENT PRIMARY KEY,
  nom VARCHAR(60) NOT NULL,
  email VARCHAR(100) NOT NULL,
  ville VARCHAR(40) NOT NULL);
INSERT INTO siteweb.clients (nom, email, ville)
  SELECT * FROM (SELECT 'Client Fictif 1', 'client1@exemple.test', 'Tunis' UNION ALL
                 SELECT 'Client Fictif 2', 'client2@exemple.test', 'Sfax' UNION ALL
                 SELECT 'Client Fictif 3', 'client3@exemple.test', 'Sousse') AS t
  WHERE NOT EXISTS (SELECT 1 FROM siteweb.clients);
CREATE USER IF NOT EXISTS 'webapp'@'10.0.10.10' IDENTIFIED BY 'WebApp-2026';
GRANT SELECT, INSERT, UPDATE, DELETE ON siteweb.* TO 'webapp'@'10.0.10.10';
FLUSH PRIVILEGES;
SQL
    ;;
  attaquant|pc2)
    printf '%s\n' "$WORDLIST" > /home/lab/wordlist.txt
    printf '%s\n' root admin lab debian user > /home/lab/users.txt
    chown lab:lab /home/lab/wordlist.txt /home/lab/users.txt
    # ntpdate (scenario N3 de P6) doit etre dans le PATH de l'utilisateur lab
    if [ -x /usr/sbin/ntpdate ]; then ln -sf /usr/sbin/ntpdate /usr/local/bin/ntpdate; fi
    ;;
esac

# --- Reseau final
# Carte 2 (NAT) = gestion uniquement : pas de route par defaut ni de DNS par elle.
cat > /etc/netplan/60-mgmt.yaml <<'Y'
network:
  version: 2
  ethernets:
    enp0s8:
      dhcp4: true
      dhcp6: false
      accept-ra: false
      optional: true
      dhcp4-overrides:
        use-routes: false
        use-dns: false
Y
# Carte 1 = reseau du labo, adresse fixe, passerelle = OPNsense
{
  echo "network:"
  echo "  version: 2"
  echo "  ethernets:"
  echo "    enp0s3:"
  echo "      addresses: [$ADDR]"
  echo "      routes:"
  echo "        - to: default"
  echo "          via: $GW"
  if [ -n "$DNS" ]; then
    echo "      nameservers:"
    echo "        addresses: [$DNS]"
    echo "        search: [lab.local]"
  fi
} > /etc/netplan/50-lab.yaml
chmod 600 /etc/netplan/*.yaml
netplan generate
# Applique apres la fin de la session SSH, pour ne pas la couper
systemd-run --quiet --on-active=3 --unit=lab-netapply /usr/sbin/netplan apply
echo "role $ROLE ok sur $HN ($ADDR via $GW)"
