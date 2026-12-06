"""Controlled SIE text generation for AXIOM."""

import os
import time

from dataclasses import dataclass


@dataclass(frozen=True)
class GenerationOutput:
    text: str
    model: str
    elapsed_seconds: float
    finish_reason: str
    usage: dict
    ttft_ms: float | None
    tpot_ms: float | None


class GenerationAdapter:

    def __init__(
        self,
        client=None,
        model=None,
        max_new_tokens=2048,
        grammar=None,
    ):
        self.client = client
        self._injected_client = client is not None
        self.grammar = grammar
        self.model = model or os.getenv(
            "SIE_GENERATION_MODEL"
        )

        self.max_new_tokens = max_new_tokens
        self.history = []

        if not self.model:
            raise ValueError(
                "Set SIE_GENERATION_MODEL to an "
                "available generation model identifier."
            )

    def _connect(self):
        if self.client is not None:
            return

        if os.getenv("AXIOM_ALLOW_LIVE_SIE") != "1":
            raise PermissionError(
                "Live SIE inference is disabled."
            )

        from sie_sdk import SIEClient

        key = os.getenv("SIE_API_KEY")

        if not key:
            raise RuntimeError("SIE_API_KEY is missing.")

        self.client = SIEClient(
            base_url=os.getenv("SIE_BASE_URL")
            or "https://api.superlinked.com",
            api_key=key,
            timeout_s=120,
        )

    def generate(self, prompt):
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("Prompt cannot be empty.")

        if not self._injected_client and os.getenv("AXIOM_ALLOW_LIVE_SIE") != "1":
            raise PermissionError("Live inference is disabled.")

        self._connect()

        started = time.perf_counter()

        options = {}
        if self.grammar is not None:
            options["grammar"] = self.grammar

        result = self.client.generate(
            model=self.model,
            prompt=prompt,
            max_new_tokens=self.max_new_tokens,
            temperature=0.1,
            seed=42,
            max_oom_retries=0,
            **options,
        )

        elapsed = time.perf_counter() - started

        if not isinstance(result, dict):
            raise TypeError(
                "Unexpected SIE generation response."
            )

        text = result.get("text")

        if not isinstance(text, str) or not text.strip():
            raise RuntimeError(
                "Model returned no usable text."
            )

        usage = result.get("usage") or {}

        if not isinstance(usage, dict):
            usage = {}

        output = GenerationOutput(
            text=text,
            model=str(result.get("model", self.model)),
            elapsed_seconds=elapsed,
            finish_reason=str(
                result.get("finish_reason", "unknown")
            ),
            usage=dict(usage),
            ttft_ms=result.get("ttft_ms"),
            tpot_ms=result.get("tpot_ms"),
        )

        self.history.append(output)

        return output
