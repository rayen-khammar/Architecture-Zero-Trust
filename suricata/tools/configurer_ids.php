<?php
/*
 * Projet 6 – Zero Trust · P4 · réglages Suricata d'OPNsense SANS l'interface web
 *
 * Fait, via le modèle MVC d'OPNsense (exactement ce que fait le GUI), les étapes
 * 5, 6 et 9 du guide : réglages généraux + activation des jeux de règles.
 * À lancer sur OPNsense, en root :
 *
 *   php configurer_ids.php B ips  fichier1.rules fichier2.rules …
 *   php configurer_ids.php A ids  …                (état A, repli IDS)
 *   php configurer_ids.php B off                   (désactive Suricata)
 *   … -2002825                                     un argument « -SID » désactive cette règle
 *                                                  (faux positif ET Open documenté)
 *
 * Puis appliquer : configctl template reload OPNsense/IDS && configctl ids update
 * (installer_p4.sh le fait). Toutes les interfaces assignées sont inspectées.
 */

require_once('script/load_phalcon.php');

use OPNsense\Core\Config;

$etat = $argv[1] ?? '';
$mode = $argv[2] ?? '';
$fichiers = array_slice($argv, 3);
if (!in_array($etat, ['A', 'B']) || !in_array($mode, ['ips', 'ids', 'off'])) {
    fwrite(STDERR, "usage : php configurer_ids.php A|B ips|ids|off [regles.rules …]\n");
    exit(1);
}

$homenet = [
    'A' => '10.0.10.0/24,10.0.20.0/24',
    'B' => '10.0.10.0/24,10.0.21.0/24,10.0.22.0/24,10.0.23.0/24,10.0.30.0/24',
];

$mdl = new \OPNsense\IDS\IDS();
$g = $mdl->general;

if ($mode == 'off') {
    $g->enabled = '0';
} else {
    // toutes les interfaces assignées (hors loopback) : WAN, LAN/Admin, DMZ, Employés, Serveurs, wg0…
    $ifs = [];
    foreach (Config::getInstance()->object()->interfaces->children() as $nom => $if) {
        if ((string)$if->if != 'lo0' && empty((string)$if->virtual) || (string)$if->if == 'wg0') {
            $ifs[] = $nom;
        }
    }
    $g->enabled = '1';
    $g->mode = $mode == 'ips' ? 'netmap' : 'pcap';
    $g->promisc = '0';
    $g->interfaces = implode(',', $ifs);
    $g->homenet = $homenet[$etat];
    $g->syslog = '1';
    $g->syslog_eve = '1';
    $g->AlertLogrotate = 'D0';
    $g->AlertSaveLogs = '7';
    $g->MPMAlgo = 'hs';                      // Hyperscan (disponible sur amd64)
    $g->eveLog->http->enable = '1';
    $g->eveLog->http->extended = '1';
    $g->eveLog->tls->enable = '1';
    $g->eveLog->tls->extended = '1';         // sni, version, ja3/ja4
    echo "interfaces : " . implode(',', $ifs) . "\n";
}

foreach ($fichiers as $nom) {
    if (preg_match('/^-(\d+)$/', $nom, $m)) {
        $mdl->disableRule($m[1]);
        echo "règle désactivée : sid $m[1]\n";
        continue;
    }
    $noeud = null;
    foreach ($mdl->files->file->iterateItems() as $f) {
        if ((string)$f->filename == $nom) {
            $noeud = $f;
        }
    }
    if ($noeud === null) {
        $noeud = $mdl->files->file->Add();
        $noeud->filename = $nom;
    }
    $noeud->enabled = '1';
    echo "jeu de règles activé : $nom\n";
}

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
echo "OK : config.xml enregistré (état $etat, mode $mode)\n";
