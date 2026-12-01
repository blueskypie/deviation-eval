"""Unit tests for the LLM model fallback chain (offline; no network).

``_call_once`` is replaced on the instance with a scripted fake, and
``sleep_fn`` records delays instead of sleeping, so the tests exercise
the retry / fall-through logic exactly as configured: models in order,
up to MAX_RETRIES tries per busy model, delays doubling from
BASE_DELAY.
"""

import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

os.environ["LLM_API_KEY"] = "test-key-not-real"

from sut.llm_agent import (  # noqa: E402
    BASE_DELAY,
    MODELS_TO_TRY,
    LLMAgentSUT,
    _ModelBusyError,
    _ModelNotFoundError,
)

MESSAGES = [{"role": "user", "content": "classify"}]


def _agent(sleeps: list[float]) -> LLMAgentSUT:
    return LLMAgentSUT(sleep_fn=sleeps.append)


class TestFallbackChain(unittest.TestCase):
    def test_default_configuration(self) -> None:
        agent = _agent([])
        self.assertEqual(agent.models, MODELS_TO_TRY)
        self.assertEqual(agent.models[0], "gemini-3.8-flash")
        self.assertEqual(agent.max_retries, 4)
        self.assertEqual(agent.base_delay, BASE_DELAY)

    def test_busy_twice_then_answers(self) -> None:
        sleeps: list[float] = []
        agent = _agent(sleeps)
        attempts: list[str] = []

        def fake_once(model: str, messages: list[dict[str, str]]) -> str:
            attempts.append(model)
            if len(attempts) < 3:
                raise _ModelBusyError("HTTP 503")
            return "FINAL: {}"

        agent._call_once = fake_once  # type: ignore[method-assign]
        reply = agent._call_endpoint(MESSAGES)
        self.assertEqual(reply, "FINAL: {}")
        self.assertEqual(attempts, ["gemini-3.8-flash"] * 3)
        self.assertEqual(sleeps, [2.0, 4.0])  # base delay, doubling
        self.assertEqual(agent.last_model_used, "gemini-3.8-flash")

    def test_busy_model_falls_through_to_next(self) -> None:
        sleeps: list[float] = []
        agent = _agent(sleeps)
        attempts: list[str] = []

        def fake_once(model: str, messages: list[dict[str, str]]) -> str:
            attempts.append(model)
            if model == "gemini-3.8-flash":
                raise _ModelBusyError("HTTP 429")
            return "FINAL: {}"

        agent._call_once = fake_once  # type: ignore[method-assign]
        reply = agent._call_endpoint(MESSAGES)
        self.assertEqual(reply, "FINAL: {}")
        self.assertEqual(attempts, ["gemini-3.8-flash"] * 4 + ["gemini-3.6-flash"])
        self.assertEqual(sleeps, [2.0, 4.0, 8.0])
        self.assertEqual(agent.last_model_used, "gemini-3.6-flash")

    def test_unknown_model_falls_through_without_retry(self) -> None:
        sleeps: list[float] = []
        agent = _agent(sleeps)
        attempts: list[str] = []

        def fake_once(model: str, messages: list[dict[str, str]]) -> str:
            attempts.append(model)
            if model == "gemini-3.8-flash":
                raise _ModelNotFoundError("HTTP 404")
            return "FINAL: {}"

        agent._call_once = fake_once  # type: ignore[method-assign]
        agent._call_endpoint(MESSAGES)
        self.assertEqual(attempts, ["gemini-3.8-flash", "gemini-3.6-flash"])
        self.assertEqual(sleeps, [])

    def test_all_models_busy_raises(self) -> None:
        sleeps: list[float] = []
        agent = _agent(sleeps)

        def fake_once(model: str, messages: list[dict[str, str]]) -> str:
            raise _ModelBusyError("HTTP 503")

        agent._call_once = fake_once  # type: ignore[method-assign]
        with self.assertRaises(RuntimeError):
            agent._call_endpoint(MESSAGES)
        # 3 models x (4 tries, 3 waits each)
        self.assertEqual(len(sleeps), 9)


if __name__ == "__main__":
    unittest.main()
