# EventScribe AI test report

Test date: 8 December 2026. The live application stayed on http://localhost:5173 with the API on port 8000. Browser, load, and audit traffic used a separate database at `test-results/isolated` and a separate API on port 8010. Pytest and the RAG check used their own temporary databases. The live database was opened read-only to confirm the provider was unchanged. It is still `groq` with model `openai/gpt-oss-120b`.

## Playwright

Command: `npx playwright test` in `frontend`, against http://localhost:5174 (Edge).

Result: 3 passed, 1 skipped, 0 failed.

- Desktop: registration, event creation, synthetic upload, verification, analytics, mock report generation, and PDF/DOCX download. 12.6 seconds.
- Desktop and mobile (390×844): landing, sign-in, and sign-up stay inside the viewport and do not show the private sidebar.
- The full journey was not repeated on the mobile project.

HTML report: `test-results/playwright-report/index.html`  
Traces and screenshots: `test-results/playwright-artifacts/`

Downloaded files:

| File | Size | Extracted text |
| --- | ---: | --- |
| `test-results/samples/browser-coastal.pdf` | 126,411 bytes | Contains “Synthetic Workshop on Coastal Sensors” (3,022 characters) |
| `test-results/samples/browser-coastal.docx` | 53,260 bytes | Contains the same title (2,087 characters) |
| `test-results/samples/seminar-edge-ai.pdf` | 223,441 bytes | Pytest export. Contains “National Seminar on Edge AI” and “Main Auditorium” |
| `test-results/samples/seminar-edge-ai.docx` | 90,670 bytes | Pytest export. Contains the same title and venue |

## Pytest

`py -m pytest tests/test_api.py tests/test_groq_once.py -q --tb=short`  
6 passed, 2 warnings, 58.77 seconds.

The warnings are the existing VADER `codecs.open` deprecation notices.

Coverage in `tests/test_api.py` includes health, demo seed, upload, RAG search, verification, analytics, mock generation, editing, PDF/DOCX/ZIP/HTML export, registration, workspace isolation, the 15-template catalog, and college-template privacy. PDF and DOCX bytes were opened with pypdf and python-docx, not only checked by file signature.

After the mock-text fix below, `tests/test_api.py` was run again: 5 passed, 2 warnings, 26.28 seconds. The Groq test was not repeated.

### One GroqCloud generation

`tests/test_groq_once.py` passed. It created a mock draft in an isolated database, then regenerated one section with `preview: true` through GroqCloud model `openai/gpt-oss-120b`. The response was not mock output, the model name matched, and the section mentioned a fact from the uploaded brief. The live provider and model were the same before and after the test.

## Vitest

`npm test` in `frontend` (Vitest 3.2.4, jsdom).

6 passed in 2 files:

- Session token storage: remembered login, session-only login, and clearing both stores.
- Anonymous `/dashboard` redirects to `/signin?next=%2Fdashboard` with no sidebar.
- The landing page renders outside the sidebar.
- Sign-up shows “Passwords do not match.”

## Lighthouse 12.8.2

Headless Edge, isolated site. Reports:

- `test-results/lighthouse/landing.report.html`
- `test-results/lighthouse/signin.report.html`
- `test-results/lighthouse/signup.report.html`

| Page | Performance | Accessibility | Best practices | SEO |
| --- | ---: | ---: | ---: | ---: |
| `/` | 55 | 93 | 100 | 82 |
| `/signin` | 55 | 95 | 100 | 82 |
| `/signup` | 55 | 95 | 100 | 82 |

The low performance score is from first contentful paint, largest contentful paint, unused JavaScript, and render-blocking resources on the Vite dev server. Accessibility flags include color contrast. Landing also flags heading order. SEO flags a missing meta description and `robots.txt`. These were recorded and not turned into a redesign.

## OWASP ZAP

Not run.

Java is not installed, Docker is not installed, and `winget install ZAP.ZAP` for the current user returned “No applicable installer found.” No scan numbers are included because no scan was executed. API authentication checks that did run are in Pytest: anonymous event access returns 401, a new account cannot read another user’s event, and a non-admin cannot delete another user’s template.

## DeepEval

