"""Tests de reponse_auto.py (bibliotheque standard, API OPNsense simulee).

    python -m unittest discover -s soar/tests -v

Chaque test reprend un garde-fou ou un scenario de la conception P5 (sections 6.3, 6.7 et 7).
"""
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commun import ApiSimulee, charger_module  # noqa: E402

ATTAQUANT, CLIENT, PC2, WEB, BD = "192.168.100.10", "192.168.100.20", "10.0.21.11", "10.0.10.10", "10.0.22.50"


def alerte(sid, src, severite=1, action="allowed", ts="2026-12-03T22:29:43.671994+0000"):
    return {"timestamp": ts, "event_type": "alert", "src_ip": src, "dest_ip": WEB, "flow_id": 1,
            "community_id": "1:test", "alert": {"signature_id": sid, "signature": f"test {sid}",
                                                 "severity": severite, "action": action}}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ra = charger_module(self.tmp.name)
        self.api = ApiSimulee()
        self.ra.api = self.api
        self.ra._derniers.clear()
        self.etat, self.recents = {}, []

    def tearDown(self):
        self.tmp.cleanup()

    def traiter(self, e):
        self.ra.traiter(e, self.etat, self.recents)

    def journal(self):
        p = Path(self.ra.JOURNAL)
        return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines()] if p.exists() else []

    def evenements(self):
        return [l["evenement"] for l in self.journal()]


class Decision(Base):
    def test_t1_quarantaine_source_wan(self):
        """T1 : scan SYN (1000001) -> alias_util/add puis query_states, levee auto apres 30 min."""
        self.traiter(alerte(1000001, ATTAQUANT, action="blocked"))
        self.assertEqual([c for c, _ in self.api.appels],
                         ["/firewall/alias_util/add/QUARANTAINE", "/diagnostics/firewall/query_states"])
        q = self.etat[ATTAQUANT]
        self.assertIsNotNone(q["expire"])
        self.assertAlmostEqual(q["expire"] - time.time(), self.ra.TTL_WAN, delta=5)
        j = self.journal()[-1]
        self.assertEqual(j["evenement"], "quarantaine")
        self.assertTrue(j["levee_auto"])
        for champ in ("t_alerte", "t_lue", "t_blocage", "mttr_ms", "community_id", "flow_id"):
            self.assertIn(champ, j)

    def test_t9_machine_interne_jamais_liberee_automatiquement(self):
        """T9 : PC employe 2 -> BD (1000003) : quarantaine sans TTL."""
        self.traiter(alerte(1000003, PC2))
        self.assertIsNone(self.etat[PC2]["expire"])
        self.assertFalse(self.journal()[-1]["levee_auto"])

    def test_toutes_les_regles_de_quarantaine(self):
        for i, sid in enumerate(sorted(self.ra.SID_QUARANTAINE)):
            self.recents.clear()
            self.traiter(alerte(sid, f"192.168.100.{50 + i}"))
        self.assertEqual(len(self.api.ajouts()), len(self.ra.SID_QUARANTAINE))

    def test_t3_t4_inondation_syn_usurpee_notification_seule(self):
        """T3/T4 : 1000002 avec la source usurpee du client externe : aucune quarantaine."""
        self.traiter(alerte(1000002, CLIENT, severite=2))
        self.assertEqual(self.api.appels, [])
        self.assertEqual(self.evenements(), ["notification"])

    def test_t11_t12_machines_vitales_notification_seule(self):
        """T11/T12 : serveur web et BD -> notification seule (SID de notification)."""
        for sid, src in ((1000012, WEB), (1000014, WEB), (1000015, BD), (1000016, BD), (1000017, "10.0.30.2")):
            self.traiter(alerte(sid, src))
        self.assertEqual(self.api.appels, [])
        self.assertEqual(set(self.evenements()), {"notification"})

    def test_severite_differente_de_1_notification_seule(self):
        self.traiter(alerte(1000001, ATTAQUANT, severite=2))
        self.assertEqual(self.api.appels, [])
        self.assertEqual(self.evenements(), ["notification"])

    def test_liste_blanche(self):
        """Une machine vitale qui declenche une regle de quarantaine n'est pas isolee."""
        for ip in (WEB, BD, "10.0.23.100", "10.0.30.2", CLIENT, "10.0.21.1"):
            self.traiter(alerte(1000003, ip))
        self.assertEqual(self.api.appels, [])
        self.assertEqual(set(self.evenements()), {"ignore_liste_blanche"})

    def test_sid_inconnus_et_autres_evenements_ignores(self):
        """ET Open (2049400), SID local hors listes (1000099) et evenements flow/stats : rien."""
        self.traiter(alerte(2049400, ATTAQUANT, severite=2))
        self.traiter(alerte(1000099, PC2, severite=2))
        self.traiter({"event_type": "stats", "timestamp": "2026-12-03T22:29:43.671994+0000"})
        self.traiter({"event_type": "flow", "src_ip": ATTAQUANT})
        self.assertEqual(self.api.appels, [])
        self.assertEqual(self.journal(), [])

    def test_tunnel_dns_1000018_notification_seule(self):
        """A3 (tunnel DNS depuis Employes) : notification, jamais de quarantaine."""
        self.traiter(alerte(1000018, PC2, severite=2))
        self.assertEqual(self.api.appels, [])
        self.assertEqual(self.evenements(), ["notification"])

    def test_etats_coupes_correspondance_exacte(self):
        """Seuls les etats de 192.168.100.10 sont coupes, pas ceux de 192.168.100.100 (piege du filtre texte)."""
        def ligne(i, src, dst):
            return {"id": f"{i:016x}/55bbcfc6", "src_addr": src, "dst_addr": dst, "nat_addr": None}
        self.ra.api = self.api = ApiSimulee(etats=[ligne(1, ATTAQUANT, WEB), ligne(2, WEB, ATTAQUANT),
                                                    ligne(3, "192.168.100.100", WEB)])
        self.traiter(alerte(1000008, ATTAQUANT))
        self.assertEqual(self.api.etats_supprimes(), ["0000000000000001/55bbcfc6", "0000000000000002/55bbcfc6"])
        self.assertEqual(self.journal()[-1]["etats_supprimes"], 2)


