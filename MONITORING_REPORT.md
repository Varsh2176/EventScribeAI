# EventScribe AI monitoring report

Checked 8 December 2026 against the running service at `https://eventscribe-ai-backend.onrender.com` and the frontend at `https://eventscribeai.vercel.app`. The process start time below is the one published by the container. It is not a Render dashboard screenshot.

## Health

`GET /api/health` with `Origin: https://eventscribeai.vercel.app` returned 200 and `{"status":"ok","service":"eventscribe-ai-backend"}`.

Response headers included `Access-Control-Allow-Origin: https://eventscribeai.vercel.app` and `Access-Control-Allow-Credentials: true`. The origin is not `*`.

## What `/metrics` exposes

`GET /metrics` is unauthenticated and returned 200. The body is Prometheus text from `prometheus_client`. It includes the application series in `backend/app/metrics.py` and the default process collector. It does not include document text or API keys.

Application series:

- `eventscribe_http_requests_total{method,route,status}`
- `eventscribe_http_request_seconds` histogram by method and route
- `eventscribe_report_generation_total{result}`
- `eventscribe_report_generation_seconds`

Process series used in this check:

- `process_resident_memory_bytes`
- `process_virtual_memory_bytes`
- `process_cpu_seconds_total`
- `process_start_time_seconds`
- `process_open_fds`

Route labels use the route template, for example `/api/documents/upload/{event_id}`.

## Samples from the running instance

The process start time stayed `1796722043.73`, which is 2026-12-08T09:27:23Z, from the first scrape through the scrape after PDF and ZIP export. This process did not restart during the walk. Restarts before that time are not visible here.

| Moment | Resident | Virtual | Process CPU |
| --- | ---: | ---: | ---: |
| Before the synthetic upload | 144.8 MB | 352.0 MB | 3.4 s |
| During report generation, separate scrape | 312.7 MB | 769.1 MB | 8.35 s |
| After the Groq report | 312.8 MB | 769.2 MB | 8.45 s |
| After HTML, DOCX, PDF, and ZIP | 331.2 MB | 769.2 MB | 8.95 s |

Resident memory is the figure to compare with Render’s 512 MB limit. The highest successful sample was **331.2 MB**. Virtual address space was 769.2 MB at the same time. Virtual size counts mapped address space and is not the resident set. The scrape taken immediately after upload by the walk script did not contain the process gauges. The next successful samples did, and the start time had not changed.

No `eventscribe_http_requests_total` series with a `5xx` status was present after the walk.

Server-side histogram totals at that read:

| Route | Count | Sum | Mean |
| --- | ---: | ---: | ---: |
| `GET /api/health` | 89 | 0.103 s | 1.2 ms |
| `GET /api/settings` | 8 | 1.478 s | 185 ms |
| `POST /api/documents/upload/{event_id}` | 2 | 25.456 s | The successful upload was 25.5 s on the client. The other request was the rejected `.exe` |
| `GET /api/documents/search/{event_id}` | 1 | 0.016 s | 16 ms |
| `POST /api/reports/generate` | 1 | 33.190 s | 33.2 s |
| Report generation timer | 1 | 30.892 s | 30.9 s |
| DOCX export | 1 | 0.624 s | 624 ms |
| PDF export | 1 | 0.701 s | 701 ms |

The health count includes Render’s health checks as well as this session. A separate client loop of 20 health requests, measured from this machine and including the network, was p50 76.8 ms and p95 96.6 ms. Those client times are not the in-process histogram.

Settings returned in 0.316 s on the walk and did not change the embedding mode into a loaded-model error. The mode string was `onnxruntime:sentence-transformers/all-MiniLM-L6-v2-int8` before any document upload. After upload, search still reported that mode, and resident memory was in the 313–331 MB samples above.

## Grafana configuration

These files match the metric names above:

- `monitoring/grafana/dashboards/eventscribe.json`
- `monitoring/grafana/provisioning/datasources/prometheus.yml`
- `monitoring/grafana/provisioning/dashboards/dashboards.yml`
- `monitoring/prometheus.yml`
- `docker-compose.yml` services `prometheus` and `grafana`

The dashboard has four panels: request rate `sum(rate(eventscribe_http_requests_total[1m]))`, error rate for status `5..`, report-generation p95, and API latency p95 by route. It does not graph CPU, resident memory, or restarts.

`monitoring/prometheus.yml` scrapes `backend:8000`. That name exists only on the Compose network. The Grafana datasource URL is `http://prometheus:9090`, which likewise exists only inside Compose. `docker compose up` also starts a second backend. That is a local stack, not a view of the Render process.

Grafana was not launched. Docker is not installed on this machine, so the dashboard JSON was checked and not loaded into a running Grafana.

## Run the dashboard locally without adding memory to Render

Do not add Prometheus or Grafana to the Render service. A local scraper only sends `GET /metrics`. That route does not load the embedding model. Use a 30 second interval so the free instance is not polled aggressively. Each observed metrics response was about 20–45 KB.

Save this as a local file, for example `monitoring/prometheus.public.yml`. It is not part of the Render image unless you copy it into the backend build.

```yaml
global:
  scrape_interval: 30s

scrape_configs:
  - job_name: eventscribe-production
    scheme: https
    metrics_path: /metrics
    static_configs:
      - targets: ["eventscribe-ai-backend.onrender.com"]
```

With Docker installed locally:

```bash
docker run --rm -p 9090:9090 -v ./monitoring/prometheus.public.yml:/etc/prometheus/prometheus.yml:ro prom/prometheus:v2.55.1
docker run --rm -p 3000:3000 -e GF_AUTH_ANONYMOUS_ENABLED=true -e GF_AUTH_ANONYMOUS_ORG_ROLE=Viewer -v ./monitoring/grafana/provisioning:/etc/grafana/provisioning:ro -v ./monitoring/grafana/dashboards:/var/lib/grafana/dashboards:ro grafana/grafana:11.3.1
```

Change the provisioned datasource URL from `http://prometheus:9090` to `http://host.docker.internal:9090` before starting Grafana, because the Compose hostname `prometheus` will not resolve in these separate containers. Open `http://127.0.0.1:3000` and the dashboard uid `eventscribe-api`.

This was not executed here. Docker is not installed.

To see resident memory in Grafana, add a panel with `process_resident_memory_bytes`. That series is already on `/metrics`. The checked-in dashboard does not query it.

## Manual dashboard checks

These are not in `/metrics` and were not read during this validation:

| Item | Where to look |
| --- | --- |
| Render memory graph and whether the platform itself crossed 512 MB | Render service metrics for `eventscribe-ai-backend` |
| Host CPU percent against the 0.1 CPU free allowance | Render service metrics |
| Instance restart list and deploy logs | Render events / logs |
| Disk use and whether the free instance disk is ephemeral | Render disk settings |
| Frontend errors, build, and function logs | Vercel project `eventscribeai` |
| Groq quota and token spend | Groq console, or the masked usage summary inside Settings |

`/metrics` can show that the current process did not restart after its published start time. It cannot list earlier restarts.
