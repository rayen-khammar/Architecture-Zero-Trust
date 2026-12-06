<?php
/*
 * Run BEFORE installing the new config.xml.
 * Saves the running WAN/OPT1 settings in the same format interfaces.php
 * uses for its "Apply changes" step (old dhclient/dhcp6c must be stopped).
 */
require_once("config.inc");
require_once("interfaces.inc");
require_once("util.inc");

$out = [];
foreach (['wan', 'opt1'] as $if) {
    $ifcfg = $config['interfaces'][$if];
    $ifcfg['devices'] = get_real_interface($if, 'both');
    $out[$if] = ['ifcfg' => $ifcfg, 'ppps' => $config['ppps']['ppp'] ?? []];
}
file_put_contents('/root/etatA/old_ifcfg.ser', serialize($out));
echo json_encode($out, JSON_PRETTY_PRINT) . "\n";
