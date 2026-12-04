import json
import os
import re
from pathlib import Path
from typing import Any, Literal

import chromadb
import httpx
from dotenv import load_dotenv
from openrouter import OpenRouter
from openrouter.errors import OpenRouterError
from pydantic import BaseModel, ConfigDict, Field


MODULE_DIR = Path(__file__).resolve().parent
KNOWLEDGE_BASE_PATH = MODULE_DIR / "kb" / "mitre_et_topologie.txt"
REPORT_PATH = MODULE_DIR / "outputs" / "rapport_validation.json"
OUTPUT_PATH = MODULE_DIR / "outputs" / "alertes_enrichies_soc.json"
MODELS = ["nvidia/nemotron-3.5-lightning:free", "perplexity/pplx-decider-v1.3:free"]


class DiagnosticSOC(BaseModel):
    model_config = ConfigDict(extra="forbid")

    technique_mitre: str = Field(description="Identifiant et nom MITRE ATT&CK")
    criticite: Literal["Faible", "Moyenne", "Élevée", "Critique"]
    explication: str = Field(description="Analyse contextuelle selon la topologie Zero Trust")
    remediation: str = Field(description="Actions techniques à vérifier par un analyste")


def charger_base_connaissances(path: Path = KNOWLEDGE_BASE_PATH) -> tuple[list[str], Any]:
    texte_kb = path.read_text(encoding="utf-8").strip()
    if not texte_kb:
        raise ValueError(f"La base de connaissances est vide : {path}")

    chunks = [bloc.strip() for bloc in texte_kb.split("\n\n") if bloc.strip()]
    collection = chromadb.Client().create_collection(name="soc_knowledge_base")
    collection.add(documents=chunks, ids=[f"doc_{index}" for index in range(len(chunks))])
    return chunks, collection


def analyser_avec_llm(client: OpenRouter, prompt_text: str) -> dict[str, str]:
    last_error: Exception | None = None
    for model_id in MODELS:
        try:
            response = client.chat.send(
                model=model_id,
                temperature=0,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Tu es un analyste SOC. Réponds uniquement par un objet JSON valide contenant "
                            "exactement les clés technique_mitre, criticite, explication et remediation. "
                            "N'ajoute aucun texte avant ou après le JSON. Distingue les faits des hypothèses "
                            "et ne prétends pas avoir exécuté une action."
                        ),
                    },
                    {"role": "user", "content": prompt_text},
                ],
            )
        except (OpenRouterError, httpx.HTTPError) as exc:
            print(f"[!] Modèle {model_id} indisponible ({type(exc).__name__}).")
            last_error = exc
            continue

        try:
            raw_content = response.choices[0].message.content.strip()
            match = re.search(r"\{.*\}", raw_content, re.DOTALL)
            if not match:
                raise ValueError(f"Réponse non-JSON reçue : {raw_content[:120]}")
            parsed = json.loads(match.group(0))
            return DiagnosticSOC.model_validate(parsed).model_dump()
        except (AttributeError, IndexError, ValueError) as exc:
            print(f"[!] Réponse invalide du modèle {model_id} ({type(exc).__name__}).")
            last_error = exc

    raise RuntimeError(f"Tous les modèles configurés ont échoué. Dernière erreur : {last_error}") from last_error


def run_assistant() -> Path:
    load_dotenv()
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise ValueError("OPENROUTER_API_KEY est absent de l'environnement.")
    if not REPORT_PATH.is_file():
        raise FileNotFoundError(f"Rapport KPI absent : {REPORT_PATH}. Exécuter evaluateur_kpi.py d'abord.")

    data = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
    vrais_positifs = data.get("vrais_positifs")
    if not isinstance(vrais_positifs, list):
        raise ValueError(f"Le rapport ne contient pas une liste 'vrais_positifs' : {REPORT_PATH}")

    chunks, collection = charger_base_connaissances()
    client = OpenRouter(api_key=api_key, timeout_ms=15000)
    alertes_enrichies = []

    print("ANALYSE PAR L'ASSISTANT SOC (RAG + OPENROUTER)")
    for vp in vrais_positifs:
        print(f"Traitement de l'alerte {vp['scenario']} ({vp['signature']})...")
        query = (
            f"Alerte {vp['signature']} depuis {vp['src_ip']} vers "
            f"{vp['dest_ip']} port {vp['dest_port']}"
        )
        retrieved = collection.query(query_texts=[query], n_results=min(2, len(chunks)))
        context = "\n".join(retrieved["documents"][0])
        prompt = f"""Contexte de la base de connaissances (topologie Zero Trust et fiches MITRE) :
{context}

Alerte confirmée (vrai positif) à diagnostiquer :
- Scénario : {vp['scenario']}
- Signature : {vp['signature']} (SID {vp['sid']})
- Source : {vp['src_ip']} -> destination : {vp['dest_ip']}:{vp['dest_port']}
- MTTD : {vp['mttd_sec']} secondes
- MTTR : {vp['mttr_sec']} secondes (null si indisponible)

Fournis une analyse et des recommandations à faire vérifier par un humain. Ne propose pas d'action automatique."""

        diagnostic = analyser_avec_llm(client, prompt)
        alertes_enrichies.append({**vp, "diagnostic_ia": diagnostic})
        print(json.dumps(diagnostic, indent=2, ensure_ascii=False))

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(
        json.dumps(alertes_enrichies, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Fichier généré : {OUTPUT_PATH}")
    return OUTPUT_PATH


if __name__ == "__main__":
    run_assistant()
