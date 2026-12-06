#!/bin/sh
# deploy.sh <revision-file-suffix>
# Runs detached on the firewall (daemon), so an SSH disconnect cannot interrupt it.
# install candidate -> validate with MVC models -> apply like the GUI does.
# Any failure restores config_before.xml automatically.
W=/root/etatA
REV=$1
exec >> $W/deploy.log 2>&1
echo "=== $(date) deploy start (rev $REV)"

fail() {
    echo "!!! $(date) $1 -> restoring config_before.xml"
    cat $W/config_before.xml > /conf/config.xml
    rm -f /conf/backup/config-$REV.xml
    if [ "$2" = "reload" ]; then /usr/local/etc/rc.reload_all; fi
    echo "=== DEPLOY FAILED"
    exit 1
}

if [ "$(sha256 -q /conf/config.xml)" != "$(sha256 -q $W/config_before.xml)" ]; then
    echo "live config.xml differs from config_before.xml, nothing done"
    echo "=== DEPLOY FAILED"
    exit 1
fi

php $W/capture_old.php || { echo "capture_old failed"; echo "=== DEPLOY FAILED"; exit 1; }

cat $W/config_etatA_candidate.xml > /conf/config.xml
cp -p /conf/config.xml /conf/backup/config-$REV.xml   # appears in System > Configuration > History

echo "--- validation"
php $W/validate.php || fail "validation failed"
echo "=== $(date) validation OK, applying"

php $W/apply.php || fail "apply.php failed" reload
echo "--- ntpd restart (listen on LAN)"
pluginctl -s ntpd restart
echo "=== $(date) DEPLOY DONE"
