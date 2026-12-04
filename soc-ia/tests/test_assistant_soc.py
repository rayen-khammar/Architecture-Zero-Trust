import unittest

from pydantic import ValidationError

from assistant_soc import DiagnosticSOC


class DiagnosticSocTests(unittest.TestCase):
    def test_accepts_the_four_required_fields(self) -> None:
        result = DiagnosticSOC.model_validate(
            {
                "technique_mitre": "T1046",
                "criticite": "Moyenne",
                "explication": "Alerte associée à un balayage réseau.",
                "remediation": "Vérifier l'alerte et les journaux côté pare-feu.",
            }
        )

        self.assertEqual(result.criticite, "Moyenne")

    def test_rejects_unknown_criticality(self) -> None:
        with self.assertRaises(ValidationError):
            DiagnosticSOC.model_validate(
                {
                    "technique_mitre": "T1046",
                    "criticite": "Urgente",
                    "explication": "Analyse",
                    "remediation": "Vérification humaine",
                }
            )

    def test_rejects_extra_fields(self) -> None:
        with self.assertRaises(ValidationError):
            DiagnosticSOC.model_validate(
                {
                    "technique_mitre": "T1046",
                    "criticite": "Moyenne",
                    "explication": "Analyse",
                    "remediation": "Vérification humaine",
                    "action_automatique": True,
                }
            )


if __name__ == "__main__":
    unittest.main()