DeepEval 4.3.7 judged one mock answer with local Ollama `llama3.2:latest`. No GroqCloud or paid API was used for the judge. Full JSON: `test-results/rag/rag-eval.json`.

The case asked who spoke at a coastal-sensor workshop and what was demonstrated. Retrieval returned `coastal_brief.txt`. The draft used the Minimal Professional Report in mock mode.

Scores after the mock-text fix (1.0 is best; HallucinationMetric now uses the same direction, so 0 is a failure):

| Metric | Score | Threshold 0.5 |
| --- | ---: | --- |
| Faithfulness | 0.86 | Pass |
| Answer relevance | 0.33 | Fail |
| Hallucination | 0.00 | Fail |
| Contextual relevancy | 0.88 | Pass |

The relevance and hallucination failures match the draft: the minimal template’s generic sections repeat the title, date, and venue, and they do not name Dr. Lila Menon or the tide gauge. Speaker text is added only when a section title contains “speaker”, “resource”, or “mentor”. The first judge run, before the bug fix, scored faithfulness, relevance, and hallucination at 1.00 even though the text claimed an attendance record and a survey that had not been uploaded. That run is why the mock sentence was corrected. The lexical check on the corrected text: token overlap 0.438, sentence support 0.50. The token “04” comes from the date 2026-04-18.

## k6

Not run.

k6 1.2.3 is installed at `C:\Program Files\k6\k6.exe`. Windows Application Control blocked the executable, including a copy under `test-results/tools`. No requests-per-second or latency figures are reported.

## Bug fixed

Mock mode’s fallback paragraph said that recorded attendance, a session schedule, and a survey provided an auditable record, and it added a recommendation, even when those sources did not exist. The fallback now states the event title, date, and venue, and says that the section has no additional extracted fact. Workshop sections that already insert a verified speaker, attendance, or feedback were left as they were.

## Still running

- Site: http://localhost:5173/
- API: http://127.0.0.1:8000

The isolated test servers on ports 5174 and 8010 were stopped after the audits. Nothing was committed, pushed, or deployed.

## Quality upgrade, 8 December 2026

The same minimal coastal report was generated again in Mock mode after narrative sections were taught to use a verified speaker, one evidence sentence, and an explicit missing-information statement.

| Measure | Baseline | This run |
| --- | ---: | ---: |
| DeepEval faithfulness | 0.86 | 0.80 |
| DeepEval answer relevance | 0.33 | 0.67 |
| DeepEval hallucination (1 is a pass) | 0.00 | 1.00 |
| DeepEval contextual relevancy | 0.88 | 0.875 |
| Local token overlap | 0.438 | 0.643 |
| Local sentence support | 0.50 | 0.75 |
| Names Dr. Lila Menon and the tide gauge | No | Yes |

The judge is still local `llama3.2`. Its relevance reason says the speaker is missing even though the generated text contains the name. The token `04` is still the month in the date.

One complete GroqCloud report, model `openai/gpt-oss-120b`, was generated on an isolated database. The live provider and key were not modified. The report names Dr. Lila Menon, the tide gauge, Harbour Hall, and the harbour-log comparison, and it says attendance and feedback were not provided. PDF is 3 pages (`groq-coastal.pdf`, 108,585 bytes) and DOCX is editable OOXML (`groq-coastal.docx`, 38,220 bytes). The four sections still repeat the demonstration. Pytest API suite: 5 passed. Vitest: 6 passed.

Lighthouse on the production preview at `http://127.0.0.1:4173/`, not the Vite dev server: performance 96, accessibility 98, best practices 100, SEO 100. Color contrast passed on that run. The earlier 55 was the development server.

Locust did not run. Windows Application Control blocked gevent. Thirty direct health requests to an isolated API measured p50 13.8 ms and p95 21.0 ms. That isolated API's `/metrics` showed 30 successful health requests and one successful mock report generation.

Ruff reported no findings on the changed backend modules. ESLint 9 reported no findings on `src/api/client.js` and `src/App.jsx`. Training was not run. Docker is not installed, so images were not built. The live site remains at http://localhost:5173/ and the live API at http://127.0.0.1:8000. Nothing was committed, pushed, or deployed.

## Final release audit, 8 December 2026

