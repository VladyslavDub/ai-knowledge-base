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
![Status](https://img.shields.io/badge/status-in%20development-F59E0B)

</div>

---

## 📌 The problem

Employees and customers waste time searching through PDFs, manuals and internal docs.
A generic chatbot can make answers up, so it can't be trusted with company knowledge.

**This app uses RAG (Retrieval-Augmented Generation):** it first finds the relevant passages in the
workspace's own documents, then lets the language model answer **only from them**, with
citations to the document and page. If the documents don't contain the answer, it says so.

## ✨ Features

| | Feature | Status |
|---|---|:---:|
| 🔐 | Registration, token login, current user | ✅ |
| 🏢 | Workspaces with owner and members; strict data isolation | ✅ |
| 🔌 | Provider-agnostic AI layer (Gemini / OpenAI / Claude), chosen by env | ✅ |
| 📄 | PDF / TXT upload with content-based validation, page-by-page text extraction | ✅ |
| ⚙️ | Background processing with live status: `pending → processing → ready / failed` | ✅ |
| 🧩 | Page-aware chunking, Gemini embeddings, semantic search in pgvector (HNSW) | ✅ |
| 💬 | Private chats with history; answers cite the exact document and page | ✅ |
| 🙅 | Honest "not enough information" instead of made-up answers | ✅ |
| 👍 | Answer feedback (helpful / not helpful + comment) | ✅ |
| 🧪 | Quality evaluation on a set of known questions (`manage.py evaluate`) | ✅ |
| 🖥 | React + TypeScript interface: documents panel with live statuses, chat with clickable sources | ✅ |

## 🖼 Screenshots

> Screenshots will be added in stage 6.

| Sign in | Workspace: documents and chat | Source of a citation |
|---|---|---|
| _coming soon_ | _coming soon_ | _coming soon_ |

## 🖥 The interface

- **Workspaces:** a list of your workspaces, a switcher in the header and a dialog to create a new one.
- **Documents panel:** drag-and-drop upload of PDF/TXT (checked in the browser before upload and again on
  the server), statuses that refresh on their own while a file is processed (`Queued → Processing → Ready / Failed`),
  the reason a file failed, "Process again" and delete with confirmation.
- **Chat:** conversation history, answers with highlighted citation markers. A click on a marker opens the exact
  fragment, with the document title and page. When the documents don't cover a question, the answer is shown as
  "Not found in your documents", without sources.
- **Feedback:** 👍 / 👎 on every answer, with an optional comment.
- **Errors:** if the AI provider is down or rate-limited (`503`), the chat says so and keeps the question for a retry.
  Every screen has loading, empty and error states; the layout works from phone to wide desktop.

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

**Switching AI provider needs no code changes:** set `LLM_PROVIDER` / `EMBEDDING_PROVIDER`
and the matching API key in `.env`. The free demo uses the Google Gemini free tier.
Changing the embedding provider, model or dimensions requires re-indexing documents.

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

**Measured quality** (`manage.py evaluate`, real Gemini, demo documents): **11/11**. All 7
answerable questions (including one in Ukrainian) cited the right page, and all 4 off-topic
questions were declined. "Who is the CEO of Acme?" matched the handbook by the word "Acme"
(similarity 0.69), so the threshold let it through, and the model's `NOT_FOUND` check caught it.

## 🧰 Tech stack

| Layer | Technology | Why |
|---|---|---|
| Backend | Django 6 + Django REST Framework | Mature auth, admin and ORM; clean REST API |
| Database | PostgreSQL 17 + pgvector | Relational data and vector search in one database |
| Background jobs | Celery + Redis | Large files never block the upload request |
| Text extraction | pypdf | Pure Python, keeps page numbers for citations |
| Vector search | pgvector HNSW (cosine) + iterative scan | Fast nearest-neighbour search that still respects the workspace filter |
| AI | Provider adapters: `gemini-3.5-flash` + `gemini-embedding-001` by default | No vendor lock-in; free tier for the demo |
| Auth | DRF Token + session (browsable API) | Simple and safe for a SPA |
| Frontend | React 19, TypeScript, Vite, React Router, TanStack Query | Typed API layer, cached requests, automatic status polling |
| Frontend tests | Vitest + Testing Library | Tests the user's flows against a mocked API |
| Infra | Docker Compose (multi-stage build), Gunicorn, WhiteNoise | One command builds the React app and serves it from Django |

## 🚀 Run locally

**Requirements:** Docker Desktop.

```bash
cp .env.example .env            # put your free Gemini key into GEMINI_API_KEY (aistudio.google.com)
docker compose up --build       # builds the React app, starts db, redis, web, worker; migrations run automatically
```

Open **http://localhost:8000**, create an account, make a workspace, upload a PDF or TXT and ask a question.
The API is at **http://localhost:8000/api/**. Create an admin with
`docker compose run --rm web python manage.py createsuperuser`.

### Frontend development

With the Docker stack running, start Vite with hot reload (requires Node.js 22+):

```bash
cd frontend
npm install
npm run dev                     # http://localhost:5173, /api is proxied to http://localhost:8000
```

In production mode Django serves the built app: `npm run build` writes `frontend/dist`, `collectstatic`
picks up its hashed assets for WhiteNoise, and every non-API URL returns `index.html`, so React Router
handles links like `/w/2/c/5` on reload.

### API

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/auth/register/` | Create an account → `{token, user}` |
| `POST` | `/api/auth/login/` | Log in → `{token, user}` |
| `POST` | `/api/auth/logout/` | Revoke the token |
| `GET` | `/api/auth/me/` | Current user |
| `GET · POST` | `/api/workspaces/` | Your workspaces · create one (you become owner) |
| `GET · PATCH · DELETE` | `/api/workspaces/{id}/` | Members read; only the owner changes or deletes |
| `GET · POST` | `/api/workspaces/{id}/documents/` | List documents · upload a PDF/TXT (`multipart`, field `file`) |
| `GET · PATCH · DELETE` | `/api/workspaces/{id}/documents/{doc}/` | Status and details · rename · delete (uploader or owner) |
| `POST` | `/api/workspaces/{id}/documents/{doc}/reprocess/` | Run processing again (e.g. after a failure) |
| `POST` | `/api/workspaces/{id}/search/` | Semantic search: `{"query": "...", "top_k": 5}` → chunks with document, page and score |
| `GET · POST` | `/api/workspaces/{id}/conversations/` | Your conversations · start a new one |
| `GET · PATCH · DELETE` | `/api/workspaces/{id}/conversations/{c}/` | History with citations and feedback · rename · delete |
| `POST` | `/api/workspaces/{id}/conversations/{c}/messages/` | Ask: `{"question": "..."}` → `{question, answer}` with citations |
| `POST` | `/api/workspaces/{id}/conversations/{c}/messages/{m}/feedback/` | Rate an answer: `{"rating": "up" \| "down", "comment": "..."}` |

Send the token as `Authorization: Token <key>`. Workspaces you are not a member of, and their documents, return `404`.

**Upload rules:** PDF or UTF-8 TXT only, up to `MAX_UPLOAD_MB` (10 MB) and `MAX_PDF_PAGES` (500).
The file's content is checked, not just its extension. Scanned PDFs without a text layer are
marked `failed` with a clear reason.

## 🧪 Tests

```bash
docker compose run --rm web pytest -q        # backend
cd frontend && npm test                      # frontend
```

**115 backend tests**, run against real PostgreSQL + pgvector, with no calls to paid or external APIs:

- **Auth:** registration, login, token logout, password rules
- **Isolation:** a user can't see, edit or delete another workspace or its documents, even by guessing ids
- **Roles:** owner vs member rights for workspaces and documents
- **Uploads:** fake PDFs, wrong types, non-UTF-8 text, empty and oversized files are rejected
- **Processing:** real PDFs are split into pages; damaged, image-only and oversized PDFs fail with a reason
- **Chunking:** size limits, overlap, no chunk crosses a page, nothing is lost
- **Gemini adapter** (mocked HTTP): request format, batching, retries on 429/5xx, keys never in errors
- **Search:** most relevant chunk first with its page; never returns another workspace's chunks; skips unfinished documents and other embedding models
- **Chat:** answers cite the right page; weak context and `NOT_FOUND` give an honest decline without inventing sources; follow-ups use the previous question; chats are private even inside a shared workspace
- **Prompt injection:** instructions inside a document can't close the source tag or reach the system rules
- **AI layer:** provider selection from settings, Gemini chat and embeddings adapters, no API keys in reprs or errors
- **App serving:** every app route returns the React `index.html`, while `/api/` URLs are never swallowed by it

**16 frontend tests** (Vitest + Testing Library, mocked API):

- **Auth:** form validation, login stores the token and sends it on later requests, server errors on the right field, an expired token logs out
- **Documents:** statuses and failure reasons, upload followed by automatic status refresh until `Ready`, unsupported files rejected before upload, server rejections shown, delete with confirmation
- **Chat:** cited answer whose marker opens the exact fragment and page, invented citation numbers never become links, "not found" state, `503` shows "AI temporarily unavailable" and keeps the question, feedback with a comment

Check answer quality on real documents (uses the AI quota; `--search-only` checks retrieval for free):

```bash
docker compose exec web python manage.py evaluate --workspace <id> --delay 4
```

## 🔒 Security

- API keys live only in the backend `.env`: never in git, logs or the frontend.
- Every workspace query is filtered by membership on the server.
- Uploads are validated by content; files are stored under random names and are never served as public URLs.
- Uploaded document text will be treated as untrusted content and can't change the AI's rules.
- Document text never goes into logs; processing errors show a safe, user-facing message.

## 🗺 Roadmap

- [x] **Stage 1:** foundation: Docker, PostgreSQL + pgvector, auth, workspaces, AI provider interfaces
- [x] **Stage 2:** document upload (PDF/TXT), file validation, text extraction, background jobs
- [x] **Stage 3:** chunking with page metadata, embeddings, vector search
- [x] **Stage 4:** chat with history, cited answers, "not enough information" fallback, feedback
- [x] **Stage 5:** React + TypeScript frontend
- [ ] **Stage 6:** demo data, more tests, deployment, screenshots

## Author

Vladyslav Dub

© 2026 Vladyslav Dub. All rights reserved. The code is published for portfolio review; please contact the author before reusing it.
