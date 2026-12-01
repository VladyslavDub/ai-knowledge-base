<div align="center">

# 🧠 AI Knowledge Base & Support Assistant

**Ask your company documents a question and get an answer with links to the exact source.**

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-6.1-092E20?logo=django&logoColor=white)
![DRF](https://img.shields.io/badge/DRF-3.18-A30000?logo=django&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17%20%2B%20pgvector-4169E1?logo=postgresql&logoColor=white)
![Celery](https://img.shields.io/badge/Celery-5.7%20%2B%20Redis-37814A?logo=celery&logoColor=white)
![React](https://img.shields.io/badge/React-19%20%2B%20TypeScript-61DAFB?logo=react&logoColor=black)
![Vite](https://img.shields.io/badge/Vite-8-646CFF?logo=vite&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-compose-2496ED?logo=docker&logoColor=white)
![Tests](https://img.shields.io/badge/tests-129%20backend%20%2B%2024%20frontend-22744A)

![Answer with sources](docs/screenshots/03-answer-with-sources.png)

</div>

---

## 📌 The problem

Employees and customers waste time searching through PDFs, manuals and internal docs.
A generic chatbot can make answers up, so it can't be trusted with company knowledge.

**This app uses RAG (Retrieval-Augmented Generation):** it first finds the relevant passages in the
workspace's own documents, then lets the language model answer **only from them**, with
citations to the document and page. If the documents don't contain the answer, it says so.

## 🔑 Demo

| | |
|---|---|
| **Live demo** | **[knowledge-hub-rj34.onrender.com](https://knowledge-hub-rj34.onrender.com)** (free hosting: the first request after a pause takes about a minute) |
| **Email** | `demo@example.com` |
| **Password** | `knowledge-hub-demo` |

The demo account is a member of two sample workspaces: **Acme Support** (customer handbook, return policy,
support playbook) and **People & Onboarding** (employee handbook). Try:

- *How much does express shipping cost?*
- *My phone fell into water, will the warranty cover it?*
- *Скільки днів є, щоб повернути товар?* (questions in other languages work too)
- *Do you sell gift cards?* (not in the documents: the assistant says so instead of guessing)

## ✨ Features

| | Feature |
|---|---|
| 🔐 | Registration, token login, current user |
| 🏢 | Workspaces with owner and members; strict data isolation |
| 📄 | PDF / TXT upload with content-based validation, page-by-page text extraction |
| ⚙️ | Background processing with live status in the UI: `Queued → Processing → Ready / Failed` |
| 🧩 | Page-aware chunking, embeddings, semantic search in pgvector (HNSW) |
| 💬 | Private chats with history; answers cite the exact document and page |
| 🖍 | Clickable citation markers that open the quoted fragment |
| 🙅 | Honest "Not found in your documents" instead of made-up answers |
| 👍 | Answer feedback (helpful / not helpful + comment) |
| 🔌 | Provider-agnostic AI layer (Gemini / OpenAI / Claude), chosen by env |
| 🧪 | Quality evaluation on a set of known questions (`manage.py evaluate`) |
| 📱 | Responsive React + TypeScript interface, from phone to wide desktop |

## 🖼 Screenshots

| | |
|---|---|
| ![Sign in](docs/screenshots/01-sign-in.png) | ![Workspaces](docs/screenshots/02-workspaces.png) |
| **Sign in** | **Workspaces** |
| ![Source fragment](docs/screenshots/04-source-fragment.png) | ![Not found](docs/screenshots/05-not-found.png) |
| **A citation opens the exact fragment and page** | **Off-topic question: an honest decline** |

<p align="center"><img src="docs/screenshots/06-mobile.png" width="300" alt="Mobile layout"></p>

Screenshots are generated from the running app by `npm run screenshots` (Playwright).

## 🖥 The interface

- **Workspaces:** a list of your workspaces, a switcher in the header and a dialog to create a new one.
- **Documents panel:** drag-and-drop upload of PDF/TXT (checked in the browser before upload and again on
  the server), statuses that refresh on their own while a file is processed, the reason a file failed,
  "Process again" and delete with confirmation (for the uploader and the workspace owner).
- **Chat:** conversation history, answers with highlighted citation markers. A click on a marker opens the exact
  fragment with the document title, page and similarity score. Answers the documents don't support are shown as
  "Not found in your documents", without sources.
- **Feedback:** 👍 / 👎 on every answer, with an optional comment.
- **Errors:** if the AI provider is down or rate-limited (`503`), the chat says so and keeps the question for a retry.
  Every screen has loading, empty and error states.

## 🏗 Architecture

```mermaid
flowchart LR
    U[User] -->|React app| API[Django REST API]
    API --> AUTH[Auth & workspaces]
    API --> RAG[Retrieval + answer]
    API -->|upload| FS[(File storage)]
    API -->|queue job| R[(Redis)]
    R --> ING[Celery worker<br/>extract → chunk → embed]
    FS --> ING
    ING --> EMB[[EmbeddingProvider]]
    RAG --> EMB
    RAG --> LLM[[LLMProvider]]
    AUTH --> DB[(PostgreSQL<br/>+ pgvector)]
    ING --> DB
    RAG --> DB
    EMB -.-> G[Gemini / OpenAI]
    LLM -.-> P[Gemini / OpenAI / Claude]
```

One Docker image serves everything: a Node stage builds the React app, Django serves it through WhiteNoise
and returns `index.html` for every non-API URL, so links like `/w/2/c/5` survive a reload.

**Switching AI provider needs no code changes:** set `LLM_PROVIDER` / `EMBEDDING_PROVIDER`
and the matching API key in `.env`. The free demo uses the Google Gemini free tier.
Changing the embedding provider, model or dimensions requires re-indexing documents.

**Two ways to process documents:** `DOCUMENT_PROCESSING=celery` (default, Redis + Celery worker, as in
`docker compose`) or `thread` (a background thread of the web process) for free hosting without a worker.
The upload request returns at once in both modes.

### How a document becomes searchable

| Step | What happens |
|---|---|
| 1. Upload | The file is validated by content and stored privately; the request returns immediately |
| 2. Extract | The worker reads the text page by page (`pypdf`) |
| 3. Chunk | Each page is split into ~1000-character chunks with 150 characters of overlap, on sentence boundaries. A chunk never spans two pages, so every citation points to one exact page |
| 4. Embed | Chunks are embedded in batches (`gemini-embedding-001`, 768 dims, normalized); rate limits are retried with backoff |
| 5. Store | Vectors go to PostgreSQL (`pgvector`, HNSW cosine index) together with the page number |
| 6. Search | The question is embedded and the nearest chunks are returned, filtered to the user's workspace |

Every chunk stores which embedding setup produced it (`provider:model:dimensions`), so vectors
from different models are never mixed. After switching provider, run
`docker compose run --rm web python manage.py reindex`.

### How a question is answered

```mermaid
flowchart TD
    Q[Question] --> S[Vector search in the user's workspace<br/>+ previous question for follow-ups]
    S --> T{Best match ≥ SEARCH_MIN_SCORE?}
    T -- no --> NF["Not enough information<br/>(no LLM call)"]
    T -- yes --> P["Prompt: rules + numbered sources<br/>as untrusted data"]
    P --> L[LLM]
    L --> V{Valid citations?<br/>NOT_FOUND?}
    V -- "no citation / NOT_FOUND" --> NF
    V -- yes --> A[Answer with citations<br/>document · page · fragment]
```

**Two layers keep answers honest.** First, a similarity threshold: if no fragment is close
enough to the question, the app says it doesn't know without asking the model. Second, the
model must cite a numbered source for every fact and reply `NOT_FOUND` when the sources don't
cover the question. Citation numbers that don't match a real source are removed, and an
answer with no valid citation is never shown as fact.

**Prompt injection:** document text is escaped and wrapped in `<source>` tags as data, and the
system rules tell the model to ignore instructions inside sources. A file can't close the tag,
fake a new source or change the rules.

### Data model

```mermaid
erDiagram
    USER ||--o{ MEMBERSHIP : has
    WORKSPACE ||--o{ MEMBERSHIP : has
    USER ||--o{ WORKSPACE : owns
    WORKSPACE ||--o{ DOCUMENT : contains
    USER ||--o{ DOCUMENT : uploads
    DOCUMENT ||--o{ DOCUMENT_PAGE : "split into"
    DOCUMENT ||--o{ DOCUMENT_CHUNK : "indexed as"
    WORKSPACE ||--o{ CONVERSATION : contains
    USER ||--o{ CONVERSATION : "owns (private)"
    CONVERSATION ||--o{ MESSAGE : has
    MESSAGE ||--o{ CITATION : cites
    DOCUMENT_CHUNK |o--o{ CITATION : "quoted in"
    MESSAGE ||--o| FEEDBACK : rated

    USER { string email "unique, login" }
    WORKSPACE { string name string description }
    MEMBERSHIP { string role "owner | member" }
    DOCUMENT { string title string file_type string status text error int page_count }
    DOCUMENT_PAGE { int page_number text text }
    DOCUMENT_CHUNK { int page_number text text vector embedding string embedding_model }
    CONVERSATION { string title }
    MESSAGE { string role text content bool not_found string model }
    CITATION { int number string document_title int page_number text text float score }
    FEEDBACK { string rating "up | down" text comment }
```

A citation keeps a snapshot of the quoted text, title and page, so old answers stay readable after a
document is deleted. `DOCUMENT_CHUNK` also stores the workspace id, so vector search filters by
workspace without a join.

**Measured quality** (`manage.py evaluate`, real Gemini, demo documents): **13/13**. All 9
answerable questions (including one in Ukrainian) cited the right page, and all 4 off-topic questions
were declined. "Who is the CEO of Acme?" passes the similarity threshold because of the word "Acme"
(0.67), and the model's `NOT_FOUND` check catches it. (That case was re-run separately after the
free-tier daily quota ran out during the first run.)

## 🧰 Tech stack

| Layer | Technology | Why |
|---|---|---|
| Backend | Django 6 + Django REST Framework | Mature auth, admin and ORM; clean REST API |
| Database | PostgreSQL 17 + pgvector | Relational data and vector search in one database |
| Background jobs | Celery + Redis, or a background thread | Large files never block the upload request |
| Text extraction | pypdf | Pure Python, keeps page numbers for citations |
| Vector search | pgvector HNSW (cosine) + iterative scan | Fast nearest-neighbour search that still respects the workspace filter |
| AI | Provider adapters: `gemini-3.5-flash` + `gemini-embedding-001` by default | No vendor lock-in; free tier for the demo |
| Auth | DRF Token + session (browsable API) | Simple and safe for a SPA |
| Frontend | React 19, TypeScript, Vite, React Router, TanStack Query | Typed API layer, cached requests, automatic status polling |
| Tests | pytest + pytest-django, Vitest + Testing Library, Playwright (screenshots) | Real database for the backend; user flows against a mocked API for the frontend |
| Infra | Docker Compose (multi-stage build), Gunicorn, WhiteNoise; Render + Neon for the demo | One command to run locally, free hosting for the demo |

## 🚀 Run locally

**Requirements:** Docker Desktop.

```bash
cp .env.example .env            # put your free Gemini key into GEMINI_API_KEY (aistudio.google.com)
docker compose up --build       # builds the React app, starts db, redis, web, worker; migrations run automatically
docker compose exec web python manage.py seed_demo    # demo account + sample documents (optional)
```

Open **http://localhost:8000** and log in as `demo@example.com` / `knowledge-hub-demo`, or create your own
account. The API is at **http://localhost:8000/api/**. Create an admin with
`docker compose run --rm web python manage.py createsuperuser`.

`seed_demo` can run on every start: documents that are already indexed are skipped, so it costs no AI
quota; `--reset` rebuilds the demo workspaces.

### Frontend development

With the Docker stack running, start Vite with hot reload (requires Node.js 22+):

```bash
cd frontend
npm install
npm run dev                     # http://localhost:5173, /api is proxied to http://localhost:8000
```

### Environment variables

All settings come from environment variables; `.env.example` lists every one with its default.

| Variable | Default | Purpose |
|---|---|---|
| `SECRET_KEY` | (required when `DEBUG=False`) | Django secret key |
| `DEBUG` | `True` | Development mode; `False` in Docker and production |
| `DATABASE_URL` | local Docker database | PostgreSQL with the pgvector extension |
| `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `CORS_ALLOWED_ORIGINS` | localhost | Hosts and origins; on Render the public host is added automatically |
| `REDIS_URL` | empty | Celery broker; empty runs tasks in-process |
| `DOCUMENT_PROCESSING` | `celery` | `celery` or `thread` (background thread, for hosting without a worker) |
| `MAX_UPLOAD_MB`, `MAX_PDF_PAGES` | `10`, `500` | Upload limits |
| `CHUNK_SIZE`, `CHUNK_OVERLAP` | `1000`, `150` | Chunking, in characters |
| `SEARCH_MIN_SCORE` | `0.65` | Similarity below which a fragment isn't trusted as evidence |
| `SEARCH_TOP_K`, `CHAT_CONTEXT_CHUNKS`, `CHAT_HISTORY_MESSAGES` | `5`, `5`, `6` | Retrieval and chat context sizes |
| `LLM_PROVIDER`, `LLM_MODEL` | `gemini`, `gemini-3.5-flash` | Answer model |
| `EMBEDDING_PROVIDER`, `EMBEDDING_MODEL`, `EMBEDDING_DIMENSIONS` | `gemini`, `gemini-embedding-001`, `768` | Embeddings (changing them needs `reindex`) |
| `AI_REQUEST_TIMEOUT`, `AI_MAX_RETRIES`, `AI_RETRY_BUDGET_SECONDS` | `30`, `4`, `45` | Timeouts and retries for AI calls |
| `GEMINI_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` | empty | Only the selected provider's key is needed |
| `SEED_DEMO`, `DEMO_PASSWORD` | `false`, `knowledge-hub-demo` | Create the demo data on start; demo password |
| `WEB_CONCURRENCY`, `GUNICORN_THREADS`, `GUNICORN_TIMEOUT` | `2`, `4`, `120` | Gunicorn workers, threads and request timeout |

## ☁️ Deploy (free: Render + Neon)

The demo runs on free plans: **Render** (one web service from the Dockerfile) and **Neon** (PostgreSQL with
pgvector). Render's free plan has no background workers, so documents are processed in a background thread
(`DOCUMENT_PROCESSING=thread`) and no Redis is needed.

1. **Neon:** create a project, copy the connection string (it ends with `?sslmode=require`). The pgvector
   extension is enabled by the first migration.
2. **Render:** *New → Blueprint*, pick this repository; `render.yaml` describes the service.
   Enter `DATABASE_URL` (from Neon) and `GEMINI_API_KEY` when asked. `SECRET_KEY` is generated.
3. The first deploy runs migrations and `seed_demo` (it indexes the sample documents once).
   The app is at `https://<service-name>.onrender.com`; the health check is `/api/health/`.

## 🧪 Tests

```bash
docker compose run --rm web pytest -q        # backend
cd frontend && npm test                      # frontend
```

**129 backend tests**, run against real PostgreSQL + pgvector, with no calls to paid or external APIs:

- **Auth:** registration, login, token logout, password rules
- **Isolation:** a user can't see, edit or delete another workspace or its documents, even by guessing ids
- **Roles:** owner vs member rights for workspaces and documents
- **Uploads:** fake PDFs, wrong types, non-UTF-8 text, empty and oversized files are rejected
- **Processing:** real PDFs are split into pages; damaged, image-only and oversized PDFs fail with a reason; the background-thread mode; a run killed by a restart can be started again; a lost file is re-indexed from the saved text
- **Chunking:** size limits, overlap, no chunk crosses a page, nothing is lost
- **Gemini adapter** (mocked HTTP): request format, batching, retries on 429/5xx within a time budget, keys never in errors
- **Search:** most relevant chunk first with its page; never returns another workspace's chunks; skips unfinished documents and other embedding models
- **Chat:** answers cite the right page; weak context and `NOT_FOUND` give an honest decline without inventing sources; follow-ups use the previous question; chats are private even inside a shared workspace
- **Prompt injection:** instructions inside a document can't close the source tag or reach the system rules
- **Demo data:** `seed_demo` is idempotent, restores the demo password, and the demo user can't delete the sample content; the evaluation questions match pages that exist
- **App serving:** every app route returns the React `index.html`, `/api/` URLs are never swallowed by it, health check

**24 frontend tests** (Vitest + Testing Library, mocked API):

- **Auth:** form validation, login stores the token and sends it on later requests, server errors on the right field, an expired token logs out
- **Workspaces:** first-workspace flow with validation, switching workspaces, a workspace you can't open
- **Documents:** statuses and failure reasons, upload followed by automatic status refresh until `Ready`, unsupported files rejected before upload, server rejections shown, delete with confirmation
- **Chat:** cited answer whose marker opens the exact fragment and page, invented citation numbers never become links, model text is never rendered as HTML, "not found" state, `503` shows "AI temporarily unavailable" and keeps the question, feedback with a comment, deleting a conversation

Check answer quality on real documents (uses the AI quota; `--search-only` checks retrieval for free):

```bash
docker compose exec web python manage.py evaluate --workspace <id> --delay 4
```

Regenerate the README screenshots (needs the demo data and one LLM call):

```bash
cd frontend && npx playwright install chromium && npm run screenshots
```

## 🔒 Security

- API keys live only in the backend environment: never in git, logs or the frontend.
- Every workspace query is filtered by membership on the server; other workspaces return `404`.
- Uploads are validated by content; files are stored under random names and are never served as public URLs.
- Uploaded document text is treated as untrusted content and can't change the AI's rules.
- Model output is rendered as text, never as HTML.
- Document text never goes into logs; processing errors show a safe, user-facing message.
- Rate limits on login, uploads, search and chat.

## ⚠️ Known limitations

- **Free hosting sleeps:** the Render free plan stops the service after 15 minutes without traffic; the next
  visit takes about a minute.
- **Uploaded files are temporary on the free plan:** Render's disk is wiped on restart. The extracted text and
  the index stay in the database, so search, chat and "Process again" keep working (re-indexing uses the saved
  text), but the original files are gone. A paid disk or S3-compatible storage removes this limit.
- **Shared AI quota:** every demo visitor uses the same Gemini free-tier key, so on a busy day the assistant
  may answer "temporarily unavailable" until the daily quota resets.
- **Thread processing** has no queue: a restart in the middle of processing leaves the document in
  `Processing`; after 11 minutes it can be started again from the UI. With Celery (`docker compose`) this
  doesn't apply.
- **Scanned PDFs** without a text layer are rejected with a clear reason (no OCR).
- **One search per question:** a question that mixes topics from different pages (for example warranty *and*
  returns in one sentence) may match neither page well enough and get "Not found". Asking the parts
  separately works; splitting such questions automatically is a possible next step.

## 🗺 Roadmap

- [x] **Stage 1:** foundation: Docker, PostgreSQL + pgvector, auth, workspaces, AI provider interfaces
- [x] **Stage 2:** document upload (PDF/TXT), file validation, text extraction, background jobs
- [x] **Stage 3:** chunking with page metadata, embeddings, vector search
- [x] **Stage 4:** chat with history, cited answers, "not enough information" fallback, feedback
- [x] **Stage 5:** React + TypeScript frontend
- [x] **Stage 6:** demo data, more tests, free deployment setup, screenshots

## Author

Vladyslav Dub

© 2026 Vladyslav Dub. All rights reserved. The code is published for portfolio review; please contact the author before reusing it.