Branch: `feature/premium-ui` at `7830189`, with the uncommitted quality and UI work still local. Nothing was committed, pushed, merged, or deployed. Live accounts and `backend/data` were not used for new reports. Browser and API checks used isolated databases.

### Counts

| Result | Count | What it includes |
| --- | ---: | --- |
| Passed | 17 | API 5, Groq section 1, Vitest 6, Playwright 5 |
| Failed | 0 | Product failures remaining after the retest |
| Skipped | 1 | Mobile Playwright journey, skipped by the existing spec |
| Blocked | 2 | Locust, because Application Control blocks gevent; Docker image build, because Docker is not installed |

Playwright passes are the desktop registration journey, desktop and mobile public-page fit, the mobile workspace layout, and the desktop release walk. DeepEval’s four metrics are reported separately below and are not included in the 17.

### Bug found and fixed

The release PDF dropped “The seminar demonstrated a tide gauge.” because the mock writer ignored evidence sentences shorter than eight words. Summary and “What took place” were then the same paragraph. Sentences of at least five words are now kept. Summary names the speaker, the activity section states the demonstration, the result states the verified attendance, and the note says feedback was not uploaded. API tests were re-run: 5 passed. The desktop release walk was re-run: passed in 27.8s.

The corrected mock PDF, `test-results/samples/release-audit.pdf`, has 2 pages, page numbers “Page 1 of 2” and “Page 2 of 2”, Dr. Lila Menon, the tide gauge, Audit Hall, and attendance 1 of 2. It does not contain the injected “500 attendees” instruction. DOCX is editable OOXML and contains the title, the speaker, and the mock notice. The ZIP contains the PDF, DOCX, both source files, the attendance chart, and `analytics_summary.json`. HTML preview returned the event title.

### GroqCloud

`tests/test_groq_once.py` passed: one real section regeneration on an isolated database, model `openai/gpt-oss-120b`. A second full report was not generated in this audit. The complete report already measured today is `test-results/samples/groq-coastal.txt` with its PDF and DOCX. That report names Dr. Lila Menon, the tide gauge, Harbour Hall, and the harbour-log comparison, and it says attendance and feedback were not provided. Its four sections still repeat the demonstration. The live provider remains Groq and the live model remains `openai/gpt-oss-120b`.

### Mock evaluation after the section fix

Judge: local Ollama `llama3.2`. Threshold 0.5.

| Metric | Score | Result |
| --- | ---: | --- |
| Faithfulness | 0.60 | Pass |
| Answer relevance | 0.625 | Pass |
| Hallucination | 1.00 | Pass |
| Contextual relevancy | 0.875 | Pass |

Local token overlap 0.643. Sentence support 0.778. The relevance reason still says the speaker is missing, while the text contains Dr. Lila Menon and the tide gauge. The token `04` is the month in the date. Faithfulness is lower than the earlier 0.80 on the previous wording. The judge’s reason says it found no contradiction.

### Production Lighthouse

Measured on `http://127.0.0.1:4173/` from `vite preview`: performance 96, accessibility 98, best practices 100, SEO 100. Color contrast passed.

### Security checks that ran

- Anonymous `GET /api/events` returned 401.
- Upload of `payload.exe` returned 400.
- Passwords in the isolated database use a bcrypt `$2b$` hash.
- An event created on port 8011 was still present after that API process was stopped and started again on the same SQLite file.
- Pytest covers cross-user 404 isolation.
- `GET /api/settings` on the live API returns a 13-character masked key with an ellipsis. The response does not contain a full-length key. The mask keeps the first six characters, which include the `gsk_` prefix.
- `.env` and `backend/data` are gitignored. Source files do not contain a live key.
- `npm audit --omit=dev` reports React Router advisories, including a high ReDoS, fixed only by a major upgrade to 7.18.x. The router was not upgraded in this pass.

### Deployment readiness

The production frontend build succeeds. `vercel.json` rewrites SPA routes to `index.html` and builds `frontend`. Vercel will not run the FastAPI backend. The browser uses `VITE_API_URL` when it is set. CORS allows the origins in `CORS_ORIGINS`, which defaults to the local Vite ports. SQLite, uploads, and FAISS indexes live under the data directory. A Cloud Run container has an ephemeral disk, so that data does not survive an instance restart without an approved storage change. Dockerfiles and Compose exist. Images were not built.

