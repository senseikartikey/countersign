"""OpenTelemetry for the Python side. Off unless OTLP is set, for example OTLP=http://127.0.0.1:4318.

Temporal carries the trace from the Java control plane to the workers, so one incident is one trace.
"""

from __future__ import annotations

import contextlib
import os
from collections.abc import Iterator

from opentelemetry import propagate, trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

OTLP = os.environ.get("OTLP", "")
_tracer = trace.get_tracer("countersign")


@contextlib.contextmanager
def tracing(service: str) -> Iterator[None]:
    """Send this process's spans while the block runs, and the last ones before it ends."""
    if not OTLP:
        yield
        return
    provider = TracerProvider(resource=Resource.create({"service.name": service}))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=f"{OTLP}/v1/traces")))
    trace.set_tracer_provider(provider)
    try:
        yield
    finally:
        provider.shutdown()


@contextlib.contextmanager
def span(name: str, **attributes) -> Iterator[trace.Span]:
    with _tracer.start_as_current_span(name, attributes=attributes) as s:
        yield s


def headers() -> dict[str, str]:
    """What an HTTP request must carry for the next service to continue this trace."""
    out: dict[str, str] = {}
    propagate.inject(out)
    return out


class Traced:
    """A model whose every call shows up in the trace. The agent does not know, so it is the same agent that was measured.

    The tools need nothing of the kind: the MCP library reports its own calls.
    """

    def __init__(self, model):
        self._model, self.name, self.context = model, model.name, model.context

    def chat(self, messages, tools, timeout_s):
        with span("model", **{"gen_ai.request.model": self.name}) as s:
            reply = self._model.chat(messages, tools, timeout_s)
            s.set_attribute("gen_ai.usage.input_tokens", reply.prompt_tokens)
            s.set_attribute("gen_ai.usage.output_tokens", reply.output_tokens)
            return reply
