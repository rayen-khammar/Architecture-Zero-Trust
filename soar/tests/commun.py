"""Outils communs aux tests et au rejeu : charge reponse_auto.py hors d'OPNsense.

- syslog n'existe pas sous Windows : un module factice le remplace si besoin ;
- les chemins (journal, etat, demandes de levee) sont rediriges vers un dossier temporaire ;
- l'API OPNsense est remplacee par ApiSimulee, qui enregistre chaque appel.
"""
import importlib.util
import sys
import types
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "reponse_auto.py"


def charger_module(dossier):
    if "syslog" not in sys.modules:
        try:
            import syslog  # noqa: F401
        except ImportError:
            faux = types.ModuleType("syslog")
            faux.LOG_WARNING, faux.LOG_INFO, faux.LOG_LOCAL5 = 4, 6, 168
            faux.syslog = lambda *a, **k: None
            faux.openlog = lambda *a, **k: None
            sys.modules["syslog"] = faux
    spec = importlib.util.spec_from_file_location("reponse_auto", SCRIPT)
    ra = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ra)
    dossier = Path(dossier)
    ra.JOURNAL = str(dossier / "reponse.json")
    ra.ETAT = str(dossier / "quarantaines.json")
    ra.LIBERER = str(dossier / "a_liberer.txt")
    ra.PAUSES_API = (0, 0, 0)
    return ra


class ApiSimulee:
    """Remplace reponse_auto.api : enregistre (chemin, donnees) et repond comme OPNsense."""

    def __init__(self, echecs=0, etats=None):
        self.appels = []
        self.echecs = echecs          # nombre d'appels qui levent une erreur avant de reussir
        self.etats = etats or []      # lignes renvoyees par query_states (format OPNsense 26.7)

    def __call__(self, chemin, donnees):
        self.appels.append((chemin, donnees))
        if self.echecs > 0:
            self.echecs -= 1
            raise ConnectionError("API indisponible (simulation)")
        if "/alias_util/" in chemin:
            return {"status": "done"}
        if chemin.endswith("/query_states"):
            return {"rows": self.etats, "rowCount": len(self.etats), "total": len(self.etats)}
        if "/del_state/" in chemin:
            return {"result": ""}
        return {}

    def etats_supprimes(self):
        return [c.split("/del_state/")[1] for c, d in self.appels if "/del_state/" in c]

    def ajouts(self):
        return [d["address"] for c, d in self.appels if "/alias_util/add/" in c]

    def suppressions(self):
        return [d["address"] for c, d in self.appels if "/alias_util/delete/" in c]
