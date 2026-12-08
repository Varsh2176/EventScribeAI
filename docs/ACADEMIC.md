# EventScribe AI

EventScribe AI turns an event record and its uploaded documents into an institution-ready report. The report must stay inside the evidence: speakers, counts, outcomes, and activities appear only when a document or a verified field supports them. Missing information is named. The production model is GroqCloud `openai/gpt-oss-120b`. A separate LoRA experiment is prepared and is not connected to the API.

## Objectives

- Generate a category-specific report from verified event data and retrieved document excerpts.
- Keep each user's events, documents, and reports separate.
- Export the same report as HTML, PDF, DOCX, and a workspace ZIP.
- Show where each statement came from, and say when a fact was not supplied.

## Stack

| Piece | Choice | Why it stays |
| --- | --- | --- |
| Interface | React 18 and Vite | The current product UI is already in place. |
| API | FastAPI | Existing routers for auth, events, documents, verification, reports, and export. |
| Database | SQLite | Required local store for users, events, documents, chunks, and reports. |
| Retrieval | FAISS and `sentence-transformers/all-MiniLM-L6-v2` | One index per event, rebuilt from that event's chunks. |
| Production writing | GroqCloud `openai/gpt-oss-120b` | The configured production model. Mock mode remains available for tests. |
| Documents | HTML/CSS, Playwright or Edge, ReportLab fallback, python-docx | PDF and DOCX are produced from the same report model. |

Tailwind CSS was not added. The interface already has its own styles, and a second styling system would restyle the product. LangChain was not added. Retrieval, prompts, and generation already run in the FastAPI services; a second pipeline would duplicate that path.

## Architecture

The browser talks to the Vite development server, which proxies `/api` to FastAPI. FastAPI checks the JWT, reads and writes SQLite, extracts uploaded files, embeds their text, and asks the active provider for each template section. The provider is mock, Ollama, or Groq. College reference uploads are parsed for structure only and are not inserted into an event index.

```mermaid
flowchart LR
  browser[React app] --> api[FastAPI]
  api --> db[(SQLite)]
  api --> files[Uploads and exports]
  api --> faiss[FAISS index per event]
  api --> groq[GroqCloud gpt-oss-120b]
```

## Workflow

1. An organizer signs in. Public pages do not mount the private workspace.
2. The organizer creates an event and uploads documents. Files over 20 MB are rejected. Unsupported types are rejected.
3. The verification screen shows extracted facts. Analytics are calculated from attendance and feedback files when those files exist.
4. The organizer chooses a template. The template supplies section order and formatting. It is not used as a factual source.
5. Each section is retrieved separately, written, and stored with evidence excerpts.
6. The editor can change formatting and regenerate one section. Regeneration receives the current section text so an edit is kept unless the instruction asks for a rewrite.
7. The organizer exports PDF, DOCX, HTML, or ZIP.

## Data

```mermaid
erDiagram
  USERS ||--o{ EVENTS : owns
  EVENTS ||--o{ DOCUMENTS : contains
  DOCUMENTS ||--o{ CHUNKS : splits
  EVENTS ||--o{ REPORTS : generates
  TEMPLATES ||--o{ REPORTS : formats
  USERS {
    string id
    string email
    string role
  }
  EVENTS {
    string id
    string owner_user_id
    string title
    string category
  }
  DOCUMENTS {
    string id
    string event_id
    string filename
  }
  CHUNKS {
    string id
    string document_id
    string text
  }
  REPORTS {
    string id
    string event_id
    string template_id
    int is_mock
  }
```

`owner_id` and `details_json` remain on the live database. Access checks use `owner_user_id`. An organizer receives 404 for another user's event. Built-in templates are a shared catalog.

## RAG

Text is chunked at about 750 characters with a 120-character overlap. Each event has its own FAISS inner-product index. Search uses the section title plus the section query, and adds speaker or outcome terms for narrative and closing sections. Category weights prefer a speaker document for a speaker section and reduce attendance text there. A chunk must clear the existing score threshold. Duplicate chunks are dropped.

