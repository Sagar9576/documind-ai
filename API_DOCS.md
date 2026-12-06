# DocuMind AI — REST API Documentation

Base URL (local development): `http://localhost:8000/api`  
Interactive Swagger UI: `http://localhost:8000/docs`  
ReDoc: `http://localhost:8000/redoc`

All endpoints except `/api/health`, `/api/auth/register`, and `/api/auth/login` require an `Authorization: Bearer <access_token>` header.

---

## 1. System Health

### `GET /api/health`
Returns service health, database connectivity, active embedding model, and active LLM provider (including whether Mock Development Mode is active).

**Response (`200 OK`)**
```json
{
  "status": "healthy",
  "service": "DocuMind AI",
  "version": "1.0.0",
  "environment": "development",
  "database": "connected",
  "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
  "embedding_model_loaded": true,
  "llm_provider": "groq",
  "llm_model": "llama-3.3-70b-versatile",
  "is_mock_mode": false,
  "max_file_size_mb": 25,
  "timestamp": "2026-12-06T08:00:00+00:00"
}
```

---

## 2. Authentication & User Settings

### `POST /api/auth/register`
Creates a new user account and returns a JWT access token.

**Request Body**
```json
{
  "full_name": "Alice Mercer",
  "email": "alice@meridianlegal.com",
  "password": "StrongPassword123!",
  "organization": "Meridian Legal LLP"
}
```

**Responses:** `201 Created`, `409 Conflict` (email exists), `422 Unprocessable Entity` (validation error).

### `POST /api/auth/login`
Authenticates an existing user and issues a JWT access token.

**Request Body**
```json
{
  "email": "alice@meridianlegal.com",
  "password": "StrongPassword123!"
}
```

**Responses:** `200 OK`, `401 Unauthorized`.

### `GET /api/auth/me`
Returns the authenticated user's profile and RAG configuration.

### `PATCH /api/auth/settings`
Updates profile info and user-configurable RAG pipeline settings.

**Request Body (all fields optional)**
```json
{
  "full_name": "Alice Mercer",
  "organization": "Meridian Legal LLP",
  "chunk_size": 800,
  "chunk_overlap": 150,
  "top_k": 5,
  "similarity_threshold": 0.25
}
```

---

## 3. Document Management

### `POST /api/documents/upload`
Uploads and indexes one or more PDF files (`multipart/form-data`, field name `files`).

**Validation enforced:**
- File extension must be `.pdf`
- PDF magic header (`%PDF-`) required within first 1024 bytes
- Non-empty and within `MAX_FILE_SIZE_MB` (default `25 MB`)
- Rejects encrypted or image-only PDFs with zero extractable text

**Example `curl`**
```bash
curl -X POST http://localhost:8000/api/documents/upload \
  -H "Authorization: Bearer $TOKEN" \
  -F "files=@sample_pdfs/enterprise_employee_handbook.pdf" \
  -F "files=@sample_pdfs/commercial_saas_msa_contract.pdf"
```

**Response (`201 Created`)**
```json
{
  "uploaded": [
    {
      "id": "e1a2b3c4-...",
      "original_filename": "enterprise_employee_handbook.pdf",
      "file_size": 4815,
      "page_count": 3,
      "chunk_count": 5,
      "status": "ready",
      "error_message": null,
      "created_at": "2026-12-06T08:05:00Z"
    }
  ],
  "message": "Successfully uploaded and indexed 1 PDF document(s)."
}
```

### `GET /api/documents`
Lists only the authenticated user's documents along with aggregate storage and chunk counts.

### `DELETE /api/documents/{id}`
Deletes a user-owned document from the database, deletes the PDF from disk, and removes its vectors from the user's FAISS index.

**Responses:** `200 OK`, `403 Forbidden` (not owner), `404 Not Found`.

---

## 4. AI Chat & Conversation History

### `POST /api/chat`
Runs semantic search over the authenticated user's FAISS vector store and generates a citation-backed answer.

**Request Body**
```json
{
  "question": "How many days of Paid Time Off do employees accrue per year?",
  "session_id": null,
  "document_ids": null,
  "top_k": 5,
  "similarity_threshold": 0.25
}
```

**Response (`200 OK`)**
```json
{
  "session_id": "9f8e7d6c-...",
  "session_title": "How many days of Paid Time Off do employees accrue per year?",
  "answer": "All full-time employees accrue 22 days of Paid Time Off (PTO) per calendar year... [enterprise_employee_handbook.pdf, p. 2]",
  "citations": [
    {
      "document_id": "e1a2b3c4-...",
      "filename": "enterprise_employee_handbook.pdf",
      "page_number": 2,
      "chunk_id": "e1a2b3c4-..._p2_c2",
      "similarity_score": 0.7812,
      "excerpt": "3. Paid Time Off (PTO) & Parental Leave..."
    }
  ],
  "retrieved_chunks_count": 3,
  "grounded": true,
  "provider_used": "groq",
  "model_used": "llama-3.3-70b-versatile",
  "is_mock_mode": false,
  "message_id": "msg-uuid-...",
  "created_at": "2026-12-06T08:06:12Z"
}
```

### `GET /api/chat/history`
Optional query param: `?session_id=<uuid>`.  
Returns all chat sessions belonging to the authenticated user plus the full message transcript and citations for the selected session.

### `DELETE /api/chat/history/{session_id}`
Deletes a user-owned conversation and its messages.
