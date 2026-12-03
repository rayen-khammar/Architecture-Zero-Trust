"""Tests des outils P4 – bibliothèque standard uniquement.

Lancement depuis la racine du dépôt :
    python3 -m unittest discover -s suricata/tools/tests -v
"""
from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

OUTILS = Path(__file__).resolve().parents[1]
RACINE = OUTILS.parents[1]
sys.path.insert(0, str(OUTILS))

import community_id as cid  # noqa: E402
import eve_contrat  # noqa: E402
import lint_regles  # noqa: E402
import surveiller_suricata  # noqa: E402
import valider_eve  # noqa: E402

ECHANTILLONS = RACINE / "suricata/samples"
REGLES = RACINE / "docs/04-ids-ips/regles-proposees.rules"


class TestCommunityId(unittest.TestCase):
    """Vecteurs de référence de la spécification Community ID v1."""

    def test_tcp_spec(self):
        self.assertEqual(cid.community_id("tcp", "128.232.110.120", 34855, "66.35.250.204", 80),
                         "1:LQU9qZlK+B5F3KDmev6m5PMibrg=")

    def test_udp_spec(self):
        self.assertEqual(cid.community_id("udp", "192.168.1.52", 54585, "8.8.8.8", 53),
                         "1:d/FP5EW3wiY1vCndhwleRRKHowQ=")

    def test_icmp_requete_et_reponse_meme_id(self):
        req = cid.community_id("icmp", "192.168.0.89", 8, "192.168.0.1", 0)
        rep = cid.community_id("icmp", "192.168.0.1", 0, "192.168.0.89", 0)
        self.assertEqual(req, "1:X0snYXpgwiv9TZtqg64sgzUn6Dk=")
        self.assertEqual(req, rep)

    def test_symetrie_tcp(self):
        a = cid.community_id("tcp", "10.0.21.11", 49822, "10.0.22.50", 3306)
        b = cid.community_id("tcp", "10.0.22.50", 3306, "10.0.21.11", 49822)
        self.assertEqual(a, b)

    def test_graine_change_id(self):
        self.assertNotEqual(cid.community_id("tcp", "10.0.0.1", 1, "10.0.0.2", 2, seed=0),
                            cid.community_id("tcp", "10.0.0.1", 1, "10.0.0.2", 2, seed=1))


class TestHorodatage(unittest.TestCase):
    def test_format_suricata(self):
        d = eve_contrat.lire_horodatage("2026-11-30T14:00:02.987654+0100")
        self.assertEqual(d.utcoffset(), timedelta(hours=1))

    def test_format_projet(self):
        d = eve_contrat.lire_horodatage("2026-11-30T14:00:02.987+01:00")
        self.assertEqual(d.microsecond, 987000)

    def test_sans_fuseau_refuse(self):
        with self.assertRaises(ValueError):
            eve_contrat.lire_horodatage("2026-11-30T14:00:02.987")


def alerte_type(**surcharges) -> dict:
    e = {"timestamp": "2026-11-30T14:00:10.512000+0100", "flow_id": 1, "event_type": "alert",
         "src_ip": "192.168.100.10", "src_port": 41234, "dest_ip": "10.0.10.10", "dest_port": 22,
         "proto": "TCP", "community_id": cid.community_id("tcp", "192.168.100.10", 41234, "10.0.10.10", 22),
         "alert": {"action": "blocked", "gid": 1, "signature_id": 1000001, "rev": 2,
                   "signature": "P4 A1 scan SYN depuis le WAN", "category": "Attempted Information Leak",
                   "severity": 1}}
    e.update(surcharges)
    return e


