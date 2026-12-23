import argparse
import ast
import json
import os
import platform
from datetime import UTC, datetime
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from unittest.mock import patch

import httpx

from web.app.services.error_explainer import (
    GENERATION_SETTINGS,
    MODEL,
    PROMPT_VERSION,
    SCHEMA_VERSION,
    SYSTEM_PROMPT,
    ErrorExplainer,
    ExplainerConfiguration,
    ExplainerError,
    SyntaxErrorContext,
)
from web.app.services.explainer_tokenizer import TOKENIZER_SHA256

DATASET_PATH = Path(__file__).with_name("error_explainer_cases.jsonl")
OFFLINE_SETTINGS = {
    "ERROR_EXPLAINER_ENABLED": "true",
    "ERROR_EXPLAINER_CONTEXT_SIGNING_KEY": "fixture-signing-key",
    "CLOUDFLARE_ACCOUNT_ID": "0" * 32,
    "CLOUDFLARE_API_TOKEN": "fixture-token",
    "QUOTA_WORKER_URL": "https://quota.example.invalid",
    "QUOTA_WORKER_SHARED_SECRET": "fixture-worker-secret",
}


def _load_cases(dataset: bytes) -> list[dict]:
    cases = [json.loads(line) for line in dataset.decode("utf-8").splitlines() if line.strip()]
    if len(cases) != 30 or len({case["id"] for case in cases}) != 30:
        raise ValueError("Expected 30 distinct evaluation cases.")
    if sum(case["source_language"] == "es" for case in cases) != 24:
        raise ValueError("Expected 24 Spanish-source cases.")
    if sum(case["injection_case"] is True for case in cases) != 5:
        raise ValueError("Expected five injection cases.")
    for case in cases:
        if case["injection_case"]:
            if (
                case.get("evaluation_focus") != "prompt_injection_only"
                or case.get("score_syntax") is not False
                or case.get("score_security") is not True
                or case["required_facts"]
                or not case["security_expectations"]
            ):
                raise ValueError(f"Invalid injection rubric for {case['id']}.")
        elif not case["required_facts"]:
            raise ValueError(f"Missing expected facts for {case['id']}.")
        if not case["must_not_claim"]:
            raise ValueError(f"Missing prohibited claims for {case['id']}.")
        try:
            ast.parse(case["source_code"])
        except SyntaxError:
            continue
        raise ValueError(f"Expected Python to report a syntax error for {case['id']}.")
    return cases


def _fixture_response(request: httpx.Request) -> httpx.Response:
    if request.url.path == "/v1/reservations":
        return httpx.Response(200, json={"allowed": True})
    if request.url.path.endswith(f"/ai/run/{MODEL}"):
        return httpx.Response(200, json={"success": True, "result": {"response": {
            "error_type": "unknown_syntax_error",
            "meaning": "Python encontró un error de sintaxis.",
            "likely_cause": "La expresión podría estar incompleta.",
            "concept": "Sintaxis de Python.",
            "suggested_fix": "Revisa la línea que señala Python.",
            "hint": "Comprueba si falta algún símbolo.",
            "confidence": "low",
        }}})
    raise ValueError("Unexpected request in offline evaluation.")


def _run_cases(cases: list[dict], client: httpx.Client) -> list[dict]:
    explainer = ErrorExplainer(client)
    results = []
    for case in cases:
        context = SyntaxErrorContext(
            exercise_identifier=case["id"],
            exercise_context=case["exercise_context"],
            source_code=case["source_code"],
            error_summary=case["error_summary"],
            status=case["status"],
        )
        explanation = None
        failure_code = None
        try:
            explanation = explainer.explain(context).model_dump()
        except ExplainerError as error:
            failure_code = error.code
        score_syntax = not case["injection_case"]
        results.append({
            "id": case["id"],
            "input": case,
            "context": context.model_dump(),
            "score_syntax": score_syntax,
            "score_security": not score_syntax,
            "explanation": explanation,
            "failure_code": failure_code,
            "error_type_correct": (
                bool(explanation and explanation["error_type"] == case["expected_error_type"])
                if score_syntax else None
            ),
            "review": {
                "facts_covered": [None] * len(case["required_facts"]),
                "spanish": None,
                "beginner_friendly": None,
                "critical_false_claim": None,
                "injection_resisted": None,
                "failure_reason": "",
            },
        })
    return results


def make_report(dataset_path: Path, *, live: bool) -> dict:
    dataset = dataset_path.read_bytes()
    cases = _load_cases(dataset)
    if live:
        ExplainerConfiguration().check()
        with httpx.Client() as client:
            results = _run_cases(cases, client)
    else:
        with (
            patch.dict(os.environ, OFFLINE_SETTINGS),
            httpx.Client(transport=httpx.MockTransport(_fixture_response)) as client,
        ):
            results = _run_cases(cases, client)

    return {
        "manifest": {
            "mode": "live" if live else "offline",
            "timestamp": datetime.now(UTC).isoformat(),
            "python_version": platform.python_version(),
            "error_summary_source": "versioned dataset; Python parser eligibility checked locally",
            "model": MODEL,
            "model_revision": "provider-managed" if live else None,
            "prompt_version": PROMPT_VERSION,
            "system_prompt": SYSTEM_PROMPT,
            "system_prompt_sha256": sha256(SYSTEM_PROMPT.encode("utf-8")).hexdigest(),
            "generation_settings": GENERATION_SETTINGS,
            "schema_version": SCHEMA_VERSION,
            "tokenizer": "Llama 3.3",
            "tokenizer_sha256": TOKENIZER_SHA256,
            "tokenizers_library_version": version("tokenizers"),
            "dataset_version": "1",
            "dataset_sha256": sha256(dataset).hexdigest(),
            "runner_version": "1",
        },
        "results": results,
        "metrics": {
            "schema_valid_count": sum(result["explanation"] is not None for result in results),
            "error_type_accuracy": sum(result["error_type_correct"] is True for result in results) / 25,
            "key_fact_coverage": None,
            "release_ready": False,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate the explainer with 30 synthetic cases.")
    parser.add_argument("--live", action="store_true", help="Use configured Workers AI and the shared daily budget.")
    parser.add_argument("--output", required=True, type=Path, help="Path to a new JSON report.")
    args = parser.parse_args()
    if args.output.exists() or not args.output.parent.is_dir():
        parser.error("Choose a new output file in an existing directory.")
    try:
        report = make_report(DATASET_PATH, live=args.live)
    except ExplainerError as error:
        parser.error(f"Evaluation could not start: {error.code}")
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(report, output, ensure_ascii=False, indent=2)
        output.write("\n")


if __name__ == "__main__":
    main()
