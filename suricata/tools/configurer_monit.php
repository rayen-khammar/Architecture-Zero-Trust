<?php
/*
 * Projet 6 – Zero Trust · P4 · étape 14 du guide sans l'interface web :
 * Monit surveille Suricata toutes les 30 s via sante_monit.sh (« 30 s sans stats »).
 *
 *   php configurer_monit.php /root/p4/sante_monit.sh
 *   puis : configctl template reload OPNsense/Monit && configctl monit restart
 */

require_once('script/load_phalcon.php');

use OPNsense\Core\Config;

$chemin = $argv[1] ?? '/root/p4/sante_monit.sh';
$mdl = new \OPNsense\Monit\Monit();

function valider_et_sauver($mdl)
{
    $erreurs = 0;
    foreach ($mdl->performValidation() as $msg) {
        echo "ERREUR validation " . $msg->getField() . " : " . $msg->getMessage() . "\n";
        $erreurs++;
    }
    if ($erreurs) {
        exit(1);
    }
    $mdl->serializeToConfig();
    Config::getInstance()->save();
}

function trouver($liste, $nom)
{
    foreach ($liste->iterateItems() as $uuid => $item) {
        if ((string)$item->name == $nom) {
            return [$uuid, $item];
        }
    }
    return [null, null];
}

list($tuuid, $test) = trouver($mdl->test, 'CodeRetourNonNul');
if ($test === null) {
    $test = $mdl->test->Add();
}
$test->name = 'CodeRetourNonNul';
$test->type = 'ProgramStatus';
$test->condition = 'status != 0';
$test->action = 'alert';
// 1re sauvegarde : le test seul (Monit refuse de changer le type d'un test déjà lié à un service)
valider_et_sauver($mdl);
$mdl = new \OPNsense\Monit\Monit();
list($tuuid, $test) = trouver($mdl->test, 'CodeRetourNonNul');

list($suuid, $svc) = trouver($mdl->service, 'suricata_sante');
if ($svc === null) {
    $svc = $mdl->service->Add();
}
$svc->enabled = '1';
$svc->name = 'suricata_sante';
$svc->description = 'Projet 6 P4 : Suricata en panne si aucun stats depuis 30 s';
$svc->type = 'custom';
$svc->path = $chemin;
$svc->timeout = '20';
$svc->tests = $tuuid;

$mdl->general->enabled = '1';
$mdl->general->interval = '30';

valider_et_sauver($mdl);
echo "OK : Monit activé (30 s), service suricata_sante -> $chemin\n";