class TestContratEve(unittest.TestCase):
    def test_alerte_conforme(self):
        self.assertEqual(eve_contrat.verifier_evenement(alerte_type()), [])

    def test_sans_community_id(self):
        e = alerte_type()
        del e["community_id"]
        self.assertTrue(any("community_id" in x for x in eve_contrat.verifier_evenement(e)))

    def test_action_inconnue(self):
        e = alerte_type()
        e["alert"]["action"] = "drop"
        self.assertTrue(any("alert.action" in x for x in eve_contrat.verifier_evenement(e)))

    def test_severite_hors_plage(self):
        e = alerte_type()
        e["alert"]["severity"] = 7
        self.assertTrue(any("severity" in x for x in eve_contrat.verifier_evenement(e)))

    def test_ports_obligatoires_tcp(self):
        e = alerte_type()
        del e["src_port"]
        self.assertTrue(any("src_port" in x for x in eve_contrat.verifier_evenement(e)))

    def test_stats_sans_kernel_drops(self):
        e = {"timestamp": "2026-11-30T14:00:00.000000+0100", "event_type": "stats",
             "stats": {"uptime": 1, "capture": {"kernel_packets": 1}}}
        self.assertTrue(any("kernel_drops" in x for x in eve_contrat.verifier_evenement(e)))

    def test_echantillons_conformes(self):
        for f in sorted(ECHANTILLONS.glob("*.sample.json")):
            with self.subTest(fichier=f.name), f.open(encoding="utf-8") as fh:
                r = valider_eve.analyser(fh, 30)
                self.assertTrue(r["conforme"], r["violations"])

    def test_community_id_des_echantillons_recalculable(self):
        """P8 doit pouvoir recalculer le community_id à partir du quintuplet."""
        with (ECHANTILLONS / "eve-etat-B-campagne.sample.json").open(encoding="utf-8") as fh:
            for ligne in fh:
                e = json.loads(ligne)
                if "community_id" not in e or e["proto"] not in ("TCP", "UDP"):
                    continue
                self.assertEqual(e["community_id"], cid.community_id(
                    e["proto"].lower(), e["src_ip"], e["src_port"], e["dest_ip"], e["dest_port"]))

    def test_trou_stats_detecte_f1(self):
        with (ECHANTILLONS / "eve-F1-panne-suricata.sample.json").open(encoding="utf-8") as fh:
            r = valider_eve.analyser(fh, 30)
        self.assertEqual(len(r["trous_stats"]), 1)
        self.assertGreater(r["trous_stats"][0]["duree_s"], 30)

    def test_json_invalide(self):
        r = valider_eve.analyser(io.StringIO("{pas du json\n"), 30)
        self.assertFalse(r["conforme"])


