import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from evaluateur_kpi import SAMPLES_DIR, evaluate, parse_timestamp


class EvaluateurKpiTests(unittest.TestCase):
    def test_sample_campaign_has_expected_confusion_matrix_and_timings(self) -> None:
        report = evaluate(
            SAMPLES_DIR / "verite_terrain.csv",
            SAMPLES_DIR / "eve.json",
            SAMPLES_DIR / "reponse.json",
        )

        self.assertEqual(
            {
                key: report["KPIs"][key]
                for key in ("VP", "FN", "FP", "TN", "TPR_pourcent", "FPR_pourcent")
            },
            {"VP": 2, "FN": 1, "FP": 1, "TN": 1, "TPR_pourcent": 66.67, "FPR_pourcent": 50.0},
        )
        self.assertEqual(report["KPIs"]["MTTD_moyen_sec"], 0.65)
        self.assertEqual(report["KPIs"]["MTTR_moyen_sec"], 0.95)
        self.assertEqual([vp["scenario"] for vp in report["vrais_positifs"]], ["A1", "A4"])
        self.assertEqual(
            [vp["mttr_sec"] for vp in report["vrais_positifs"]],
            [1.1, 0.8],
        )

    def test_rejects_timestamp_without_timezone(self) -> None:
        with self.assertRaisesRegex(ValueError, "sans fuseau"):
            parse_timestamp("2026-11-27T10:00:00", "test")

    def test_rejects_response_timestamp_before_alert(self) -> None:
        with TemporaryDirectory() as temp_dir:
            response_path = Path(temp_dir) / "responses.json"
            response_path.write_text(
                '{"community_id":"1:beef2222","t_blocage":"2026-11-27T10:01:00Z"}\n',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "antérieure à l'alerte"):
                evaluate(
                    SAMPLES_DIR / "verite_terrain.csv",
                    SAMPLES_DIR / "eve.json",
                    response_path,
                )


if __name__ == "__main__":
    unittest.main()
