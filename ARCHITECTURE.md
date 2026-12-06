# DocuMind AI — System Architecture

## High-Level Platform Architecture

```mermaid
flowchart TB
    subgraph Client["Frontend (React + Vite + Tailwind CSS)"]
        UI["SaaS Dashboard & AI Chat UI"]
        AuthCtx["JWT Auth & Theme Context"]
        Axios["Axios API Client"]
        UI --> AuthCtx --> Axios
    end

    subgraph API["Backend (FastAPI + Pydantic)"]
        AuthAPI["/api/auth/* (JWT + bcrypt)"]
        DocAPI["/api/documents/* (Upload, List, Delete)"]
        ChatAPI["/api/chat & /api/chat/history"]
        HealthAPI["/api/health"]
    end

    subgraph RAG["RAG & AI Pipeline"]
        PyMuPDF["PyMuPDF Text Extraction & Cleaning"]
        Splitter["LangChain RecursiveCharacterTextSplitter"]
        Embed["Sentence-Transformers (all-MiniLM-L6-v2)"]
        FAISS["Per-User Isolated FAISS IndexFlatIP"]
        LLM["Interchangeable LLM Provider Interface"]
    end

    subgraph Providers["LLM Backends"]
        Groq["Groq API (Llama 3.3)"]
        OpenAI["OpenAI-Compatible API"]
        HF["Hugging Face Inference"]
        Ollama["Ollama (Local LLM)"]
        Mock["Mock Dev Mode (Transparent Extractive)"]
    end

    subgraph Storage["Persistent Storage"]
        DB["SQLite (Dev) / PostgreSQL (Prod)"]
        Disk["Per-User PDF Files & FAISS Disk Indexes"]
    end

    Axios -->|HTTPS + Bearer JWT| API
    AuthAPI --> DB
    DocAPI --> DB
    DocAPI --> PyMuPDF --> Splitter --> Embed --> FAISS
    FAISS --> Disk
    ChatAPI --> DB
    ChatAPI --> Embed --> FAISS --> LLM
    LLM --> Groq
    LLM --> OpenAI
    LLM --> HF
    LLM --> Ollama
    LLM --> Mock
```

---

## Document Ingestion Pipeline

```mermaid
sequenceDiagram
    participant U as User (Browser)
    participant API as FastAPI /api/documents/upload
    participant Val as PDF Validator
    participant Ext as PyMuPDF + Cleaner
    participant Chk as LangChain Splitter
    participant Emb as SentenceTransformer
    participant VS as User FAISS Store
    participant DB as SQLite / PostgreSQL

    U->>API: POST multipart PDF(s) + Bearer JWT
    API->>Val: Verify .pdf extension, size limit, %PDF- magic header
    API->>DB: Insert Document record (status = "processing")
    API->>Ext: Extract & clean text page-by-page
    Ext->>Chk: Split into chunks preserving (document_id, filename, page_number, chunk_id)
    Chk->>Emb: Encode L2-normalized 384-dim float32 embeddings
    Emb->>VS: Append vectors to /vector_stores/{user_id}/index.faiss + metadata.json
    API->>DB: Update Document (page_count, chunk_count, status = "ready")
    API-->>U: 201 Created with indexed metadata
```

---

## Question Answering & Anti-Hallucination Flow

```mermaid
sequenceDiagram
    participant U as User (Browser)
    participant API as FastAPI /api/chat
    participant DB as SQLite / PostgreSQL
    participant Emb as SentenceTransformer
    participant VS as User FAISS Store
    participant LLM as LLM Provider

    U->>API: POST {question, session_id?, document_ids?} + JWT
    API->>DB: Verify session & document ownership (403 on cross-user access)
    API->>DB: Fetch prior session turns for follow-up context
    API->>Emb: Embed conversation-aware query (L2 normalized)
    Emb->>VS: Search ONLY /vector_stores/{user_id}/index.faiss
    VS-->>API: Top-K chunks filtered by similarity_threshold & optional document_ids
    alt No chunks pass similarity_threshold
        API-->>U: Graceful refusal (no hallucination invented)
    else Relevant chunks retrieved
        API->>LLM: Grounded system prompt + excerpts + recent history + question
        LLM-->>API: Cited answer [Filename, p. X]
        API->>DB: Persist user + assistant messages & citation JSON
        API-->>U: 200 OK {answer, citations[], provider_used, is_mock_mode}
    end
```

---

## Multi-Tenant Isolation & Security Model

1. **Authentication:** Passwords hashed with `bcrypt` (12 salt rounds). Stateless `HS256` JWTs expire automatically and are validated via `HTTPBearer`.
2. **Row-Level Ownership Checks:** Every query on `Document`, `ChatSession`, and `ChatMessage` validates `record.user_id == current_user.id`. Cross-user requests return `403 Forbidden`.
3. **Physical Vector Store Isolation:** Each user's FAISS index and chunk metadata are persisted under a dedicated directory (`data/vector_stores/{user_id}/`), protected by per-user thread locks. Even at retrieval time, an additional defense-in-depth check enforces `chunk.user_id == user_id`.
4. **Secret Hygiene:** All LLM API keys (`GROQ_API_KEY`, `OPENAI_API_KEY`, `HUGGINGFACE_API_KEY`) live strictly in backend environment variables and are never sent to or embedded in frontend bundles.
