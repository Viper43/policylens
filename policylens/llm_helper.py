"""Talk to the AI model on Groq, staying inside the free limits.

The model name and the key come from .env. There is no other model to fall back on.
"""
import hashlib
import json
import re
import time
from pathlib import Path

from groq import APIConnectionError, Groq, InternalServerError, RateLimitError

from .config import chat_model, groq_key

LONGEST_WAIT = 90          # seconds; a longer wait means the daily limit is used up
FREE_REQUESTS_PER_DAY = 1000
FREE_TOKENS_PER_MINUTE = 8000


class DailyLimitReached(RuntimeError):
    """Groq's free limit is used up for now. Saved work is kept, so run again later."""


class NotFreePlan(RuntimeError):
    """The limits Groq reports are higher than the free plan's, so calls might cost money."""


def seconds(value: str | None) -> float:
    """Read Groq's waiting times, such as '7.66s', '2m59.56s', '1h2m' or '120ms'."""
    if not value:
        return 0.0
    units = {"h": 3600, "m": 60, "s": 1, "ms": 0.001}
    parts = re.findall(r"([\d.]+)(ms|h|m|s)", value)
    return sum(float(n) * units[u] for n, u in parts) if parts else float(value)


class LLM:
    """Asks the model for JSON. With save_to, every reply is kept so reruns make no new calls."""

    def __init__(self, save_to: Path | None = None):
        self.model = chat_model()
        self.save_to = save_to
        self.limits: dict[str, str] = {}
        self.calls = 0
        self._client = Groq(api_key=groq_key(), max_retries=0, timeout=60)
        self._saved: dict[str, dict] = {}
        self._pause_until = 0.0
        if save_to and save_to.exists():
            for line in save_to.read_text(encoding="utf-8").splitlines():
                record = json.loads(line)
                self._saved[record["key"]] = record["reply"]

    def ask_json(self, system: str, user: str, schema: dict, max_tokens: int = 900) -> dict:
        """Send one request and return the reply as a dictionary that fits the schema."""
        request = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": 0,
            "reasoning_effort": "low",
            "max_completion_tokens": max_tokens,
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "reply", "strict": True, "schema": schema},
            },
        }
        key = hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()
        if key not in self._saved:
            reply = self._send(request)
            self._saved[key] = reply
            if self.save_to:
                self.save_to.parent.mkdir(parents=True, exist_ok=True)
                with self.save_to.open("a", encoding="utf-8") as file:
                    file.write(json.dumps({"key": key, "model": self.model, "reply": reply}) + "\n")
        return self._saved[key]

    def _send(self, request: dict) -> dict:
        problem: Exception | None = None
        for attempt in range(5):
            time.sleep(max(0.0, self._pause_until - time.monotonic()))
            try:
                response = self._client.chat.completions.with_raw_response.create(**request)
            except RateLimitError as error:
                wait = seconds(error.response.headers.get("retry-after")) or 15
                if wait > LONGEST_WAIT:
                    raise DailyLimitReached(f"Groq asks us to wait {wait / 60:.0f} minutes.") from error
                self._pause_until, problem = time.monotonic() + wait + 1, error
                continue
            except (APIConnectionError, InternalServerError) as error:
                self._pause_until, problem = time.monotonic() + 2 ** attempt, error
                continue
            self.calls += 1
            self._note_limits(response.headers)
            completion = response.parse()
            try:
                return json.loads(completion.choices[0].message.content or "")
            except json.JSONDecodeError as error:
                problem = error  # cut off or empty reply: try again
        raise RuntimeError(f"The AI model did not give a usable reply: {problem}") from problem

    def _note_limits(self, headers) -> None:
        self.limits = {k: v for k, v in headers.items() if k.lower().startswith("x-ratelimit")}
        # Slow down before the limit per minute is reached, instead of running into it.
        left = int(headers.get("x-ratelimit-remaining-tokens", FREE_TOKENS_PER_MINUTE))
        if left < 2500:
            wait = min(seconds(headers.get("x-ratelimit-reset-tokens")), LONGEST_WAIT)
            self._pause_until = time.monotonic() + wait

    def require_free_plan(self) -> dict[str, str]:
        """Stop unless the limits from the last call match Groq's free plan."""
        if not self.limits:
            schema = {"type": "object", "properties": {"ok": {"type": "boolean"}},
                      "required": ["ok"], "additionalProperties": False}
            self._send_check(schema)
        requests = int(self.limits.get("x-ratelimit-limit-requests", 10**9))
        tokens = int(self.limits.get("x-ratelimit-limit-tokens", 10**9))
        if requests > FREE_REQUESTS_PER_DAY or tokens > FREE_TOKENS_PER_MINUTE:
            raise NotFreePlan(f"Groq reports {requests} requests a day and {tokens} tokens a minute.")
        return self.limits

    def _send_check(self, schema: dict) -> None:
        self._send({
            "model": self.model,
            "messages": [{"role": "user", "content": "Reply with ok set to true."}],
            "temperature": 0, "reasoning_effort": "low", "max_completion_tokens": 200,
            "response_format": {"type": "json_schema",
                                "json_schema": {"name": "reply", "strict": True, "schema": schema}},
        })
