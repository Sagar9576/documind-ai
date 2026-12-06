---
title: DocuMind AI
emoji: 🧠
colorFrom: indigo
colorTo: purple
sdk: docker
app_port: 7860
pinned: false
---

# DocuMind AI — Intelligent PDF Question Answering System

DocuMind AI is a full-stack, production-oriented Retrieval-Augmented Generation (RAG) SaaS platform that lets organizations, law firms, colleges, and teams upload PDF libraries and ask natural-language questions backed by verifiable page-level source citations.

## Key Capabilities

- **Real End-to-End RAG Pipeline**: `PDF Upload → PyMuPDF Extraction → Text Cleaning → LangChain RecursiveCharacterTextSplitter → Sentence-Transformers Embeddings → Per-User Isolated FAISS Index → Cosine Similarity Thresholding → Grounded LLM Synthesis`.
- **Metadata-Preserving Citations**: Every indexed chunk retains `document_id`, `filename`, `page_number`, and `chunk_id`. Answers include clickable citation pills, similarity scores, and an expandable passage inspector modal.
- **Hallucination Guardrails**: When no passages meet the configurable similarity threshold, DocuMind returns a clear refusal instead of inventing facts.
- **Interchangeable LLM Provider Interface**: Supports **Groq API**, **OpenAI-compatible APIs**, **Hugging Face Inference API**, **Ollama (local)**, and a transparent **Mock Development Mode** when no API key is set (never disguising mock responses as real LLM outputs).
- **Strict Multi-Tenant Security**: JWT authentication, `bcrypt` password hashing, PDF magic-byte & size validation, and physically isolated per-user FAISS vector stores.
- **Modern Responsive SaaS UI**: 8 complete pages (Landing, Auth, Dashboard, Upload, Library, AI Chat, Chat History, Settings) with Light & Dark themes.

---

## Project Structure

```text
documind-ai/
├── backend/                 # FastAPI + PyMuPDF + Sentence-Transformers + FAISS
│   ├── app/
│   │   ├── api/             # REST endpoints (/auth, /documents, /chat, /health)
│   │   ├── core/            # Config, SQLAlchemy DB (SQLite/PostgreSQL), JWT/bcrypt
│   │   ├── models/          # ORM models (User, Document, ChatSession, ChatMessage)
│   │   ├── schemas/         # Pydantic v2 validation schemas
│   │   ├── services/        # PDF processor, embeddings, FAISS store, LLM providers, RAG
│   │   └── main.py          # FastAPI entrypoint
│   ├── tests/               # Comprehensive pytest unit + integration suite
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/                # React 18 + Vite + Tailwind CSS + Axios + Lucide
│   ├── src/
│   │   ├── components/      # Layout, ProtectedRoute, CitationModal, StatusBadge
│   │   ├── context/         # AuthContext, ThemeContext
│   │   ├── pages/           # All 8 SaaS pages
│   │   └── services/        # Axios API client
│   ├── package.json
│   ├── vercel.json
│   └── Dockerfile
├── sample_pdfs/             # 3 ready-to-use multi-page sample PDFs + generator script
├── ARCHITECTURE.md          # Mermaid architecture & sequence diagrams
├── API_DOCS.md              # Full REST API documentation
├── docker-compose.yml       # One-command containerized deployment
├── render.yaml              # Render Blueprint with persistent disk
└── .env.example             # Environment variable template
```

---

## Quick Start (Local Development)

### 1. Configure Environment Variables

Copy `.env.example` into `backend/.env`:

```bash
cp .env.example backend/.env
```

**Setting up a Real LLM Provider (Recommended):**
- **Groq (Fast & Free Tier Available)**: Get a key at https://console.groq.com/keys and set `GROQ_API_KEY=gsk_...` in `backend/.env`.
- **OpenAI-Compatible**: Set `OPENAI_API_KEY=sk-...` (and optionally `OPENAI_BASE_URL` / `OPENAI_MODEL`).
- **Hugging Face Inference**: Set `HUGGINGFACE_API_KEY=hf_...` and `HUGGINGFACE_MODEL=mistralai/Mistral-7B-Instruct-v0.3`.
- **Ollama (100% Local)**: Set `LLM_PROVIDER=ollama` and ensure Ollama is running on `http://localhost:11434`.

> **No API Key Yet? (Mock Development Mode)**  
> If no LLM API key is configured, `LLM_PROVIDER=auto` transparently activates **Mock Development Mode**. Real PyMuPDF extraction, real `sentence-transformers/all-MiniLM-L6-v2` embeddings, and real FAISS cosine retrieval still execute—and responses are explicitly labeled as `[Development Mock Mode]` showing the retrieved passages and page citations.

### 2. Run the Backend (FastAPI)

```bash
cd documind-ai/backend
python -m pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Verify health & interactive Swagger docs:
- Health Check: http://localhost:8000/api/health
- Swagger UI: http://localhost:8000/docs

### 3. Run the Frontend (React + Vite)

In a second terminal:

```bash
cd documind-ai/frontend
npm install
npm run dev
```

Open http://localhost:5173 in your browser. Vite proxies `/api/*` requests directly to `http://localhost:8000`.

---

## Sample PDF Documents

Three realistic multi-page PDFs are included in `sample_pdfs/` (regeneratable via `python sample_pdfs/generate_samples.py`):

1. `enterprise_employee_handbook.pdf` (3 pages) — HR policies, $1,500 home office stipend, 22 PTO days, 16-week parental leave, security MFA rules.
2. `commercial_saas_msa_contract.pdf` (3 pages) — Legal MSA, 99.95% SLA uptime & credit tiers, AES-256 / TLS 1.3 security, Delaware governing law.
3. `university_ai_course_syllabus.pdf` (2 pages) — CS-418 Applied NLP & RAG syllabus, grading weights, office hours, capstone deadlines.

---

## Running Automated Tests

```bash
cd documind-ai/backend
python -m pytest
```

Tests verify:
- JWT creation/decoding & bcrypt password hashing
- Registration, duplicate email rejection (`409`), login, unauthorized access (`401`), and RAG settings persistence
- PDF format, magic-byte signature, and file-size validation
- PyMuPDF text extraction, cleaning, and LangChain metadata chunking
- Sentence-Transformers L2-normalized embeddings & semantic similarity ranking
- End-to-end FAISS retrieval accuracy, page citations, follow-up history, and anti-hallucination refusal
- Strict cross-user isolation (`403 Forbidden` on another user's documents or chat sessions)

---

## Production Deployment

### Option A: Docker Compose (Full Stack with Persistent Volume)

```bash
cd documind-ai
docker compose up --build -d
```
- Frontend: http://localhost:3000
- Backend API: http://localhost:8000

### Option B: Vercel (Frontend) + Render (Backend)

1. **Deploy Backend on Render**:
   - Connect your repo and apply `render.yaml` (provisions a Web Service with a 5 GB persistent disk mounted at `/var/data/documind` for SQLite/FAISS persistence, or switch `DATABASE_URL` to a managed PostgreSQL instance).
   - Set `GROQ_API_KEY` (or another provider key) and `CORS_ORIGINS=https://<your-app>.vercel.app` in Render's Environment settings.
2. **Deploy Frontend on Vercel**:
   - Import the repo with **Root Directory** set to `frontend` (includes `vercel.json` SPA rewrites).
   - Set environment variable `VITE_API_BASE_URL=https://<your-render-service>.onrender.com`.
   - Deploy!

---

## Documentation Links

- [System Architecture & Diagrams](ARCHITECTURE.md)
- [REST API Reference](API_DOCS.md)
