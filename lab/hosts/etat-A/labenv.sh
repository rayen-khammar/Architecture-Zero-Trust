# Aide SSH vers les VM clientes, via leur carte NAT de gestion (127.0.0.1:<port>).
# Usage : source scripts/vms/labenv.sh ; vm 2231 'commande'  |  vmsh 2231 < script.sh
export MSYS_NO_PATHCONV=1
export MSYS2_ARG_CONV_EXCL="*"
VB="/c/Program Files/Oracle/VirtualBox/VBoxManage.exe"
SSH_EXE="/c/Windows/System32/OpenSSH/ssh.exe"
SCP_EXE="/c/Windows/System32/OpenSSH/scp.exe"
LAB_SSH_OPTS=(-i C:/P2-etatA/id_ed25519_lab -o IdentitiesOnly=yes -o BatchMode=yes
  -o UserKnownHostsFile=C:/P2-etatA/known_hosts_vms -o StrictHostKeyChecking=accept-new
  -o ConnectTimeout=5 -o IPQoS=none -o ServerAliveInterval=5 -o ServerAliveCountMax=6)
vm()    { local p=$1; shift; "$SSH_EXE" "${LAB_SSH_OPTS[@]}" -p "$p" lab@127.0.0.1 "$@"; }
vmsh()  { local p=$1; shift; "$SSH_EXE" "${LAB_SSH_OPTS[@]}" -p "$p" lab@127.0.0.1 'sudo /bin/bash -s' "$@"; }
vm_put(){ "$SCP_EXE" "${LAB_SSH_OPTS[@]}" -P "$1" "$2" "lab@127.0.0.1:$3"; }
# Attendre qu'une VM reponde en SSH (max ~5 min)
vm_wait(){ local p=$1 i; for i in $(seq 1 60); do vm "$p" true 2>/dev/null && return 0; ping -n 6 127.0.0.1 >/dev/null; done; return 1; }
