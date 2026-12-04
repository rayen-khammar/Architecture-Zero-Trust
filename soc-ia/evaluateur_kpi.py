import argparse
import csv
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any


MODULE_DIR = Path(__file__).resolve().parent
SAMPLES_DIR = MODULE_DIR / "data" / "samples"
OUTPUT_DIR = MODULE_DIR / "outputs"


def parse_timestamp(value: str, source: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"Horodatage invalide dans {source}: {value!r}") from exc
    if parsed.tzinfo is None:
        raise ValueError(f"Horodatage sans fuseau dans {source}: {value!r}")
    return parsed


def read_ground_truth(path: Path) -> list[dict[str, Any]]:
    required = {"scenario_id", "type", "community_id", "t_debut"}
    with path.open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Colonnes manquantes dans {path}: {', '.join(sorted(missing))}")

        rows = []
        seen_ids = set()
        for line_number, row in enumerate(reader, start=2):
            community_id = row["community_id"].strip()
            if not community_id:
                raise ValueError(f"community_id vide dans {path}, ligne {line_number}")
            if community_id in seen_ids:
                raise ValueError(f"community_id dupliqué dans {path}, ligne {line_number}: {community_id}")
            if row["type"] not in {"attaque", "legitime"}:
                raise ValueError(f"type inconnu dans {path}, ligne {line_number}: {row['type']!r}")
            seen_ids.add(community_id)
            rows.append(
                {
                    **row,
                    "community_id": community_id,
                    "t_debut": parse_timestamp(row["t_debut"], f"{path}, ligne {line_number}"),
                }
            )
    return rows


def read_json_lines(path: Path) -> list[dict[str, Any]]:
    records = []
    with path.open(encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"JSON invalide dans {path}, ligne {line_number}") from exc
            if not isinstance(record, dict):
                raise ValueError(f"Objet JSON attendu dans {path}, ligne {line_number}")
            records.append(record)
    return records


def load_alerts(path: Path) -> list[dict[str, Any]]:
    alerts = []
    for line_number, event in enumerate(read_json_lines(path), start=1):
        if event.get("event_type") != "alert":
            continue
        community_id = event.get("community_id")
        alert = event.get("alert")
        if not community_id or not isinstance(alert, dict):
            raise ValueError(f"Alerte incomplète dans {path}, enregistrement {line_number}")
        alerts.append(
            {
                **event,
                "community_id": community_id,
                "t_alerte": parse_timestamp(event["timestamp"], f"{path}, enregistrement {line_number}"),
                "sid": alert["signature_id"],
                "signature": alert["signature"],
            }
        )
    return alerts


def load_responses(path: Path) -> dict[str, list[datetime]]:
    responses: dict[str, list[datetime]] = defaultdict(list)
    for line_number, response in enumerate(read_json_lines(path), start=1):
        community_id = response.get("community_id")
        if not community_id:
            raise ValueError(f"community_id manquant dans {path}, enregistrement {line_number}")
        responses[community_id].append(
            parse_timestamp(response["t_blocage"], f"{path}, enregistrement {line_number}")
        )
    for timestamps in responses.values():
        timestamps.sort()
    return responses


def mean_or_none(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 3) if values else None


def evaluate(ground_truth_path: Path, eve_path: Path, responses_path: Path) -> dict[str, Any]:
    ground_truth = read_ground_truth(ground_truth_path)
    alerts = load_alerts(eve_path)
    responses = load_responses(responses_path)

    alerts_by_cid: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for alert in alerts:
        alerts_by_cid[alert["community_id"]].append(alert)
    for community_alerts in alerts_by_cid.values():
        community_alerts.sort(key=lambda alert: alert["t_alerte"])

    vp_list = []
    mttd_values = []
    mttr_values = []
    tp_count = fn_count = fp_count = tn_count = 0
    accounted_cids = set()

    for observation in ground_truth:
        community_id = observation["community_id"]
        observation_alerts = alerts_by_cid.get(community_id, [])
        accounted_cids.add(community_id)

        if observation["type"] == "legitime":
            if observation_alerts:
                fp_count += 1
            else:
                tn_count += 1
            continue

        valid_alerts = [
            alert for alert in observation_alerts if alert["t_alerte"] >= observation["t_debut"]
        ]
        if not valid_alerts:
            fn_count += 1
            if observation_alerts:
                fp_count += 1
            continue

        alert = valid_alerts[0]
        tp_count += 1
        mttd = (alert["t_alerte"] - observation["t_debut"]).total_seconds()
        mttd_values.append(mttd)

        response_times = responses.get(community_id, [])
        eligible_responses = [time for time in response_times if time >= alert["t_alerte"]]
        mttr = None
        if eligible_responses:
            mttr = (eligible_responses[0] - alert["t_alerte"]).total_seconds()
            mttr_values.append(mttr)
        elif response_times:
            raise ValueError(
                f"Réponse antérieure à l'alerte pour community_id {community_id}"
            )

        vp_list.append(
            {
                "scenario": observation["scenario_id"],
                "community_id": community_id,
                "src_ip": alert.get("src_ip"),
                "dest_ip": alert.get("dest_ip"),
                "dest_port": alert.get("dest_port"),
                "sid": alert["sid"],
                "signature": alert["signature"],
                "mttd_sec": round(mttd, 3),
                "mttr_sec": round(mttr, 3) if mttr is not None else None,
            }
        )

    for community_id, community_alerts in alerts_by_cid.items():
        if community_id not in accounted_cids:
            fp_count += 1

    total_attacks = tp_count + fn_count
    total_negative_observations = fp_count + tn_count
    legitimate_reference_count = sum(row["type"] == "legitime" for row in ground_truth)
    report = {
        "KPIs": {
            "TPR_pourcent": round(tp_count / total_attacks * 100, 2) if total_attacks else None,
            "FPR_pourcent": (
                round(fp_count / total_negative_observations * 100, 2)
                if total_negative_observations
                else None
            ),
            "MTTD_moyen_sec": mean_or_none(mttd_values),
            "MTTR_moyen_sec": mean_or_none(mttr_values),
            "VP": tp_count,
            "FN": fn_count,
            "FP": fp_count,
            "TN": tn_count,
            "observations_attaque": total_attacks,
            "observations_legitimes_reference": legitimate_reference_count,
            "observations_negatives_evaluees": total_negative_observations,
        },
        "vrais_positifs": vp_list,
    }
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Calcule les KPI de validation SOC P7.")
    parser.add_argument("--ground-truth", type=Path, default=SAMPLES_DIR / "verite_terrain.csv")
    parser.add_argument("--eve", type=Path, default=SAMPLES_DIR / "eve.json")
    parser.add_argument("--responses", type=Path, default=SAMPLES_DIR / "reponse.json")
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args()

    report = evaluate(args.ground_truth, args.eve, args.responses)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    report_path = args.output_dir / "rapport_validation.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print("=== RAPPORT DE VALIDATION P7 ===")
    print(json.dumps(report["KPIs"], indent=2, ensure_ascii=False))
    print(f"Rapport écrit : {report_path}")


if __name__ == "__main__":
    main()
