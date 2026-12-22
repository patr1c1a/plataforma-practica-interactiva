import hashlib
import json
from functools import lru_cache
from pathlib import Path

from tokenizers import Tokenizer


TOKENIZER_PATH = Path(__file__).resolve().parents[3] / "runtime/tokenizers/llama-3.3.json"
TOKENIZER_SHA256 = "6b9e4e7fb171f92fd137b777cc2714bf87d11576700a1dcd7a399e7bbe39537b"
PROVIDER_TOKEN_MARGIN = 64


@lru_cache(maxsize=1)
def _load_tokenizer() -> Tokenizer:
    data = TOKENIZER_PATH.read_bytes()
    if hashlib.sha256(data).hexdigest() != TOKENIZER_SHA256:
        raise ValueError("Unexpected Llama tokenizer file")
    return Tokenizer.from_buffer(data)


def count_prompt_tokens(messages: list[dict[str, str]], schema: dict) -> int:
    """Estimate the hosted prompt size with Llama's chat framing and schema."""
    parts = ["<|begin_of_text|>"]
    for message in messages:
        role = message["role"]
        parts.append(
            f"<|start_header_id|>{role}<|end_header_id|>\n\n"
            f"{message['content']}<|eot_id|>"
        )
    parts.append("<|start_header_id|>assistant<|end_header_id|>\n\n")
    parts.append(json.dumps(schema, ensure_ascii=False, separators=(",", ":")))
    encoding = _load_tokenizer().encode("".join(parts), add_special_tokens=False)
    return len(encoding.ids) + PROVIDER_TOKEN_MARGIN