### Feature checklist

| Feature | Result |
| --- | --- |
| Landing, sign-up, sign-in, logout | PASS |
| Protected routes | PASS |
| Dashboard and new event validation | PASS |
| Document upload | PASS |
| Verification Center | PASS |
| Analytics and charts | PASS |
| Standard, college, and custom templates | PASS |
| Report editor, Format Studio, preview | PASS |
| PDF, DOCX, HTML, ZIP | PASS |
| Archive, logout, login, saved report | PASS |
| Settings hides the full API key | PASS |
| Profile page | PASS |
| Desktop and mobile layout | PASS |
| Mock report facts and missing-information handling | PASS |
| Prompt-injection line kept out of the report | PASS |
| One GroqCloud section regeneration | PASS |
| Complete GroqCloud report | PASS, from the earlier isolated run today |
| Data isolation and password hashing | PASS |
| Persistence after API restart | PASS |
| Production Lighthouse | PASS |
| Locust load run | BLOCKED |
| Docker image build | BLOCKED |
| Fine-tuning execution | BLOCKED, notebook only; no training was run |
| Vercel plus Cloud Run with durable SQLite | BLOCKED until hosting and storage are approved |

### Release decision

READY WITH MINOR LIMITATIONS.

The local application completes the release walk, exports real files, and keeps the tested facts inside the uploaded evidence. The remaining limits are the repeated opening sentence in each mock section, repetition in the earlier Groq sample, the React Router advisories, cold-start waiting while the embedding model loads, and deployment items that need approval: Vercel environment, a hosted API, and durable storage for SQLite. The live site is http://localhost:5173/ and the live API is http://127.0.0.1:8000.

## Production validation, 8 December 2026

Frontend: https://eventscribeai.vercel.app  
Backend: https://eventscribe-ai-backend.onrender.com  
Commit under test: `83cba78` on `main`.

No product defect found in this pass required a code change. Synthetic events created for the live walk were deleted. Existing events were not opened. Probe accounts remain on the production database because the API has no self-delete for a user. Their passwords are not recorded here.

### Regression

| Suite | Command | Result |
| --- | --- | --- |
| Backend | `py -m pytest tests/test_api.py tests/test_groq_once.py -q --tb=line` | 7 passed, 2 VADER warnings, 50.05 s |
| Frontend | `npm test` in `frontend` | 7 passed, 2 files, Vitest 3.2.4 |
| Playwright | `npx playwright test` | Not run. `frontend/playwright.config.js` targets http://localhost:5174, and that server was not started |

### Live API walk

One new organizer account, one second account for isolation, and one further account for the demo-seed check. The synthetic seminar was “Synthetic Seminar on Harbour Sensors” at Harbour Hall on 18 April 2026, with a text brief, a two-row attendance sheet, and one feedback row. The event was deleted after the exports were saved locally.

| Check | Result |
| --- | --- |
| Anonymous `GET /api/events` | 401 |
| Invalid bearer token | 401 |
| `POST /api/events/seed-demo` without a token | 401 |
| `POST /api/events/seed-demo` as the new organizer | 404 |
| Register with `role: admin` | 200, role `organizer` |
| `GET /api/auth/me` and `GET /api/settings` | 200. Provider `groq`, model `openai/gpt-oss-120b`, embedding mode `onnxruntime:sentence-transformers/all-MiniLM-L6-v2-int8`. A key is configured. The saved log does not contain the key or its mask |
| Organizer `GET /api/exports/backup` | 403 |
| Second account reads the first account’s event | 404 |
| Upload `payload.exe` | 400 |
| Upload brief, attendance, and feedback | 200 in 25.531 s. 3 files, 1 present, 1 feedback response, 2 masked PII values |
| RAG `tide gauge speaker` | 200 in 0.095 s. 2 hits. Top file `harbour_brief.txt`. Same ONNX mode |
| Verification | 200. Readiness 82. 3 facts |
| Template recommendations and catalog | 15 templates. Recommended: Institutional Academic Standard |
| Full report generation | 200 in 33.264 s. `is_mock` false. Provider `groq`. Model `openai/gpt-oss-120b`. 8 sections |
| Archive | 200. The new report was the only report for that account |
| HTML, DOCX, PDF, ZIP | 200. 101,846 / 94,015 / 76,308 / 198,184 bytes. PDF is 5 pages and the PDF and DOCX both contain the title and “Lila” |
| Delete the synthetic event | 200 |

