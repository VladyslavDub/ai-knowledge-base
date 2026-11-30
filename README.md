<div align="center">

# 🧠 AI Knowledge Base & Support Assistant

**Ask your company documents a question and get an answer with links to the exact source.**

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-6.1-092E20?logo=django&logoColor=white)
![DRF](https://img.shields.io/badge/DRF-3.18-A30000?logo=django&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17%20%2B%20pgvector-4169E1?logo=postgresql&logoColor=white)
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
| 🔌 | Provider-agnostic AI layer (Gemini / OpenAI / Claude), chosen by env | ✅ interfaces |
| 📄 | PDF / TXT upload, text extraction, background processing | 🛠 stage 2 |
| 🧩 | Chunking, embeddings, vector search in pgvector | 🛠 stage 3 |
| 💬 | Chat with history, answers with source citations, honest "not found" | 🛠 stage 4 |
| 🖥 | React + TypeScript interface | 🛠 stage 5 |

## 🏗 Architecture

```mermaid
flowchart LR
    U[User] -->|React app| API[Django REST API]
    API --> AUTH[Auth & workspaces]
    API --> ING[Ingestion<br/>extract → chunk → embed]
    API --> RAG[Retrieval + answer]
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

## 🧰 Tech stack

| Layer | Technology | Why |
|---|---|---|
| Backend | Django 6 + Django REST Framework | Mature auth, admin and ORM; clean REST API |
| Database | PostgreSQL 17 + pgvector | Relational data and vector search in one database |
| AI | Provider adapters (Gemini by default) | No vendor lock-in; free tier for the demo |
| Auth | DRF Token + session (browsable API) | Simple and safe for a SPA |
| Infra | Docker Compose, Gunicorn, WhiteNoise | One command to run locally |

## 🚀 Run locally

**Requirements:** Docker Desktop.

```bash
cp .env.example .env            # optional for now; add GEMINI_API_KEY later (stage 3+)
docker compose up --build       # migrations (incl. pgvector) run automatically
```

The API is at **http://localhost:8000/api/**. Create an admin with
`docker compose run --rm web python manage.py createsuperuser`.

### API (stage 1)

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/auth/register/` | Create an account → `{token, user}` |
| `POST` | `/api/auth/login/` | Log in → `{token, user}` |
| `POST` | `/api/auth/logout/` | Revoke the token |
| `GET` | `/api/auth/me/` | Current user |
| `GET · POST` | `/api/workspaces/` | Your workspaces · create one (you become owner) |
| `GET · PATCH · DELETE` | `/api/workspaces/{id}/` | Members read; only the owner changes or deletes |

Send the token as `Authorization: Token <key>`. Workspaces you are not a member of return `404`.

## 🧪 Tests

```bash
docker compose run --rm web pytest -q
```

Covered so far: registration and login, token logout, workspace isolation
(a user can't see, edit or delete another user's workspace), owner vs member rights,
AI provider selection from settings, and the pgvector extension.

## 🔒 Security

- API keys live only in the backend `.env`: never in git, logs or the frontend.
- Every workspace query is filtered by membership on the server.
- Uploaded document text will be treated as untrusted content and can't change the AI's rules.

## 🗺 Roadmap

- [x] **Stage 1:** foundation: Docker, PostgreSQL + pgvector, auth, workspaces, AI provider interfaces
- [ ] **Stage 2:** document upload (PDF/TXT), file validation, text extraction, background jobs
- [ ] **Stage 3:** chunking with page metadata, embeddings, vector search
- [ ] **Stage 4:** chat with history, cited answers, "not enough information" fallback, feedback
- [ ] **Stage 5:** React + TypeScript frontend
- [ ] **Stage 6:** demo data, more tests, deployment, screenshots

## Author

Vladyslav Dub

© 2026 Vladyslav Dub. All rights reserved. The code is published for portfolio review; please contact the author before reusing it.
