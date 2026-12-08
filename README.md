# EventScribe AI — Intelligent Event Report Generation

**Upload your event documents. Verify the facts. Export a report you can trust.**

EventScribe AI is a full-stack platform that turns an academic or institutional event and its uploaded documents into an evidence-grounded report. Organizers upload circulars, schedules, attendance and feedback files. The system finds the relevant passages with RAG and writes each report section only from that evidence. The organizer verifies the extracted facts, edits the draft, and exports PDF, DOCX, HTML, or a documentation ZIP.

**Live demo:** [eventscribeai.vercel.app](https://eventscribeai.vercel.app)

![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![FAISS](https://img.shields.io/badge/FAISS-RAG-blueviolet)

## Project Details

| | |
| --- | --- |
| Project | EventScribe AI: Intelligent Academic and Institutional Report Generation Using AI and RAG |
| Institution | Prasad V. Potluri Siddhartha Institute of Technology, Vijayawada |
| Live app | https://eventscribeai.vercel.app |
| Live API | https://eventscribe-ai-backend.onrender.com |
| Repository | https://github.com/Varsh2176/EventScribeAI |

### Team Members

| # | Name |
| --- | --- |
| 1 | Parakala Lakshmi Hariti |
| 2 | Nelakuditi Varshini |
| 3 | Pulapa HimaSri |
| 4 | Penugonda VijayaBaby Santhoshini Vaishnavi |

## Links

| | |
| --- | --- |
| Live app | https://eventscribeai.vercel.app |
| API | https://eventscribe-ai-backend.onrender.com |
| Health check | https://eventscribe-ai-backend.onrender.com/api/health |
| API docs | https://eventscribe-ai-backend.onrender.com/docs |
| Test report | [TEST_REPORT.md](TEST_REPORT.md) |
| Monitoring | [MONITORING_REPORT.md](MONITORING_REPORT.md) |
| Academic notes | [docs/ACADEMIC.md](docs/ACADEMIC.md) |

<p>
  <a href="https://eventscribeai.vercel.app">
    <img src="docs/screenshots/qr.png" width="148" alt="QR code for the live app">
  </a>
  <br>
  <sub>Scan to open the live app.</sub>
</p>

## Screenshots

| Landing page | Sign in |
| --- | --- |
| ![Landing page](docs/screenshots/landing.png) | ![Sign in](docs/screenshots/sign-in.png) |
| **Workspace dashboard** | **Report editor** |
| ![Workspace dashboard](docs/screenshots/dashboard.png) | ![Report editor](docs/screenshots/editor.png) |

## Contents

1. [Overview](#overview)
2. [Features](#features)
3. [Tech Stack](#tech-stack)
4. [Pages and Screens](#pages-and-screens)
5. [How It Works](#how-it-works)
6. [Core Concepts](#core-concepts)
7. [Security](#security)
8. [Data Storage](#data-storage)
9. [REST API](#rest-api)
10. [Run Locally](#run-locally)
11. [Demo Accounts](#demo-accounts)
12. [Deployment](#deployment)
13. [Testing](#testing)
14. [Troubleshooting](#troubleshooting)
15. [Project Stages Coverage](#project-stages-coverage)
16. [Folder Structure](#folder-structure)
17. [Known Limitations](#known-limitations)
18. [Future Scope](#future-scope)
19. [Glossary](#glossary)

---

## Overview

### The problem

Every workshop, seminar, internship, and institutional event ends with a formal report. The raw material already exists as circulars, schedules, attendance sheets, feedback forms, and photos, but turning it into a polished document is slow:

- Facts are scattered across many files and formats.
- Reports are rewritten from scratch for every event.
- Each department or college demands its own template.
- A generic AI chatbot writes fluent text, then invents dates, names, and numbers that were never in the source material.

An official institutional record cannot afford invented facts.

### Our solution

> Do not ask an AI to remember the event. Show it the evidence, and make a human confirm the facts.

EventScribe AI treats report writing as an **evidence pipeline**:

| Principle | What it means |
| --- | --- |
| Grounded | Every section is written from passages retrieved from the organizer's own documents. |
| Verified | Extracted facts pass through a Verification Center before they shape the report. |
| Template-driven | The report structure comes from a template. The model fills the sections. |
| Editable | The draft is a starting point. Organizers edit content and formatting before export. |
| Honest | Mock mode is stamped, and known limitations are documented. |

### Who uses it

| User | What they do |
| --- | --- |
| Organizer | Creates events, uploads documents, verifies facts, generates, edits and exports reports |
| Admin | Administrator account used for evaluation in development mode |

### An organizer's journey

1. Signs up or logs in, then creates an event.
2. Uploads the event's documents (circular, schedule, attendance, feedback).
3. Opens the Verification Center and confirms or corrects the extracted facts.
4. Reviews the attendance and feedback analytics.
5. Chooses a template: one of 15 standard templates, an uploaded college template, or a custom one.
6. Generates the report. Each section is written from its own retrieved evidence.
7. Edits the text in the content editor and styles the document in Format Studio.
8. Checks the final preview and exports PDF, DOCX, HTML, or a documentation ZIP.
9. Finds the finished report later in the Report Archive.

## Features

| Feature | Description |
| --- | --- |
| Accounts and sessions | Per-user events, documents, and reports |
| Document upload | Upload event files and extract their text |
| FAISS retrieval | A separate vector index for each event |
| Verification Center | Human confirmation of extracted facts before generation |
| Analytics | Attendance and feedback summarized as charts |
| Templates | 15 standard templates, college-template upload, and custom templates |
| Content editor | Edit the generated text section by section |
| Format Studio | Control layout and style of the final document |
| Final preview | See the report before exporting |
| Export | PDF, DOCX, HTML, and documentation ZIP |
| Report archive | Keep and reopen past reports |
| Model providers | GroqCloud for production, mock mode for offline demos, Ollama as a local option |

## Tech Stack

| Layer | Technology |
| --- | --- |
| Frontend | React 18, Vite, React Router |
| Backend | Python 3.12, FastAPI |
| Database | SQLite |
| Retrieval | FAISS and `sentence-transformers/all-MiniLM-L6-v2` |
| Production model | GroqCloud `openai/gpt-oss-120b` |
| Documents | HTML and CSS, Playwright or Edge for PDF, ReportLab fallback, python-docx |
| Hosting | Vercel (frontend), Render (backend API) |

## Pages and Screens

| Screen | What it shows |
| --- | --- |
| Landing page | Introduction to the product and entry to sign in |
| Sign in | Account login. After login, only a same-origin path is accepted as the return address |
| Workspace dashboard | The organizer's events and reports |
| Event and documents | Event details and uploaded files |
| Verification Center | Facts extracted from the documents, to confirm or correct |
| Analytics | Attendance and feedback charts |
| Template chooser | Standard, college, and custom templates |
| Report editor | Section-wise content editor |
| Format Studio | Layout and style controls |
| Final preview | The report as it will be exported |
| Report archive | Previously generated reports |
| Settings | Provider and key settings |

## How It Works

```
React page  →  FastAPI route  →  SQLite + FAISS  →  Model provider  →  Export engine
```

1. The React app calls the FastAPI backend through `/api`.
2. FastAPI authenticates the user and loads the event.
3. Uploaded files are extracted, split into chunks, embedded, and stored in the event's own FAISS index.
4. For each template section, the backend retrieves the closest chunks and sends them to the active model provider.
5. The model writes that section only, using the retrieved evidence.
6. The draft is saved in SQLite, edited in the browser, and rendered through HTML and CSS.
7. The export engine produces PDF, DOCX, HTML, or a ZIP.

```mermaid
flowchart LR
    A[Create event] --> B[Upload documents]
    B --> C[Extract and index]
    C --> D[Verify facts]
    D --> E[Choose template]
    E --> F[Generate sections]
    F --> G[Edit and format]
    G --> H[Export]
```

### Architecture

```mermaid
flowchart LR
    U[Organizer] --> FE[React and Vite]
    FE -->|REST /api| BE[FastAPI]
    BE --> DB[(SQLite)]
    BE --> EX[Extraction]
    EX --> EMB[MiniLM embeddings]
    EMB --> IDX[(FAISS index per event)]
    IDX --> RAG[Retrieval]
    RAG --> LLM{Provider}
    LLM --> G[GroqCloud]
    LLM --> M[Mock]
    LLM --> O[Ollama]
    BE --> EXP[PDF, DOCX, HTML, ZIP]
```

The browser talks only to FastAPI. API keys stay on the backend.

## Core Concepts

### Retrieval-Augmented Generation (RAG)

A language model knows nothing about a specific event, and when it lacks facts it can invent believable ones. This failure is called **hallucination**. RAG adds two steps around the model:

1. **Retrieve** the passages most relevant to the section being written.
2. **Generate** that section from those passages.

The model summarizes evidence placed in front of it instead of recalling an event it never saw.

### From documents to searchable evidence

| Step | What happens |
| --- | --- |
| Extraction | Text is pulled out of the uploaded files. |
| Chunking | The text is split into small passages. |
| Embedding | Each chunk becomes a vector that represents its meaning (`all-MiniLM-L6-v2`). |
| Indexing | The vectors are stored in a FAISS index. |
| Search | The section's query is embedded and the nearest chunks are returned. |

Search works by meaning, not exact words. A section on "participant satisfaction" can find a passage saying "attendees rated the sessions highly".

### Per-event index

Each event has its own FAISS index, so one event's documents never enter another event's report.

### Section-by-section generation

The report is written one template section at a time. Each section gets its own retrieval, so the context stays focused, and a weak section can be regenerated alone.

### Structure and content are separate

College reference templates supply **structure only**. They are not added to an event index, so sample text from a template cannot enter the event's facts.

### Human verification

Automatic extraction is fast but imperfect. The Verification Center sits between extraction and generation, so a wrong date or name is corrected before it is written into the report.

### Pluggable model providers

| Provider | Role |
| --- | --- |
| GroqCloud `openai/gpt-oss-120b` | Production writer |
| Mock mode | Stamped draft with no API key, for demos and offline tests |
| Ollama | Local alternative |

### Why this design

| Decision | Reason | Trade-off |
| --- | --- | --- |
| RAG instead of fine-tuning | Each event has new facts, and RAG reads them at request time | Quality depends on retrieval quality |
| FAISS and local embeddings | Free, fast, and no per-call cost | Indexes are files that need durable storage |
| Section-wise prompts | Focused context and easy regeneration | More model calls |
| Human verification | Catches extraction errors early | One extra manual step |
| SQLite | No setup, enough for this scale | Needs a persistent disk in the cloud |
| Separate frontend and API | Each deploys on its own | Two services to configure |

## Security

- API keys such as `GROQ_API_KEY` stay on the backend and are never sent to the browser.
- `JWT_SECRET` must be a unique value of at least 32 characters for any shared deployment. The development default is only for a local machine.
- Secrets live in environment variables or the host secret store. Only `.env.example` is committed.
- With `EVENTSCRIBE_ENV=production`, demo accounts and the sample event are disabled.
- Sign-in accepts only a same-origin path after login and rejects protocol-relative URLs and backslashes.
- `CORS_ORIGINS` lists the exact frontend origins allowed to call the API.
- Events, documents, and reports belong to the user who created them.

## Data Storage

| Where | What is stored |
| --- | --- |
| SQLite | Users, events, chunks, and reports |
| FAISS indexes | One vector index per event |
| Files under `DATA_DIR` | Uploaded documents, generated reports, and charts |

SQLite, uploads, reports, charts, and FAISS indexes are plain files under `DATA_DIR`. On Render they must live on the mounted disk at `/var/data`. An ephemeral disk loses them when the instance stops.

## REST API

All routes start with `/api`. The full, interactive list of routes, request bodies, and responses is generated by FastAPI at:

**https://eventscribe-ai-backend.onrender.com/docs**

| Method | URL | What it does |
| --- | --- | --- |
| GET | `/api/health` | Returns `{"status":"ok","service":"eventscribe-ai-backend"}` |
| GET | `/docs` | Interactive API documentation |

## Run Locally

You need Python 3.12 and Node.js 20.

**1. Clone**

```bash
git clone https://github.com/Varsh2176/EventScribeAI.git
cd EventScribeAI
```

**2. Environment file (optional)**

```powershell
Copy-Item .env.example .env
```

Mock mode needs no API key, so you can try the full pipeline without any setup.

**3. Backend**

```bash
cd backend
py -m pip install -r requirements.txt
py -m uvicorn app.main:app --reload --port 8000
```

**4. Frontend (in a second terminal)**

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The API runs at http://127.0.0.1:8000. In development, Vite forwards `/api` requests to the backend, so `VITE_API_URL` can stay empty.

### Environment variables

| Name | Example | Purpose |
| --- | --- | --- |
| `LLM_PROVIDER` | `groq` | Provider: `groq`, `ollama`, or mock |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | Production model |
| `GROQ_API_KEY` | from the host secret store | GroqCloud key |
| `EVENTSCRIBE_ENV` | `development` or `production` | Production disables demo accounts and the sample event |
| `JWT_SECRET` | a unique 32+ character secret | Signs session tokens |
| `CORS_ORIGINS` | `https://your-project.vercel.app` | Allowed frontend origins, separated by commas |
| `DATA_DIR` | `/var/data` | Where SQLite, uploads, reports, charts, and FAISS indexes live |
| `SQLITE_PATH` | `/var/data/eventscribe.db` | SQLite file path |
| `EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | Local embedding model |
| `VITE_API_URL` | `https://your-api.example.com` | Public API origin for a production frontend build, with no trailing slash |

## Demo Accounts

Created only when `EVENTSCRIBE_ENV=development`.

| Account | Email | Password | Can do |
| --- | --- | --- | --- |
| Organizer | `organizer@eventscribe.local` | `demo1234` | Create events, upload, verify, generate, export |
| Admin | `admin@eventscribe.local` | `admin1234` | Administrator access |

These are demo credentials for local evaluation only. They do not exist in production.

## Deployment

The frontend and the API are **separate services**. Vercel serves the React app, and the FastAPI backend needs its own host. A Vercel deploy alone cannot generate reports.

### Step 1: Deploy the backend on Render

`render.yaml` describes a Docker web service. Create a Blueprint from this repository, or a Web Service with these settings:

| Setting | Value |
| --- | --- |
| Runtime | Docker |
| Dockerfile path | `backend/Dockerfile` |
| Docker context | `backend` |
| Health check path | `/api/health` |
| Disk mount | `/var/data` |
| Plan | A persistent disk is not available on the free plan |

Set these environment variables in Render. Do not commit the values.

| Name | Value |
| --- | --- |
| `LLM_PROVIDER` | `groq` |
| `GROQ_MODEL` | `openai/gpt-oss-120b` |
| `GROQ_API_KEY` | Your GroqCloud key |
| `EVENTSCRIBE_ENV` | `production` |
| `JWT_SECRET` | A unique secret of at least 32 characters |
| `CORS_ORIGINS` | The exact Vercel origin |
| `DATA_DIR` | `/var/data` |
| `SQLITE_PATH` | `/var/data/eventscribe.db` |
| `EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` |

Open `/api/health` on the Render URL and check that it returns `{"status":"ok"}`.

### Step 2: Deploy the frontend on Vercel

Import the repository and use these settings:

| Setting | Value |
| --- | --- |
| Root directory | Repository root |
| Framework | Vite |
| Install command | `npm install --prefix frontend` |
| Build command | `npm run build --prefix frontend` |
| Output directory | `frontend/dist` |

`vercel.json` already sets the commands and the rewrite that sends direct URLs such as `/dashboard` to `index.html`.

Add this environment variable **before the build**:

| Name | Value |
| --- | --- |
| `VITE_API_URL` | The public Render URL, with no trailing slash |

### Step 3: Test the live site

- [ ] The landing page opens.
- [ ] Register or sign in.
- [ ] Create an event and upload a file from `sample_documents/`.
- [ ] Verify the facts and generate a report.
- [ ] Export a PDF.
- [ ] Refresh the browser on `/dashboard` and check the page still loads.

After changing an environment variable, redeploy, because new values apply only to new builds.

## Testing

From `backend`:

```bash
py -m pytest tests/test_api.py -q --tb=line
```

From `frontend`:

```bash
npm test
npm run build
```

**Release audit on 8 December 2026**, measured on the Vite production preview:

| Check | Result |
| --- | --- |
| Automated tests | 17 passed, 0 failed, 1 skipped, 2 blocked |
| Lighthouse performance | 96 |
| Lighthouse accessibility | 98 |
| Lighthouse best practices | 100 |
| Lighthouse SEO | 100 |

The skipped test is the mobile Playwright journey. Locust and the Docker image build were not run in that audit. Details are in [TEST_REPORT.md](TEST_REPORT.md) and [MONITORING_REPORT.md](MONITORING_REPORT.md).

## Troubleshooting

| Problem | Likely cause and fix |
| --- | --- |
| Report generation fails on the live site | The frontend was built with an empty `VITE_API_URL`, so it calls `/api` on the Vercel domain where FastAPI is not running. Set `VITE_API_URL` and redeploy |
| Browser shows a CORS error | `CORS_ORIGINS` does not match the exact Vercel origin. Fix it in Render and redeploy |
| Events or reports disappear after a restart | The backend runs on an ephemeral disk. Mount a persistent disk at `/var/data` and set `DATA_DIR` and `SQLITE_PATH` to it |
| First request is slow | The backend host may be waking up, or the embedding model is loading. Open `/api/health` first |
| Users are signed out after a deploy | `JWT_SECRET` was changed. Sign in again |
| Demo login does not work in production | Demo accounts exist only when `EVENTSCRIBE_ENV=development` |
| A scanned PDF gives no content | Files without a text layer are not read, and there is no OCR step. Upload a text-based PDF |
| Reports look generic | Mock mode is active. Set `LLM_PROVIDER=groq` and add `GROQ_API_KEY` |

## Project Stages Coverage

The project follows eight stages. Each one maps to a part of the repository.

| Stage | Where in this project |
| --- | --- |
| 1. Project planning | `docs/ACADEMIC.md`, `PROGRESS.md` |
| 2. Backend development | `backend/` (FastAPI, SQLite) |
| 3. AI model integration | Providers in `backend/`: GroqCloud, mock mode, Ollama |
| 4. RAG implementation | Extraction, chunking, MiniLM embeddings, per-event FAISS index |
| 5. Backend testing | `backend/tests/`, `TEST_REPORT.md` |
| 6. Frontend development | `frontend/` (React, Vite) |
| 7. Integration testing | `TEST_REPORT.md`, `testing/`, `monitoring/` |
| 8. Deployment | `render.yaml`, `vercel.json`, `docker-compose.yml`, `.github/workflows/` |

## Folder Structure

```text
EventScribeAI/
├── backend/             FastAPI app, retrieval, providers, export
├── frontend/            React and Vite interface
├── docs/                Academic notes and screenshots
├── notebooks/           LoRA experiment, not used by the API
├── sample_documents/    Example uploads
├── testing/             Load-test assets
├── monitoring/          Prometheus and Grafana files
├── .github/workflows/   CI
├── docker-compose.yml
├── render.yaml          Render Blueprint (backend)
├── vercel.json          Vercel config (frontend)
├── PROGRESS.md
├── TEST_REPORT.md
└── MONITORING_REPORT.md
```

## Known Limitations

- Scanned PDFs without a text layer are not read. There is no OCR step.
- Mock sections still open with the recorded title, date, and venue. The measured Groq sample repeated a demonstration across short sections.
- The LoRA notebook has not been trained, and its adapter is not connected to the API.
- React Router 6 has advisories fixed in 7.x. This app does not use server-side rendering. The package was not upgraded.
- A host with an ephemeral disk is not durable storage for this SQLite application.
- Locust and the Docker image build were not executed in the release audit.

## Future Scope

- OCR support for scanned PDFs
- Train the LoRA adapter and connect it to the API
- Upgrade React Router to v7
- Move from SQLite to a server database for durable, multi-instance storage
- Run the load tests and the Docker image build in CI
- Mobile end-to-end test coverage

## Glossary

| Term | Meaning |
| --- | --- |
| LLM | Large language model that generates text by predicting the next word |
| Hallucination | Fluent text that states facts not supported by any source |
| RAG | Retrieval-Augmented Generation: retrieve evidence first, then generate from it |
| Chunk | A small passage cut from a document, the unit that is searched |
| Embedding | A vector of numbers that represents the meaning of a text |
| FAISS | An open-source library for fast similarity search over vectors |
| Grounding | Tying generated text to retrieved source evidence |
| Human-in-the-loop | A person reviews or corrects the output between automated steps |
| Mock mode | Offline draft generation with no API call, clearly stamped |
| Provider | The model backend that writes text: GroqCloud, Ollama, or mock |

---

*EventScribe AI: built so that every sentence in a report can be traced back to evidence.*