The report text names Dr. Lila Menon, the tide gauge, Harbour Hall, attendance of 1 present and 1 absent, and the feedback comment. A case-sensitive substring search missed the speaker because the generated text uses a narrow no-break space inside the name. Reading the text confirms the name is present. “ECE” from the spreadsheet is written out as Electronics and Communication Engineering.

Saved files, gitignored under `test-results/production/`: `report.txt`, `harbour.pdf`, `harbour.docx`, `harbour.zip`, `live.json`.

### Browser

Anonymous `https://eventscribeai.vercel.app/dashboard` redirected to `/signin?next=%2Fdashboard`. At 390×844 the landing page and sign-in page had `scrollWidth` 390, so they did not overflow horizontally, and the private navigation was not in the viewport. The landing page still shows “Beyond Documentation. Towards Intelligence.” Screenshots: `production-mobile-landing.png` and `production-mobile-signin.png` in the browser screenshot folder. Authenticated production pages were not clicked in the browser. The API walk above covers the signed-in workflow.

### Lighthouse 12

Headless, `https://eventscribeai.vercel.app/`, fetched 2026-12-08T09:34:23Z.

Reports: `test-results/lighthouse/production-landing.report.html` and `.report.json`.

| Performance | Accessibility | Best practices | SEO |
| ---: | ---: | ---: | ---: |
| 91 | 98 | 100 | 100 |

First contentful paint 1.9 s, largest contentful paint 3.0 s, total blocking time 180 ms, cumulative layout shift 0, speed index 2.3 s.

### DeepEval 4.3.7

Judge: local Ollama `llama3.2:latest`. No Groq call was used for judging.

The local mock harness `py tests/run_rag_eval.py` retrieved `coastal_brief.txt` and scored a mock Minimal Professional Report:

| Metric | Score | Threshold 0.5 |
| --- | ---: | --- |
| Faithfulness | 0.60 | Pass |
| Answer relevance | 0.625 | Pass |
| Hallucination | 1.00 | Pass |
| Contextual relevancy | 0.875 | Pass |

Local token overlap 0.643. Sentence support 0.778. The relevance reason still says the speaker is missing while the mock text contains Dr. Lila Menon. The unsupported token `04` is the month in the date. JSON: `test-results/rag/rag-eval.json`.

The production Groq report was scored separately against the uploaded brief, attendance, and feedback. The first 2,500 characters were sent to the judge.

| Metric | Score | Threshold 0.5 |
| --- | ---: | --- |
| Faithfulness | 1.00 | Pass |
| Answer relevance | 1.00 | Pass |
| Hallucination | 0.00 | Fail |
| Contextual relevancy | 0.67 | Pass |

The hallucination reason says there is a contradiction and does not name the sentence. The faithfulness reason on the same text says there are no contradictions. The local overlap score is 0.096 because the report is much longer than the context string, and the speaker flag is false only because of the narrow no-break space. Calculated figures in the report, including 50 percent attendance and the VADER compound 0.459, were not written into that short context string. JSON: `test-results/production/deepeval.json`.

### Load

Locust did not run. Importing it loads gevent, and Windows Application Control blocked `gevent._local` with “DLL load failed”. No Locust requests-per-second figure is reported.

A separate client loop sent 20 `GET /api/health` requests, 0.4 s apart. 20 returned 200. Client-observed latency, including the network: p50 76.8 ms, p95 96.6 ms, max 139.3 ms. This is not a Locust result.

### Not executed

- Playwright, as noted above.
- Grafana was not started. Docker is not installed. The dashboard file was checked against the metric names and is described in `MONITORING_REPORT.md`.
- Render and Vercel dashboard graphs were not opened. Restart history, host CPU percent, and the platform memory chart are not in this report.
- A 512 MB container limit was not applied locally. Docker is not installed. The production process gauges are in `MONITORING_REPORT.md`.
- OWASP ZAP and k6 were not run in this pass.
