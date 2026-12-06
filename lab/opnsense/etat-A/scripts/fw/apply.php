<?php
/*
 * Apply the new config.xml the same way the GUI does:
 *  - interfaces.php "Apply changes" : interface_reset() + interface_configure() + routing
 *  - system_general.php "Save"      : timezone, hostname, resolver, dns/dhcp plugins
 *  - firewall "Apply"               : filter reload (rules + aliases)
 */
require_once("config.inc");
require_once("auth.inc");
require_once("util.inc");
require_once("filter.inc");
require_once("system.inc");
require_once("interfaces.inc");

$old = unserialize(file_get_contents('/root/etatA/old_ifcfg.ser'), ['allowed_classes' => false]);

echo "[1/5] interfaces\n";
foreach ($old as $if => $ifcfgo) {
    echo "  reset + configure {$if}\n";
    interface_reset($if, $ifcfgo);
    interface_configure(false, $if, true);
}

echo "[2/5] routing\n";
system_routing_configure(false, array_keys($old));

echo "[3/5] timezone, hostname, resolver\n";
system_timezone_configure();
system_hostname_configure();
system_resolver_configure();

echo "[4/5] dns + dhcp services (unbound, dnsmasq)\n";
plugins_configure('dns');
plugins_configure('dhcp');

echo "[5/5] firewall filter\n";
filter_configure_sync(true);

echo "APPLY DONE\n";