Retrieved text is untrusted data. Lines that try to replace the application instructions are removed before they reach the model. The system prompt tells the model to cite `[1]`, `[2]`, and so on, to copy a speaker name when the evidence contains one, and to say when a record is absent. Reference templates never enter the event index.

## Report quality

Mock mode now writes a narrative section from the verified speaker and one activity sentence taken from the evidence. A result section uses a documented outcome or the registered and attended counts when those facts exist. A section without those facts says which of the resource person, attendance sheet, and feedback responses are missing. It no longer claims that a schedule or a survey exists when the upload did not contain them.

The production sample is `test-results/samples/groq-coastal.txt`, with `groq-coastal.pdf` (3 pages) and `groq-coastal.docx`. The isolated report names Dr. Lila Menon, the tide gauge, Harbour Hall, and the harbour-log comparison. It states that the documents do not provide attendance counts or feedback. The same demonstration is still repeated across the four short sections. A later prompt sentence tells a result or closing section not to retell the speaker biography; that sentence was added after this sample and was not given another Groq generation.

## Fine-tuning and MLflow

The experiment is in `notebooks/finetune_report_lora.ipynb`. The dataset is `notebooks/data/train.jsonl` (8), `val.jsonl` (3), and `test.jsonl` (3). The examples are disjoint. They cover evidence-grounded sections, missing information, preserved edits, and documents that try to change the instructions.

The notebook targets `Qwen/Qwen2.5-0.5B-Instruct` with PEFT LoRA (`r=8`) and logs parameters, train loss, eval loss, and the adapter through MLflow. `RUN_TRAINING` is false. Training was not executed on this machine, no model was downloaded, and no loss or accuracy number is claimed. The adapter is not loaded by the API. To run it, open the notebook in Google Colab with a GPU, install `torch`, `transformers`, `peft`, `datasets`, and `mlflow`, set `RUN_TRAINING = True`, and read the metrics from the MLflow run that Colab creates.

## API

Interactive documentation is FastAPI Swagger UI at `/docs`. A minimal Postman collection is `testing/postman/EventScribe.postman_collection.json` with health, login, and event list requests. The collection does not contain an API key.

## Tests and evaluation

Measured on 8 December 2026.

| Check | Result |
| --- | --- |
| Pytest `tests/test_api.py` | 5 passed |
| Pytest `tests/test_groq_report.py` | 1 passed, one full Groq report on an isolated database |
| Vitest | 6 passed |
| ESLint 9 | `src/api/client.js` and `src/App.jsx`, no findings |
| Ruff | changed backend modules, no findings |
| Production Lighthouse, `vite preview` | Performance 96, accessibility 98, best practices 100, SEO 100 |
| Mock DeepEval, local `llama3.2` | Faithfulness 0.80, answer relevance 0.67, hallucination 1.00, contextual relevancy 0.875 |

The earlier Lighthouse performance score of 55 was measured on the Vite development server. The production preview is the comparable measurement after unused font families were removed and a meta description and `robots.txt` were added. The DeepEval baseline on the same minimal report was faithfulness 0.86, answer relevance 0.33, hallucination 0.00, and contextual relevancy 0.88. Local token overlap moved from 0.438 to 0.643, and the mock report now names the speaker and the tide gauge. The relevance judge still described the answer as missing the speaker even though the text contains the name. The unsupported token `04` is the month in `2026-04-18`.

Jest was not added. Vitest and React Testing Library already cover the frontend tests, and a second runner would duplicate them. Playwright remains in `frontend/e2e`. Locust is `testing/locustfile.py`. Its run did not start: Windows Application Control blocked gevent's native module. A direct loop of 30 health requests against an isolated API on port 8010 measured p50 13.8 ms and p95 21.0 ms. That loop is not a Locust result.

## Monitoring

`/metrics` exposes Prometheus counters and histograms for request count, latency, and report-generation success. Route labels use the route template. Logs do not include document text or API keys. Sentry starts only when `SENTRY_DSN` is set and `sentry-sdk` is installed.

