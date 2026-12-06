# Helper: SSH/SCP options so nothing is written outside C:\P2-etatA
export MSYS_NO_PATHCONV=1
export MSYS2_ARG_CONV_EXCL="*"
SSH_EXE="/c/Windows/System32/OpenSSH/ssh.exe"
SCP_EXE="/c/Windows/System32/OpenSSH/scp.exe"
SSH_OPTS=(-i C:/P2-etatA/id_ed25519_opnsense -o IdentitiesOnly=yes -o BatchMode=yes -o UserKnownHostsFile=C:/P2-etatA/known_hosts -o StrictHostKeyChecking=yes -o ConnectTimeout=10 -o IPQoS=none -o ServerAliveInterval=5 -o ServerAliveCountMax=6)
fw()    { "$SSH_EXE" "${SSH_OPTS[@]}" root@10.0.20.1 "$@"; }
fw_get(){ "$SCP_EXE" "${SSH_OPTS[@]}" "root@10.0.20.1:$1" "$2"; }
fw_put(){ "$SCP_EXE" "${SSH_OPTS[@]}" "$1" "root@10.0.20.1:$2"; }
# Run a /bin/sh script (read from stdin) on the firewall
fwsh()  { "$SSH_EXE" "${SSH_OPTS[@]}" root@10.0.20.1 '/bin/sh -s'; }
