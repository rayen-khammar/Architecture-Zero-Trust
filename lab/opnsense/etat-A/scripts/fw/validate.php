<?php
/*
 * Validate the installed /conf/config.xml with the same MVC models the GUI uses.
 * Exit code 1 if any model reports a validation error.
 */
require_once '/usr/local/opnsense/mvc/script/load_phalcon.php';

$errors = 0;
$models = [
    'OPNsense\Firewall\Alias',
    'OPNsense\Firewall\Filter',
    'OPNsense\Unbound\Unbound',
    'OPNsense\Dnsmasq\Dnsmasq',
];
foreach ($models as $cls) {
    $mdl = new $cls();
    foreach ($mdl->performValidation(true) as $msg) {
        if (str_contains($msg->getField(), '.__')) {
            /* dynamic interface aliases (__lan_network, ...) added at load time, not stored in config */
            continue;
        }
        echo "ERROR {$cls} " . $msg->getField() . ": " . $msg->getMessage() . "\n";
        $errors++;
    }
    echo "validated {$cls}\n";
}

echo "\n--- aliases\n";
foreach ((new OPNsense\Firewall\Alias())->aliases->alias->iterateItems() as $uuid => $a) {
    if (in_array((string)$a->name, ['WEB_SERVER', 'DB_SERVER', 'ADMIN_PC', 'PORTS_WEB'])) {
        printf("%-11s %-5s %s\n", $a->name, $a->type, str_replace("\n", ",", (string)$a->content));
    }
}

echo "\n--- rules (MVC filter model)\n";
foreach ((new OPNsense\Firewall\Filter())->rules->rule->iterateItems() as $uuid => $r) {
    printf("%-4s seq=%-4s %-5s %-6s %-4s %-10s -> %-10s port=%-9s log=%s  %s\n",
        $r->interface, $r->sequence, $r->action, $r->ipprotocol, $r->protocol,
        $r->source_net, $r->destination_net, $r->destination_port, $r->log, $r->description);
}
exit($errors ? 1 : 0);
