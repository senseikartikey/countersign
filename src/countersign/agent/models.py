"""Models the loop can drive. A model takes the conversation and the tools, and returns one reply."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Protocol

import requests


class ModelError(RuntimeError):
    """The model could not be reached or returned something unusable. Never counted as a wrong answer."""


@dataclass(frozen=True)
class ToolCall:
    name: str
    arguments: dict


@dataclass(frozen=True)
class Reply:
    message: dict  # added to the conversation as is, reasoning included
    calls: list[ToolCall] = field(default_factory=list)
    prompt_tokens: int = 0
    output_tokens: int = 0


class Model(Protocol):
    name: str
    context: int

    def chat(self, messages: list[dict], tools: list[dict], timeout_s: float) -> Reply: ...


class Ollama:
    """A local open-weight model. Uses Ollama's own API because the context size can be set there."""

    def __init__(self, name: str, *, context: int = 32_768, seed: int = 0, temperature: float = 0.3,
                 url: str = "http://127.0.0.1:11434"):  # fmt: skip
        if "cloud" in name:
            raise ValueError("cloud models are not free and would send data off this machine")
        self.name, self.context, self._url = name, context, url
        self._options = {"num_ctx": context, "seed": seed, "temperature": temperature, "num_predict": 6_000}

    def chat(self, messages, tools, timeout_s):
        body = {"model": self.name, "messages": messages, "tools": tools, "stream": False, "options": self._options}
        try:
            r = requests.post(f"{self._url}/api/chat", json=body, timeout=timeout_s)
        except requests.Timeout:
            raise TimeoutError from None
        except requests.RequestException as e:
            raise ModelError(str(e)) from None
        if not r.ok:
            raise ModelError(f"{r.status_code} {r.text[:500]}")
        data = r.json()
        message = data["message"]
        calls = [ToolCall(c["function"]["name"], c["function"].get("arguments") or {})
                 for c in message.get("tool_calls") or []]  # fmt: skip
        return Reply(message, calls, data.get("prompt_eval_count", 0), data.get("eval_count", 0))


class Scripted:
    """Plays a fixed list of steps. Free and repeatable, for tests and benchmark checks.

    A step is (tool, arguments), or a plain string for a reply that calls no tool.
    """

    context = 1_000_000

    def __init__(self, name: str, steps: list[tuple[str, dict] | str] | Callable[[], list]):
        self.name = name
        self._steps = iter(steps() if callable(steps) else steps)

    def chat(self, messages, tools, timeout_s):
        step = next(self._steps, "I have nothing more to do.")
        if isinstance(step, str):
            return Reply({"role": "assistant", "content": step})
        name, arguments = step
        call = {"function": {"name": name, "arguments": arguments}}
        return Reply({"role": "assistant", "content": "", "tool_calls": [call]}, [ToolCall(name, arguments)])
