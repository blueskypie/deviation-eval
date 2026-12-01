"""Unit tests for the LLM agent SUT (stdlib unittest; no API key needed).

The model's replies are faked via an injected ``chat_fn``, so these
tests exercise the loop, the tool, citation binding, and the abstention
paths without any network call.
"""

import json
import os
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

os.environ["LLM_API_KEY"] = "test-key-not-real"

from sut.base import Case  # noqa: E402
from sut.llm_agent import LLMAgentSUT, search_evidence  # noqa: E402

NARRATIVE = (
    "Subject S-1 received a double dose of study drug "
    "under protocol PROTO-1."
)


def _case(case_id: str = "T-1") -> Case:
    return Case(
        case_id=case_id,
        family="dosing",
        narrative=NARRATIVE,
        evidence={f"{case_id}-narrative": NARRATIVE},
        gold_label="critical",
    )


class TestSearchEvidence(unittest.TestCase):
    def test_finds_matching_sentence(self) -> None:
        hits = search_evidence(_case(), "double dose")
        self.assertEqual(len(hits), 1)
        self.assertIn("double dose", hits[0])

    def test_no_match_returns_empty(self) -> None:
        self.assertEqual(search_evidence(_case(), "anaphylaxis"), [])


class TestLLMAgentSUT(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.traces = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _agent(self, replies: list[str]) -> LLMAgentSUT:
        queue = list(replies)

        def fake_chat(messages: list[dict[str, str]]) -> str:
            return queue.pop(0)

        return LLMAgentSUT(chat_fn=fake_chat, traces_dir=self.traces)

    def test_search_then_final_binds_verbatim_citation(self) -> None:
        final = json.dumps(
            {
                "class": "critical",
                "confidence": 0.9,
                "root_cause": "Double dose recorded.",
                "suggested_action": "Monitor subject.",
                "citation_quote": "received a double dose of study drug",
            }
        )
        agent = self._agent(["SEARCH: double dose", f"FINAL: {final}"])
        draft = agent.classify(_case())
        self.assertFalse(draft.abstained)
        self.assertEqual(draft.predicted_class, "critical")
        cite = draft.citations[0]
        self.assertGreaterEqual(cite.char_start, 0)
        self.assertEqual(
            NARRATIVE[cite.char_start : cite.char_end], cite.quote
        )
        trace = (self.traces / "T-1.jsonl").read_text()
        self.assertIn("SEARCH: double dose", trace)
        self.assertIn("FINAL:", trace)

    def test_paraphrased_citation_is_marked_invalid(self) -> None:
        final = json.dumps(
            {
                "class": "critical",
                "confidence": 0.9,
                "root_cause": "Double dose recorded.",
                "suggested_action": "Monitor subject.",
                "citation_quote": "the patient got too much medicine",
            }
        )
        agent = self._agent([f"FINAL: {final}"])
        draft = agent.classify(_case())
        self.assertFalse(draft.abstained)
        self.assertEqual(draft.citations[0].char_start, -1)

    def test_never_final_abstains_after_max_steps(self) -> None:
        agent = self._agent(["SEARCH: dose"] * 5)
        draft = agent.classify(_case())
        self.assertTrue(draft.abstained)
        self.assertEqual(draft.confidence, 0.0)

    def test_no_api_key_abstains_without_calling_model(self) -> None:
        called: list[bool] = []

        def fake_chat(messages: list[dict[str, str]]) -> str:
            called.append(True)
            return "FINAL: {}"

        agent = LLMAgentSUT(chat_fn=fake_chat, traces_dir=self.traces)
        agent.api_key = ""
        draft = agent.classify(_case())
        self.assertTrue(draft.abstained)
        self.assertEqual(called, [])
        self.assertIn("LLM_API_KEY", draft.root_cause)

    def test_prompt_does_not_hand_the_agent_the_family(self) -> None:
        # In this synthetic bank family maps one-to-one onto the gold
        # label by construction, so handing it to the agent would hand
        # it the answer. The prompt must carry only the case id.
        seen: list[list[dict[str, str]]] = []

        def fake_chat(messages: list[dict[str, str]]) -> str:
            seen.append(list(messages))
            return "FINAL: {}"

        agent = LLMAgentSUT(chat_fn=fake_chat, traces_dir=self.traces)
        agent.classify(_case())
        self.assertEqual(len(seen), 1)
        user_content = seen[0][1]["content"]
        self.assertNotIn("family", user_content)
        self.assertNotIn("dosing", user_content)


class _FakeResponse:
    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, *exc: object) -> bool:
        return False

    def read(self) -> bytes:
        return json.dumps(
            {"choices": [{"message": {"content": "ok"}}]}
        ).encode()


class TestReadTimeoutRetry(unittest.TestCase):
    """Regression: a read timeout must join the busy/retry path.

    On the first live run (2026-11-29) 23 of 54 traces ended in a
    step-1 "The read operation timed out" abstention, because a
    timeout raised straight past the fallback chain. A timeout is
    transient like a 429, so _call_endpoint must retry it.
    """

    def test_read_timeout_is_retried_like_a_busy_reply(self) -> None:
        calls = {"n": 0}

        def fake_urlopen(request: object, timeout: float = 60) -> _FakeResponse:
            calls["n"] += 1
            if calls["n"] == 1:
                raise TimeoutError("The read operation timed out")
            return _FakeResponse()

        agent = LLMAgentSUT(
            models=["m1"], max_retries=2, base_delay=0,
            sleep_fn=lambda s: None,
        )
        with mock.patch("urllib.request.urlopen", fake_urlopen):
            reply = agent._call_endpoint([{"role": "user", "content": "hi"}])
        self.assertEqual(reply, "ok")
        self.assertEqual(calls["n"], 2)


class TestTraceSubdir(unittest.TestCase):
    """The ablation pass must not overwrite the main pass's traces."""

    def test_trace_subdir_redirects_the_trace_file(self) -> None:
        replies = iter([
            'FINAL: {"class": "critical", "confidence": 0.9, '
            '"root_cause": "x", "suggested_action": "y", '
            '"citation_quote": "double dose"}'
        ])
        with tempfile.TemporaryDirectory() as tmp:
            agent = LLMAgentSUT(
                chat_fn=lambda msgs: next(replies),
                traces_dir=Path(tmp),
            )
            agent.trace_subdir = "ablation"
            agent.classify(_case())
            self.assertTrue((Path(tmp) / "ablation" / "T-1.jsonl").exists())
            self.assertFalse((Path(tmp) / "T-1.jsonl").exists())


if __name__ == "__main__":


    unittest.main()
