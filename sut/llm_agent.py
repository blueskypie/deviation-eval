"""LLM agent system under test — a hand-rolled ReAct-style agent loop.

No framework (no LangChain): writing the loop is the demonstration.
The agent does *not* get the evidence up front. It has one tool,
``search_evidence(keyword)``, and each step replies in one of two forms:

    SEARCH: <keyword>   -> the loop runs the tool, feeds sentences back
    FINAL: <json>        -> a structured draft (class, confidence,
                            root_cause, suggested_action, citation_quote)

The loop caps at 5 steps; if the model never reaches FINAL, the case is
recorded as an abstention, not silently dropped. Every step is logged
to ``traces/<case_id>.jsonl`` — the observability habit, in miniature.

Access is via raw HTTP (``urllib.request``, standard library) to an
OpenAI-compatible chat endpoint — by default Google's Gemini endpoint,
because the configured models are Gemini models. Configuration:

    LLM_API_KEY    (required — never committed; see .gitignore)
    LLM_BASE_URL   (default: https://generativelanguage.googleapis.com/v1beta/openai/)
    LLM_MODELS     (comma-separated override of the model list)
    LLM_MODEL      (single-model override, if LLM_MODELS is unset)
    LLM_MAX_RETRIES / LLM_BASE_DELAY  (retry tuning overrides)

Models are tried in order (``MODELS_TO_TRY``). If a model is busy —
HTTP 429 (rate limited) or 503 (overloaded) — the call is retried up
to ``MAX_RETRIES`` total tries for that model, waiting ``BASE_DELAY``
seconds before the first retry and doubling the wait each time
(2s, 4s, 8s at the defaults). A model that stays busy, or answers 404,
falls through to the next model in the list; if every model is
exhausted the call raises and ``classify`` records an abstention.
The model that actually answered is recorded in the trace.

Temperature is 0. If no key is set, ``classify`` abstains on every case
with a root cause saying so, so ``python -m harness.run --sut llm``
skips cleanly instead of crashing. A run over ~54 cases costs a few
cents at the default model.

Citation honesty: the agent's ``citation_quote`` must be copied verbatim
from retrieved evidence. If the quote is a verbatim substring of a
document, the citation is bound to its real offsets. If it is not —
paraphrased or invented — the citation is kept with offsets ``-1``,
which the harness's citation-validity check counts as invalid rather
than letting a fabricated offset pass. That contrast (a grounded-looking
draft failing mechanical verification) is the point of scoring this
system with the same harness as the rule baseline.
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable

from .base import Case, Citation, Draft, SystemUnderTest

ROOT = Path(__file__).resolve().parent.parent
CLASSES = ("minor", "major", "critical")
SEVERITY: dict[str, str] = {"minor": "low", "major": "moderate", "critical": "high"}
MAX_STEPS = 5

# Model fallback chain: tried in this order. If a model is busy it is
# retried up to MAX_RETRIES total tries, waiting BASE_DELAY seconds
# before the first retry and doubling each time, before the next model
# in the list is tried.
MODELS_TO_TRY: list[str] = [
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
]
MAX_RETRIES = 4  # total tries per model when it is busy
BASE_DELAY = 2.0  # seconds; doubles on each successive retry
DEFAULT_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
BUSY_STATUS = (429, 503)  # rate limited / overloaded: retry, then fall through


class _ModelBusyError(RuntimeError):
    """The model answered 429/503 — worth retrying, then falling through."""


class _ModelNotFoundError(RuntimeError):
    """The endpoint does not know this model — fall through at once."""

SYSTEM_PROMPT = (
    "You classify protocol deviations for a clinical trial. "
    "You do NOT have the evidence yet. Use SEARCH to retrieve it, "
    "then answer with FINAL. Reply with exactly one line per step, "
    "either 'SEARCH: <keyword>' or 'FINAL: <json>'. "
    "The FINAL json must have keys: class (minor, major, or critical), "
    "confidence (0.0-1.0), root_cause, suggested_action, citation_quote. "
    "citation_quote must be copied VERBATIM from evidence you retrieved, "
    "not paraphrased. If the evidence is too weak to classify, answer "
    "FINAL with class minor, confidence 0.0 and root_cause saying so; "
    "the harness records low-confidence drafts as abstentions."
)


def search_evidence(case: Case, keyword: str) -> list[str]:
    """The agent's one tool: sentences matching ``keyword``.

    Searches the narrative plus every evidence document, returning the
    matching sentences (each prefixed with its document id so the agent
    can cite the source it actually retrieved).
    """
    keyword = keyword.strip().lower()
    if not keyword:
        return []
    docs: dict[str, str] = {f"{case.case_id}-narrative": case.narrative}
    docs.update(case.evidence)
    hits: list[str] = []
    for doc_id, text in docs.items():
        for sentence in re.split(r"(?<=[.!?])\s+", text):
            if keyword in sentence.lower():
                hits.append(f"[{doc_id}] {sentence.strip()}")
    return hits


def _bind_citation(case: Case, quote: str) -> Citation:
    """Bind ``quote`` to real offsets, or mark it invalid with -1."""
    docs: dict[str, str] = {f"{case.case_id}-narrative": case.narrative}
    docs.update(case.evidence)
    for doc_id, text in docs.items():
        start = text.find(quote)
        if start >= 0:
            return Citation(
                document_id=doc_id,
                quote=quote,
                char_start=start,
                char_end=start + len(quote),
            )
    first_doc = next(iter(docs))
    return Citation(document_id=first_doc, quote=quote, char_start=-1, char_end=-1)


class LLMAgentSUT(SystemUnderTest):
    """ReAct-style agent SUT. ``chat_fn`` is injectable for offline tests.

    ``chat_fn(messages) -> str`` receives the OpenAI-style message list
    and returns the model's one-line reply. When omitted, the default
    implementation calls the configured HTTP endpoint.
    """

    name = "llm-agent-v1"

    def __init__(
        self,
        chat_fn: Callable[[list[dict[str, str]]], str] | None = None,
        traces_dir: Path | None = None,
        models: list[str] | None = None,
        max_retries: int | None = None,
        base_delay: float | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self._chat_fn = chat_fn or self._call_endpoint
        self.traces_dir = traces_dir or (ROOT / "traces")
        # Set by the harness to "ablation" for the ablation pass so
        # those traces land in traces/ablation/ instead of
        # overwriting the main pass's traces.
        self.trace_subdir = ""
        self.api_key = os.environ.get("LLM_API_KEY", "")
        self.base_url = os.environ.get("LLM_BASE_URL", DEFAULT_BASE_URL)
        if models is not None:
            self.models = models
        elif os.environ.get("LLM_MODELS"):
            self.models = [
                m.strip() for m in os.environ["LLM_MODELS"].split(",") if m.strip()
            ]
        elif os.environ.get("LLM_MODEL"):
            self.models = [os.environ["LLM_MODEL"]]
        else:
            self.models = list(MODELS_TO_TRY)
        self.model = self.models[0]  # first choice; see last_model_used
        self.max_retries = (
            max_retries
            if max_retries is not None
            else int(os.environ.get("LLM_MAX_RETRIES", MAX_RETRIES))
        )
        self.base_delay = (
            base_delay
            if base_delay is not None
            else float(os.environ.get("LLM_BASE_DELAY", BASE_DELAY))
        )
        self._sleep = sleep_fn
        self.last_model_used: str | None = None

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    def _call_once(self, model: str, messages: list[dict[str, str]]) -> str:
        """One chat-completion attempt against one model."""
        payload = json.dumps(
            {
                "model": model,
                "messages": messages,
                "temperature": 0,
                "max_tokens": 600,
            }
        ).encode()
        request = urllib.request.Request(
            f"{self.base_url.rstrip('/')}/chat/completions",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                body = json.loads(response.read())
        except urllib.error.HTTPError as exc:
            if exc.code in BUSY_STATUS:
                raise _ModelBusyError(f"{model}: HTTP {exc.code}") from exc
            if exc.code == 404:
                raise _ModelNotFoundError(f"{model}: HTTP 404") from exc
            raise RuntimeError(f"LLM endpoint call failed: HTTP {exc.code}") from exc
        except TimeoutError as exc:
            # A read timeout is transient in the same way a 429 is:
            # the endpoint was too slow this time, not gone for good.
            # Route it into the busy path so the fallback chain
            # retries with backoff instead of losing the whole case
            # to an abstention. (On a live run on 2026-11-29, 23 of
            # 54 traces ended in a step-1 read timeout.)
            raise _ModelBusyError(f"{model}: read timed out") from exc
        except urllib.error.URLError as exc:
            if "timed out" in str(exc.reason).lower():
                raise _ModelBusyError(f"{model}: {exc.reason}") from exc
            raise RuntimeError(f"LLM endpoint call failed: {exc}") from exc
        return str(body["choices"][0]["message"]["content"]).strip()

    def _call_endpoint(self, messages: list[dict[str, str]]) -> str:
        """Call the endpoint, walking the model fallback chain.

        Per model: up to ``max_retries`` total tries while it answers
        busy (429/503) or a read times out, waiting base_delay, then
        2x, then 4x between tries. A 404 moves straight to the next
        model. Any other error (e.g. 401 — a bad key will fail on
        every model) raises at once.
        """
        last_busy: _ModelBusyError | None = None
        for model in self.models:
            for attempt in range(1, self.max_retries + 1):
                try:
                    reply = self._call_once(model, messages)
                except _ModelBusyError as exc:
                    last_busy = exc
                    if attempt < self.max_retries:
                        self._sleep(self.base_delay * 2 ** (attempt - 1))
                    continue
                except _ModelNotFoundError:
                    break
                self.last_model_used = model
                return reply
        raise RuntimeError(
            f"All models busy or unavailable (tried {self.models}): {last_busy}"
        )

    def _abstain(self, case: Case, reason: str) -> Draft:
        return Draft(
            case_id=case.case_id,
            predicted_class="minor",
            severity=SEVERITY["minor"],
            root_cause=reason,
            action="Route to a human reviewer for manual classification.",
            confidence=0.0,
            abstained=True,
        )

    def classify(self, case: Case) -> Draft:
        if not self.available:
            return self._abstain(
                case, "No LLM_API_KEY set; LLM path skipped (see README)."
            )
        trace_dir = (
            self.traces_dir / self.trace_subdir
            if self.trace_subdir
            else self.traces_dir
        )
        trace_dir.mkdir(parents=True, exist_ok=True)
        trace_path = trace_dir / f"{case.case_id}.jsonl"
        messages: list[dict[str, str]] = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"Classify deviation {case.case_id}. "
                    "Search the evidence first."
                ),
            },
        ]
        with trace_path.open("w", encoding="utf-8") as trace:
            for step in range(1, MAX_STEPS + 1):
                try:
                    reply = self._chat_fn(messages)
                except Exception as exc:  # noqa: BLE001 - endpoint failure = abstain
                    trace.write(json.dumps({"step": step, "error": str(exc)}) + "\n")
                    return self._abstain(case, f"LLM call failed: {exc}")
                messages.append({"role": "assistant", "content": reply})
                record: dict[str, object] = {"step": step, "reply": reply}
                if self.last_model_used is not None:
                    record["model"] = self.last_model_used
                if reply.startswith("SEARCH:"):
                    keyword = reply[len("SEARCH:"):].strip()
                    hits = search_evidence(case, keyword)
                    record["tool"] = f"search_evidence({keyword!r})"
                    record["tool_result"] = hits
                    trace.write(json.dumps(record) + "\n")
                    messages.append(
                        {
                            "role": "user",
                            "content": (
                                "Evidence sentences:\n" + "\n".join(hits)
                                if hits
                                else "No evidence sentences matched that keyword."
                            ),
                        }
                    )
                    continue
                if reply.startswith("FINAL:"):
                    record["tool"] = None
                    trace.write(json.dumps(record) + "\n")
                    return self._draft_from_final(case, reply[len("FINAL:"):].strip())
                record["tool"] = None
                record["note"] = "Unparseable reply; treated as a wasted step."
                trace.write(json.dumps(record) + "\n")
                messages.append(
                    {
                        "role": "user",
                        "content": "That reply was neither SEARCH: nor FINAL:. "
                        "Reply with SEARCH: <keyword> or FINAL: <json>.",
                    }
                )
            return self._abstain(
                case,
                f"No FINAL answer within {MAX_STEPS} steps; abstained.",
            )

    def _draft_from_final(self, case: Case, raw_json: str) -> Draft:
        try:
            data = json.loads(raw_json)
            predicted = str(data["class"]).lower()
            if predicted not in CLASSES:
                raise ValueError(f"unknown class {predicted!r}")
            confidence = float(data.get("confidence", 0.0))
            quote = str(data.get("citation_quote", "")).strip()
            root_cause = str(data.get("root_cause", ""))
            action = str(data.get("suggested_action", ""))
        except (ValueError, KeyError, TypeError) as exc:
            return self._abstain(case, f"FINAL json was invalid: {exc}")
        if confidence <= 0.0 or not quote:
            return self._abstain(case, "Agent gave no usable citation; abstained.")
        return Draft(
            case_id=case.case_id,
            predicted_class=predicted,
            severity=SEVERITY[predicted],
            root_cause=root_cause,
            action=action,
            confidence=min(max(confidence, 0.0), 1.0),
            citations=[_bind_citation(case, quote)],
        )
