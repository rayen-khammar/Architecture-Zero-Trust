<?php
/*
 * Projet 6 - Zero Trust - P5 : prerequis OPNsense de la reponse automatique, SANS l'interface web.
 *
 * Fait, via le modele MVC d'OPNsense 26.x (ce que ferait le GUI) :
 *   1. alias QUARANTAINE, type External (advanced) : contenu gere uniquement par l'API ;
 *   2. regles flottantes 0a (source = QUARANTAINE) et 0b (destination = QUARANTAINE) :
 *      block, quick, toutes interfaces, journalisees, sequence 1 (avant la matrice des flux) ;
 *   3. utilisateur API `reponse-auto`, sans mot de passe utilisable, privileges minimaux :
 *      page-diagnostics-tables   -> api/firewall/alias_util/*
 *      page-diagnostics-showstates -> api/diagnostics/firewall/query_states + del_state
 *   4. cle d'API (cree une seule fois) ecrite dans /usr/local/etc/reponse_auto/api.key (600) ;
 *   5. autorite du certificat web -> /usr/local/etc/reponse_auto/opnsense-ca.pem.
 *
 * Usage (root, sur OPNsense) :  php configurer_p5.php            (idempotent)
 *                               php configurer_p5.php annuler    (retire alias, regles, utilisateur)
 * installer_p5.sh appelle ce script puis recharge le filtre et synchronise l'utilisateur.
 */

require_once('script/load_phalcon.php');

use OPNsense\Core\Config;

const ALIAS = 'QUARANTAINE';
const UTILISATEUR = 'reponse-auto';
const DOSSIER = '/usr/local/etc/reponse_auto';
const MARQUE = 'P5 quarantaine';     // prefixe des descriptions : retrouve nos regles

$annuler = ($argv[1] ?? '') === 'annuler';
@mkdir(DOSSIER, 0700, true);

function valider($mdl, $nom)
{
    $n = 0;
    foreach ($mdl->performValidation() as $msg) {
        echo "ERREUR validation $nom " . $msg->getField() . " : " . $msg->getMessage() . "\n";
        $n++;
    }
    if ($n) {
        exit(1);
    }
}

/* ---------------------------------------------------------------- 1. alias */
$alias = new \OPNsense\Firewall\Alias();
$noeud = null;
foreach ($alias->aliases->alias->iterateItems() as $uuid => $a) {
    if ((string)$a->name == ALIAS) {
        $noeud = [$uuid, $a];
    }
}

function charger_regles()
{
    $filtre = new \OPNsense\Firewall\Filter();
    $regles = [];
    foreach ($filtre->rules->rule->iterateItems() as $uuid => $r) {
        if (strpos((string)$r->description, MARQUE) === 0) {
            $regles[$uuid] = $r;
        }
    }
    return [$filtre, $regles];
}

/* ---------------------------------------------------------------- 3. utilisateur */
$users = new \OPNsense\Auth\User();
$u = $users->getUserByName(UTILISATEUR);

if ($annuler) {
    [$filtre, $regles] = charger_regles();       // regles d'abord : elles referencent l'alias
    foreach (array_keys($regles) as $uuid) {
        $filtre->rules->rule->del($uuid);
    }
    $filtre->serializeToConfig();
    Config::getInstance()->save();
    $alias = new \OPNsense\Firewall\Alias();
    $noeud = null;
    foreach ($alias->aliases->alias->iterateItems() as $uuid => $a) {
        if ((string)$a->name == ALIAS) {
            $noeud = [$uuid, $a];
        }
    }
    if ($noeud) {
        $alias->aliases->alias->del($noeud[0]);
        $alias->serializeToConfig();
    }
    if ($u) {
        foreach ($users->user->iterateItems() as $uuid => $x) {
            if ((string)$x->name == UTILISATEUR) {
                $users->user->del($uuid);
            }
        }
        $users->serializeToConfig();
    }
    Config::getInstance()->save();
    @unlink(DOSSIER . '/api.key');
    echo "OK : alias, regles et utilisateur P5 retires\n";
    exit(0);
}

if ($noeud === null) {
    $a = $alias->aliases->alias->Add();
    $a->name = ALIAS;
    $a->type = 'external';
    $a->description = 'P5 : sources isolees par reponse_auto.py (contenu gere par l API)';
    echo "alias " . ALIAS . " cree (external)\n";
} else {
    echo "alias " . ALIAS . " deja present (type " . $noeud[1]->type . ")\n";
}
valider($alias, 'alias');
$alias->serializeToConfig();
Config::getInstance()->save();                 // l'alias doit exister avant la validation des regles

/* ---------------------------------------------------------------- 2. regles flottantes */
[$filtre, $regles] = charger_regles();

if (count($regles) == 0) {
    foreach ([['0a', 'source_net'], ['0b', 'destination_net']] as [$num, $champ]) {
        $r = $filtre->rules->rule->Add();
        $r->enabled = '1';
        $r->sequence = $num == '0a' ? '1' : '2';
        $r->action = 'block';
        $r->quick = '1';
        $r->interface = '';             // vide = flottante, toutes les interfaces
        $r->direction = 'any';
        $r->ipprotocol = 'inet';
        $r->protocol = 'any';
        $r->$champ = ALIAS;
        $r->log = '1';
        $r->description = MARQUE . " $num : $champ = " . ALIAS;
        echo "regle flottante $num creee ($champ = " . ALIAS . ")\n";
    }
} else {
    echo count($regles) . " regle(s) P5 deja presente(s)\n";
}
valider($filtre, 'filtre');
$filtre->serializeToConfig();

$cle = null;
if ($u === null) {
    $u = $users->user->Add();
    $u->name = UTILISATEUR;
    $u->scope = 'user';
    $u->comment = 'P5 : API de quarantaine (reponse_auto.py), pas de connexion GUI';
    $u->password = $users->generatePasswordHash(bin2hex(random_bytes(32)));   // inconnu de tous
    echo "utilisateur " . UTILISATEUR . " cree\n";
}
$u->priv = 'page-diagnostics-tables,page-diagnostics-showstates';
if (!file_exists(DOSSIER . '/api.key') || trim((string)$u->apikeys) === '') {
    $cle = $u->apikeys->add();
    echo "cle d'API creee\n";
}
valider($users, 'utilisateur');
$users->serializeToConfig();

Config::getInstance()->save();

if ($cle !== null) {
    $f = DOSSIER . '/api.key';
    file_put_contents($f, $cle['key'] . "\n" . $cle['secret'] . "\n");
    chmod($f, 0600);
    echo "-> $f (600)\n";
}

/* ---------------------------------------------------------------- 5. autorite du certificat web */
$cfg = Config::getInstance()->object();
$ref = (string)$cfg->system->webgui->{'ssl-certref'};
$pem = null;
foreach ($cfg->cert as $c) {
    if ((string)$c->refid == $ref) {
        $pem = base64_decode((string)$c->crt);
        foreach ($cfg->ca as $ca) {
            if ((string)$c->caref != '' && (string)$ca->refid == (string)$c->caref) {
                $pem = base64_decode((string)$ca->crt);   // certificat signe par une CA interne
            }
        }
    }
}
if ($pem) {
    file_put_contents(DOSSIER . '/opnsense-ca.pem', $pem);
    echo "-> " . DOSSIER . "/opnsense-ca.pem\n";
} else {
    echo "ATTENTION : certificat web introuvable (ssl-certref=$ref)\n";
}
echo "OK : config.xml enregistre\n";
