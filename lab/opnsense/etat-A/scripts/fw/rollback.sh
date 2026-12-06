#!/bin/sh
# Dead-man switch: after $1 seconds (default 300), restore the original
# config.xml and reload everything, unless /tmp/etatA_keep exists
# (created once access to the GUI from 10.0.20.100 has been verified).
DELAY=${1:-300}
LOG=/root/etatA/rollback.log
echo "$(date) timer armed for ${DELAY}s" >> $LOG
sleep "$DELAY"
if [ -f /tmp/etatA_keep ]; then
    echo "$(date) keep flag present: no rollback" >> $LOG
    exit 0
fi
echo "$(date) ROLLBACK: restoring config_before.xml" >> $LOG
cat /root/etatA/config_before.xml > /conf/config.xml
/usr/local/etc/rc.reload_all >> $LOG 2>&1
echo "$(date) rollback finished" >> $LOG
