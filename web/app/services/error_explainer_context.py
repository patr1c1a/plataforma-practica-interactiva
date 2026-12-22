import hmac
from base64 import b64decode, urlsafe_b64encode
from time import time
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from web.app.services.error_explainer import (
    MAX_ERROR_SUMMARY_LENGTH,
    ExplainerError,
    ExplainRequest,
)
from web.app.services.execution import ExecutionResult, fingerprint_source_code

CONTEXT_LIFETIME_SECONDS = 600
MAX_CONTEXT_TOKEN_LENGTH = 24_000


class SignedRunContext(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    run_id: str
    category: str
    function_name: str
    status: Literal["syntax_error"]
    error_summary: str = Field(min_length=1, max_length=MAX_ERROR_SUMMARY_LENGTH)
    source_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    expires_at: float


def issue_run_context(
    category: str, function_name: str, result: ExecutionResult, signing_key: bytes
) -> tuple[str, str] | None:
    error_summary = result.get("raw_output", "")
    source_fingerprint = result.get("source_fingerprint")
    if (
        not signing_key
        or result.get("status") != "syntax_error"
        or result.get("error_origin") != "learner"
        or result.get("explanation_eligible") is not True
        or not source_fingerprint
        or not 1 <= len(error_summary) <= MAX_ERROR_SUMMARY_LENGTH
    ):
        return None

    claims = SignedRunContext(
        run_id=uuid4().hex,
        category=category,
        function_name=function_name,
        status="syntax_error",
        error_summary=error_summary,
        source_fingerprint=source_fingerprint,
        expires_at=time() + CONTEXT_LIFETIME_SECONDS,
    )
    payload = urlsafe_b64encode(claims.model_dump_json().encode("utf-8"))
    signature = hmac.digest(signing_key, payload, "sha256").hex().encode("ascii")
    token = (payload + b"." + signature).decode("ascii")
    return claims.run_id, token


def verify_run_context(
    request: ExplainRequest, category: str, function_name: str, signing_key: bytes
) -> SignedRunContext:
    if not signing_key or len(request.result_context) > MAX_CONTEXT_TOKEN_LENGTH:
        raise ExplainerError("invalid_context")

    try:
        payload, signature = request.result_context.encode("ascii").split(b".")
        expected_signature = hmac.digest(signing_key, payload, "sha256").hex().encode("ascii")
        if not hmac.compare_digest(signature, expected_signature):
            raise ExplainerError("invalid_context")
        claims = SignedRunContext.model_validate_json(
            b64decode(payload, altchars=b"-_", validate=True)
        )
        source_fingerprint = fingerprint_source_code(request.source_code)
    except ValueError:
        raise ExplainerError("invalid_context") from None

    if (
        claims.expires_at <= time()
        or claims.run_id != request.run_id
        or claims.category != category
        or claims.function_name != function_name
        or not hmac.compare_digest(claims.source_fingerprint, source_fingerprint)
    ):
        raise ExplainerError("invalid_context")
    return claims