class TestSurveillance(unittest.TestCase):
    def setUp(self):
        self.evts = []
        self.s = surveiller_suricata.Surveillant(30, lambda etat, d: self.evts.append((etat, d)))
        self.t0 = datetime(2026, 11, 30, 14, 0, tzinfo=timezone(timedelta(hours=1)))

    def stats(self, t, drops=0):
        return {"timestamp": t.strftime("%Y-%m-%dT%H:%M:%S.%f%z"), "event_type": "stats",
                "stats": {"uptime": 1, "capture": {"kernel_packets": 1, "kernel_drops": drops}}}

    def test_sain_sous_le_seuil(self):
        self.s.sur_stats(self.stats(self.t0))
        self.s.verifier(self.t0 + timedelta(seconds=29))
        self.assertEqual(self.evts, [])

    def test_panne_puis_retablissement(self):
        self.s.sur_stats(self.stats(self.t0))
        self.s.verifier(self.t0 + timedelta(seconds=31))
        self.s.verifier(self.t0 + timedelta(seconds=40))          # pas de doublon
        self.s.sur_stats(self.stats(self.t0 + timedelta(seconds=60)))
        self.assertEqual([e for e, _ in self.evts], ["PANNE", "RETABLI"])
        self.assertEqual(self.evts[1][1]["duree_panne_s"], 60.0)

    def test_pertes_noyau(self):
        self.s.sur_stats(self.stats(self.t0, drops=0))
        self.s.sur_stats(self.stats(self.t0 + timedelta(seconds=8), drops=42))
        self.assertEqual(self.evts, [("PERTES", {"kernel_drops": 42, "ajoutes": 42})])

    def test_mode_once_sur_fichier(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            fh.write(json.dumps(self.stats(self.t0)) + "\n")
        self.assertEqual(surveiller_suricata.dernier_stats(fh.name)["event_type"], "stats")
        Path(fh.name).unlink()


class TestRegles(unittest.TestCase):
    def test_regles_proposees_sans_erreur(self):
        regles, err, _ = lint_regles.analyser(REGLES, lint_regles.DROP_AUTORISES_DEFAUT)
        self.assertEqual(err, [])
        self.assertGreaterEqual(len(regles), 17)

    def test_cinq_drop_exactement(self):
        regles, _, _ = lint_regles.analyser(REGLES, lint_regles.DROP_AUTORISES_DEFAUT)
        drops = {int(r.opt("sid")) for r in regles if r.action == "drop"}
        self.assertEqual(drops, lint_regles.DROP_AUTORISES_DEFAUT)

    def test_aucune_quarantaine_sur_inondation_syn(self):
        """SID 1000002 : source usurpable -> sévérité != 1 (pas de quarantaine)."""
        regles, _, _ = lint_regles.analyser(REGLES, lint_regles.DROP_AUTORISES_DEFAUT)
        r = next(r for r in regles if r.opt("sid") == "1000002")
        self.assertNotEqual(lint_regles.severite(r), 1)

    def test_detecte_drop_non_autorise_et_variable_inconnue(self):
        with tempfile.NamedTemporaryFile("w", suffix=".rules", delete=False) as fh:
            fh.write('drop tcp $NULLE_PART any -> $HOME_NET 22 (msg:"x"; classtype:attempted-recon; '
                     'sid:1000500; rev:1;)\n')
        _, err, _ = lint_regles.analyser(Path(fh.name), lint_regles.DROP_AUTORISES_DEFAUT)
        Path(fh.name).unlink()
        self.assertTrue(any("drop non autorisé" in e for e in err))
        self.assertTrue(any("$NULLE_PART" in e for e in err))

    def test_sid_duplique_et_hors_plage(self):
        with tempfile.NamedTemporaryFile("w", suffix=".rules", delete=False) as fh:
            for _ in range(2):
                fh.write('alert tcp any any -> any any (msg:"x"; classtype:misc-activity; sid:2000001; rev:1;)\n')
        _, err, _ = lint_regles.analyser(Path(fh.name), set())
        Path(fh.name).unlink()
        self.assertTrue(any("hors plage" in e for e in err))
        self.assertTrue(any("déjà utilisé" in e for e in err))


class TestVariables(unittest.TestCase):
    def test_memes_variables_dans_a_et_b(self):
        """Un seul jeu de règles pour A et B : mêmes noms de variables (sauf LAN_NET, propre à A)."""
        a = lint_regles.charger_variables(RACINE / "suricata/config/vars-etat-A.yaml")
        b = lint_regles.charger_variables(RACINE / "suricata/config/vars-etat-B.yaml")
        self.assertEqual(a - {"LAN_NET"}, b)

    def test_adresses_conformes_aux_conventions(self):
        b = (RACINE / "suricata/config/vars-etat-B.yaml").read_text(encoding="utf-8")
        for attendu in ('HTTP_SERVERS: "10.0.10.10"', 'SQL_SERVERS: "10.0.22.50"',
                        'EMP_NET: "10.0.21.0/24"', 'WG_NET: "10.0.30.0/24"'):
            self.assertIn(attendu, b)
        a = (RACINE / "suricata/config/vars-etat-A.yaml").read_text(encoding="utf-8")
        self.assertIn('SQL_SERVERS: "10.0.20.50"', a)


if __name__ == "__main__":
    unittest.main()