class Configuration(Base):
    def test_config_absente_valeurs_par_defaut(self):
        self.assertFalse(self.ra.charger_config(os.path.join(self.tmp.name, "absent.json")))
        self.assertEqual(self.ra.MAX_PAR_MINUTE, 5)

    def test_config_exemple_identique_aux_valeurs_par_defaut(self):
        """soar/config.example.json ne doit pas diverger du script."""
        defaut = (self.ra.SID_QUARANTAINE, self.ra.SID_NOTIFICATION, self.ra.LISTE_BLANCHE,
                  self.ra.RESEAUX_INTERNES, self.ra.TTL_WAN, self.ra.MAX_PAR_MINUTE, self.ra.ALIAS)
        self.assertTrue(self.ra.charger_config(str(Path(__file__).resolve().parents[1] / "config.example.json")))
        self.assertEqual(defaut, (self.ra.SID_QUARANTAINE, self.ra.SID_NOTIFICATION, self.ra.LISTE_BLANCHE,
                                  self.ra.RESEAUX_INTERNES, self.ra.TTL_WAN, self.ra.MAX_PAR_MINUTE, self.ra.ALIAS))

    def test_config_remplace_les_valeurs(self):
        p = os.path.join(self.tmp.name, "c.json")
        with open(p, "w") as f:
            json.dump({"max_quarantaines_par_minute": 2, "liste_blanche": [ATTAQUANT]}, f)
        self.ra.charger_config(p)
        self.assertEqual(self.ra.MAX_PAR_MINUTE, 2)
        self.traiter(alerte(1000001, ATTAQUANT))
        self.assertEqual(self.evenements(), ["ignore_liste_blanche"])


class GardeFous(Base):
    def test_idempotence_rafale_meme_ip(self):
        """178 alertes 1000001 de la meme IP (chiffre reel du labo P4) -> un seul appel alias_util/add."""
        for _ in range(178):
            self.traiter(alerte(1000001, ATTAQUANT, action="blocked"))
        self.assertEqual(self.api.ajouts(), [ATTAQUANT])
        self.assertEqual(self.evenements(), ["quarantaine"])

    def test_idempotence_prolonge_le_ttl(self):
        self.traiter(alerte(1000001, ATTAQUANT))
        self.etat[ATTAQUANT]["expire"] = time.time() + 10
        self.traiter(alerte(1000008, ATTAQUANT))
        self.assertGreater(self.etat[ATTAQUANT]["expire"], time.time() + self.ra.TTL_WAN - 5)

    def test_t15_disjoncteur(self):
        """T15 : 6 sources usurpees en moins d'une minute -> 5 quarantaines puis disjoncteur."""
        for i in range(6):
            self.traiter(alerte(1000001, f"192.168.100.{50 + i}"))
        self.assertEqual(len(self.api.ajouts()), 5)
        self.assertEqual(self.evenements(), ["quarantaine"] * 5 + ["disjoncteur"])

    def test_disjoncteur_se_rearme_apres_une_minute(self):
        for i in range(5):
            self.traiter(alerte(1000001, f"192.168.100.{50 + i}"))
        self.recents[:] = [t - 61 for t in self.recents]
        self.traiter(alerte(1000001, "192.168.100.60"))
        self.assertEqual(len(self.api.ajouts()), 6)

    def test_silence_du_journal(self):
        """Une ligne par (evenement, ip, sid) et par minute, meme pour 56 notifications (1000016 du labo)."""
        for _ in range(56):
            self.traiter(alerte(1000016, BD, severite=2))
        self.assertEqual(self.evenements(), ["notification"])


