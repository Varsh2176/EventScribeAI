"""Request and report-generation metrics. Labels stay low-cardinality and contain no document text."""
import time

from prometheus_client import Counter, Histogram, generate_latest

HTTP_REQUESTS = Counter(
    "eventscribe_http_requests_total",
    "HTTP requests handled by the API",
    ["method", "route", "status"],
)
HTTP_LATENCY = Histogram(
    "eventscribe_http_request_seconds",
    "API request latency in seconds",
    ["method", "route"],
)
REPORT_GENERATION = Counter(
    "eventscribe_report_generation_total",
    "Report generation attempts",
    ["result"],
)
REPORT_LATENCY = Histogram(
    "eventscribe_report_generation_seconds",
    "Time spent generating a full report",
)


def observe_request(method: str, route: str, status: int, elapsed: float) -> None:
    HTTP_REQUESTS.labels(method=method, route=route, status=str(status)).inc()
    HTTP_LATENCY.labels(method=method, route=route).observe(elapsed)


def render_metrics() -> bytes:
    return generate_latest()


class GenerationTimer:
    def __enter__(self):
        self.started = time.perf_counter()
        return self

    def __exit__(self, exc_type, exc, tb):
        REPORT_LATENCY.observe(time.perf_counter() - self.started)
        REPORT_GENERATION.labels(result="error" if exc_type else "ok").inc()
        return False