On the isolated API, after the health loop and one mock report, Prometheus reported `eventscribe_http_requests_total{route="/api/health",status="200"}` 30 and `eventscribe_report_generation_total{result="ok"}` 1. Grafana was not started. Docker is not installed, so the dashboard file was not loaded into a running Grafana. The dashboard is `monitoring/grafana/dashboards/eventscribe.json`, provisioned by `monitoring/grafana/provisioning` and scraped through `monitoring/prometheus.yml`.

## Docker, CI, and deployment

`backend/Dockerfile`, `frontend/Dockerfile`, `frontend/nginx.conf`, and `docker-compose.yml` are in the repository. Compose mounts a named volume at `/app/data` for SQLite, uploads, exports, charts, and FAISS. Prometheus and Grafana are included in the same file. Docker is not installed on this machine, so the images were not built and nothing was pushed to Docker Hub.

When Docker is available:

```bash
docker compose build
docker compose up
```

The site is then at `http://localhost:8080` and the API at `http://localhost:8000`. Publish only after approval:

```bash
docker tag eventscribeai-backend <dockerhub-user>/eventscribe-backend:1.0.0
docker push <dockerhub-user>/eventscribe-backend:1.0.0
```

`.github/workflows/ci.yml` runs the API tests, Vitest, and the frontend build on push and pull request. It does not deploy.

Vercel can host the `frontend` directory with the Vite framework preset and output `dist`. The production API origin has to be set as `VITE_API_URL` before the build. That variable is not set here, and Vercel was not connected.

Google Cloud Run can run the backend image. Its filesystem is ephemeral, so a local SQLite file and the FAISS indexes disappear when the instance stops or moves. The application still uses SQLite. Persistent cloud storage needs an approved choice: a single-instance disk is not a reliable Cloud Run feature, Cloud Storage would require a mounted or synchronized data directory, and a managed database would replace SQLite. No Cloud Run service was created.

## Academic checklist

| Requirement | State | Evidence |
| --- | --- | --- |
| 1. Evidence-grounded academic reports | Tested | Groq sample names the speaker, demonstration, and outcome, and says attendance and feedback are absent. Mock narrative uses the same rule. |
| 2. PDF and editable DOCX | Tested | `groq-coastal.pdf` is a 3-page PDF. `groq-coastal.docx` opens as an OOXML document. Pytest also checks the seminar PDF and DOCX. |
| 3. Auth, storage, verification, analytics, editing | Tested | Existing API suite passed after the generation changes. Public and private routes remain covered by Vitest. |
| 4. Fine-tuning and MLflow | Configured | Notebook, split dataset, and MLflow logging code. Training was not run. No metric is invented. |
| 5. Application and AI evaluation | Tested | Pytest, Vitest, ESLint, Ruff, one Groq report, and DeepEval. Playwright was not re-run in this pass. |
| 6. Docker and GitHub Actions | Configured | Dockerfiles, Compose, and `ci.yml`. Images were not built and the workflow was not executed. |
| 7. Vercel and Cloud Run | Pending | Instructions are above. Neither host was connected. Cloud Run cannot persist SQLite without an approved storage change. |
| 8. Prometheus and Grafana | Tested and configured | `/metrics` returned live series. The Grafana dashboard is provisioned and was not launched. |
| 9. Academic scope without extra platforms | Implemented | No Kubernetes, LangGraph, second vector database, Tailwind, LangChain, or production model change. |
| 10. Documentation and demonstration | Implemented | This file, Swagger UI, the Postman collection, and the sample exports. |

## Demonstration

1. Start the API from `backend` with `py -m uvicorn app.main:app --reload --port 8000`.
2. Start the site from `frontend` with `npm run dev` and open `http://localhost:5173/`.
3. Sign in as `organizer@eventscribe.local` / `demo1234`.
4. Open an event, review verification and analytics, generate a report, and export PDF and DOCX.
5. For a zero-cost generation, set the provider to Mock in Settings before generating.
6. Open `http://127.0.0.1:8000/docs` for the API and `http://127.0.0.1:8000/metrics` after a few requests.
7. The fine-tune stays in Colab. Do not point the production provider at the adapter.
