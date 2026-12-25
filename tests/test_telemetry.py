from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from countersign import telemetry
from countersign.agent.models import Scripted


def test_a_traced_model_answers_the_same_and_reports_its_cost(monkeypatch):
    seen = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(seen))
    monkeypatch.setattr(telemetry, "_tracer", provider.get_tracer("test"))
    plain, traced = Scripted("s", [("submit", {"a": 1})]), telemetry.Traced(Scripted("s", [("submit", {"a": 1})]))
    assert traced.chat([], [], 1) == plain.chat([], [], 1)
    (span,) = seen.get_finished_spans()
    assert span.name == "model" and span.attributes["gen_ai.request.model"] == "s"
    assert "gen_ai.usage.output_tokens" in span.attributes


def test_without_a_collector_nothing_is_sent():
    assert telemetry.OTLP == ""
    with telemetry.tracing("x"), telemetry.span("y"):
        assert telemetry.headers() == {}