class Pannes(Base):
    def test_api_indisponible_trois_essais_puis_echec(self):
        self.api.echecs = 99
        self.traiter(alerte(1000001, ATTAQUANT))
        self.assertEqual(len(self.api.appels), self.ra.ESSAIS_API)
        self.assertEqual(self.evenements(), ["echec_api"])
        self.assertNotIn(ATTAQUANT, self.etat)

    def test_api_indisponible_nouvel_essai_a_l_alerte_suivante(self):
        self.api.echecs = 3
        self.traiter(alerte(1000001, ATTAQUANT))
        self.traiter(alerte(1000001, ATTAQUANT))
        self.assertIn(ATTAQUANT, self.etat)
        self.assertEqual(self.evenements(), ["echec_api", "quarantaine"])

    def test_api_retablie_au_deuxieme_essai(self):
        self.api.echecs = 1
        self.traiter(alerte(1000001, ATTAQUANT))
        self.assertIn(ATTAQUANT, self.etat)

    def test_etat_persistant_pour_le_redemarrage(self):
        """Apres un redemarrage, les quarantaines enregistrees sont relues pour etre reappliquees."""
        self.traiter(alerte(1000003, PC2))
        self.assertEqual(set(self.ra.charger_etat()), {PC2})

    def test_etat_corrompu(self):
        Path(self.ra.ETAT).write_text("{pas du json", encoding="utf-8")
        self.assertEqual(self.ra.charger_etat(), {})


class Levees(Base):
    def test_levee_ttl(self):
        self.traiter(alerte(1000001, ATTAQUANT))
        self.etat[ATTAQUANT]["expire"] = time.time() - 1
        self.ra.maintenance(self.etat)
        self.assertEqual(self.api.suppressions(), [ATTAQUANT])
        self.assertNotIn(ATTAQUANT, self.etat)
        self.assertIn({"evenement": "levee", "ip": ATTAQUANT, "raison": "ttl"},
                      [{k: l[k] for k in ("evenement", "ip", "raison")} for l in self.journal()
                       if l["evenement"] == "levee"])

    def test_machine_interne_pas_levee_par_le_ttl(self):
        self.traiter(alerte(1000003, PC2))
        self.ra.maintenance(self.etat)
        self.assertEqual(self.api.suppressions(), [])
        self.assertIn(PC2, self.etat)

    def test_levee_manuelle(self):
        """reponse_auto.py --liberer <ip> depose l'IP ; la maintenance la libere."""
        self.traiter(alerte(1000003, PC2))
        Path(self.ra.LIBERER).write_text(PC2 + "\n", encoding="utf-8")
        self.ra.maintenance(self.etat)
        self.assertEqual(self.api.suppressions(), [PC2])
        self.assertNotIn(PC2, self.etat)
        self.assertFalse(Path(self.ra.LIBERER).exists())

    def test_battement(self):
        self.ra.maintenance(self.etat)
        self.assertEqual(self.journal()[-1]["evenement"], "battement")


class Lecture(Base):
    def _lire(self, gen, n, essais=200):
        lignes = []
        for _ in range(essais):
            l = next(gen)
            if l:
                lignes.append(l)
                if len(lignes) == n:
                    break
        return lignes

    def test_suivre_ignore_l_historique_et_assemble_les_lignes_partielles(self):
        eve = Path(self.tmp.name) / "eve.json"
        eve.write_text('{"ancienne": 1}\n', encoding="utf-8")
        with mock.patch.object(self.ra.time, "sleep"):
            gen = self.ra.suivre(str(eve))
            self.assertIsNone(next(gen))                    # l'ancienne alerte n'est pas rejouee
            with eve.open("a", encoding="utf-8") as f:
                f.write('{"a": ')
                f.flush()
                self.assertIsNone(next(gen))                # ligne incomplete : on attend
                f.write('1}\n')
            self.assertEqual(self._lire(gen, 1), ['{"a": 1}\n'])

    def test_suivre_fichier_tronque(self):
        eve = Path(self.tmp.name) / "eve.json"
        eve.write_text("", encoding="utf-8")
        with mock.patch.object(self.ra.time, "sleep"):
            gen = self.ra.suivre(str(eve))
            next(gen)
            with eve.open("a", encoding="utf-8") as f:
                f.write('{"n": 1}\n' * 3)
            self.assertEqual(len(self._lire(gen, 3)), 3)
            eve.write_text('{"apres": 1}\n', encoding="utf-8")   # rotation par troncature
            self.assertEqual(self._lire(gen, 1), ['{"apres": 1}\n'])

    @unittest.skipIf(os.name == "nt", "renommer un fichier ouvert est refuse par Windows")
    def test_suivre_rotation_nouvel_inode(self):
        eve = Path(self.tmp.name) / "eve.json"
        eve.write_text("", encoding="utf-8")
        with mock.patch.object(self.ra.time, "sleep"):
            gen = self.ra.suivre(str(eve))
            next(gen)
            eve.rename(eve.with_suffix(".json.1"))
            eve.write_text('{"nouveau": 1}\n', encoding="utf-8")
            self.assertEqual(self._lire(gen, 1), ['{"nouveau": 1}\n'])


if __name__ == "__main__":
    unittest.main()
