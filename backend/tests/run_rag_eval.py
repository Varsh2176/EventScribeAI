"""Evaluate one mock RAG answer with a local Ollama judge when DeepEval can load it.

This process uses its own database. It does not call GroqCloud and does not read or
write the live application database.
"""
import json
import re
import sys
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.config import settings
from app.main import app

ROOT = BACKEND_DIR.parent
OUT = ROOT / "test-results" / "rag"
BRIEF = (
    "Synthetic Workshop on Coastal Sensors\n"
    "Date: 18 April 2026\n"
    "Venue: Harbour Hall\n"
    "Speaker: Dr. Lila Menon, coastal instrumentation researcher\n"
    "Registered participants: 24\n"
    "Attended participants: 21\n"
    "The workshop demonstrated a tide gauge and a salinity probe.\n"
)


def lexical_scores(answer: str, context: str) -> dict:
    answer_words = set(re.findall(r"[a-z0-9]{4,}", answer.lower()))
    context_words = set(re.findall(r"[a-z0-9]{4,}", context.lower()))
    overlap = len(answer_words & context_words) / max(len(answer_words), 1)
    sentences = [part.strip() for part in re.split(r"[.!?]\s+", answer) if len(part.split()) > 4]
    supported = 0
    for sentence in sentences:
        words = set(re.findall(r"[a-z0-9]{4,}", sentence.lower()))
        if not words:
            continue
        if len(words & context_words) / len(words) >= 0.34:
            supported += 1
    faithfulness = supported / max(len(sentences), 1)
    numbers = set(re.findall(r"\b\d+(?:\.\d+)?\b", answer))
    context_numbers = set(re.findall(r"\b\d+(?:\.\d+)?\b", context))
    invented_numbers = sorted(numbers - context_numbers - {"1", "2", "3", "4", "5"})
    return {
        "token_overlap": round(overlap, 3),
        "sentence_support": round(faithfulness, 3),
        "unsupported_numbers": invented_numbers,
        "mentions_speaker": "lila menon" in answer.lower(),
        "mentions_tide_gauge": "tide gauge" in answer.lower(),
    }


def deepeval_scores(question: str, answer: str, context: str) -> dict:
    try:
        try:
            from deepeval.models import OllamaModel
        except ImportError:
            from deepeval.models.llms.ollama_model import OllamaModel
        from deepeval.metrics import (
            AnswerRelevancyMetric,
            FaithfulnessMetric,
            HallucinationMetric,
        )
        from deepeval.test_case import LLMTestCase
    except Exception as exc:
        return {"ran": False, "reason": f"DeepEval could not be imported: {exc}"}

    try:
        from deepeval.metrics import ContextualRelevancyMetric
    except Exception:
        ContextualRelevancyMetric = None

    model = OllamaModel(model="llama3.2:latest", base_url="http://127.0.0.1:11434")
    case = LLMTestCase(
        input=question,
        actual_output=answer,
        expected_output="The speaker is Dr. Lila Menon and the venue is Harbour Hall.",
        retrieval_context=[context],
        context=[context],
    )
    metric_classes = [
        ("faithfulness", FaithfulnessMetric),
        ("answer_relevance", AnswerRelevancyMetric),
        ("hallucination", HallucinationMetric),
    ]
    if ContextualRelevancyMetric is not None:
        metric_classes.append(("contextual_accuracy", ContextualRelevancyMetric))

    scores = {"ran": True, "judge": "ollama llama3.2:latest", "metrics": {}}
    for name, metric_cls in metric_classes:
        try:
            metric = metric_cls(model=model, threshold=0.5, include_reason=True, async_mode=False, eval_mode="llm")
            metric.measure(case)
            scores["metrics"][name] = {
                "score": metric.score,
                "passed": bool(metric.is_successful()),
                "reason": (metric.reason or "")[:500],
            }
        except TypeError:
            try:
                metric = metric_cls(model=model, threshold=0.5, async_mode=False, eval_mode="llm")
                metric.measure(case)
                scores["metrics"][name] = {
                    "score": metric.score,
                    "passed": bool(metric.is_successful()),
                    "reason": (getattr(metric, "reason", "") or "")[:500],
                }
            except Exception as exc:
                scores["metrics"][name] = {"error": str(exc)[:500]}
        except Exception as exc:
            scores["metrics"][name] = {"error": str(exc)[:500]}
    return scores


def main() -> int:
    data = OUT.parent / "rag-data"
    settings.data_dir = str(data)
    settings.sqlite_path = str(data / "rag-eval.db")
    OUT.mkdir(parents=True, exist_ok=True)

    with TestClient(app) as client:
        login = client.post(
            "/api/auth/login",
            json={"email": "organizer@eventscribe.local", "password": "demo1234", "remember": False},
        )
        if login.status_code != 200:
            print(login.text)
            return 1
        client.headers["Authorization"] = f"Bearer {login.json()['access_token']}"
        created = client.post(
            "/api/events",
            json={
                "title": "Synthetic Workshop on Coastal Sensors",
                "category": "workshop",
                "department": "Electronics",
                "institution": "Harbour Institute",
                "event_date": "2026-04-18",
                "venue": "Harbour Hall",
                "organizer_name": "Dr. Meera Das",
            },
        )
        event_id = created.json()["event"]["id"]
        client.post(
            f"/api/documents/upload/{event_id}",
            files=[("files", ("coastal_brief.txt", BRIEF.encode(), "text/plain"))],
        )
        templates = client.get("/api/templates").json()["templates"]
        chosen = next(item for item in templates if item["name"] == "Minimal Professional Report")
        generated = client.post(
            "/api/reports/generate",
            json={
                "event_id": event_id,
                "template_id": chosen["id"],
                "writing_style": "academic",
                "report_length": "concise",
            },
        )
        report = generated.json()["report"]
        sections = report["document_model"]["sections"]
        answer = "\n".join(section["content"] for section in sections)
        search = client.get(f"/api/documents/search/{event_id}", params={"q": "speaker tide gauge"})
        top = (search.json().get("results") or [{}])[0]

    result = {
        "mode": "mock",
        "model": report.get("model_used"),
        "is_mock": report.get("is_mock"),
        "retrieved_filename": top.get("filename"),
        "local_evaluator": lexical_scores(answer, BRIEF),
    }
    (OUT / "rag-eval.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    result["deepeval"] = deepeval_scores(
        "Who spoke at the coastal sensor workshop, and what did the session demonstrate?",
        answer[:2500],
        BRIEF,
    )
    (OUT / "rag-eval.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("mode", "is_mock", "retrieved_filename", "local_evaluator")}, indent=2))
    print("deepeval_ran", result["deepeval"].get("ran"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
