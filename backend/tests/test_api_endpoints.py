"""End-to-end API tests: upload, list, delete, chat, history, citations, isolation, errors."""

from tests.conftest import SAMPLE_PDF_DIR


def _register_and_headers(client, name: str, email: str, password: str = "Password123!"):
    resp = client.post(
        "/api/auth/register",
        json={"full_name": name, "email": email, "password": password},
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_endpoint(test_env):
    client = test_env["client"]
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "healthy"
    assert body["database"] == "connected"
    assert body["llm_provider"] == "mock"
    assert body["is_mock_mode"] is True


def test_full_document_upload_chat_citations_history_and_isolation(test_env):
    client = test_env["client"]
    alice_headers = _register_and_headers(client, "Alice Legal", "alice@law.example")
    bob_headers = _register_and_headers(client, "Bob Student", "bob@uni.example")

    handbook_bytes = (SAMPLE_PDF_DIR / "enterprise_employee_handbook.pdf").read_bytes()
    contract_bytes = (SAMPLE_PDF_DIR / "commercial_saas_msa_contract.pdf").read_bytes()
    syllabus_bytes = (SAMPLE_PDF_DIR / "university_ai_course_syllabus.pdf").read_bytes()

    # Alice uploads multiple PDFs in one request
    upload_alice = client.post(
        "/api/documents/upload",
        headers=alice_headers,
        files=[
            ("files", ("enterprise_employee_handbook.pdf", handbook_bytes, "application/pdf")),
            ("files", ("commercial_saas_msa_contract.pdf", contract_bytes, "application/pdf")),
        ],
    )
    assert upload_alice.status_code == 201, upload_alice.text
    alice_docs = upload_alice.json()["uploaded"]
    assert len(alice_docs) == 2
    assert all(d["status"] == "ready" and d["chunk_count"] > 0 for d in alice_docs)
    alice_doc_id = alice_docs[0]["id"]

    # Bob uploads only the university syllabus
    upload_bob = client.post(
        "/api/documents/upload",
        headers=bob_headers,
        files=[
            ("files", ("university_ai_course_syllabus.pdf", syllabus_bytes, "application/pdf")),
        ],
    )
    assert upload_bob.status_code == 201
    bob_docs = upload_bob.json()["uploaded"]
    assert len(bob_docs) == 1

    # Verify strict document listing isolation
    list_alice = client.get("/api/documents", headers=alice_headers).json()
    list_bob = client.get("/api/documents", headers=bob_headers).json()
    assert list_alice["total"] == 2
    assert list_bob["total"] == 1
    assert list_bob["documents"][0]["original_filename"] == "university_ai_course_syllabus.pdf"

    # Bob CANNOT delete Alice's document -> 403 Forbidden
    forbidden_del = client.delete(f"/api/documents/{alice_doc_id}", headers=bob_headers)
    assert forbidden_del.status_code == 403

    # Bob CANNOT scope chat to Alice's document -> 403 Forbidden
    forbidden_chat = client.post(
        "/api/chat",
        headers=bob_headers,
        json={
            "question": "What is the home office stipend?",
            "document_ids": [alice_doc_id],
        },
    )
    assert forbidden_chat.status_code == 403

    # Alice asks about home office stipend -> gets citation to handbook page 1
    chat1 = client.post(
        "/api/chat",
        headers=alice_headers,
        json={"question": "How much is the home office setup stipend and monthly internet allowance?"},
    )
    assert chat1.status_code == 200, chat1.text
    c1 = chat1.json()
    assert c1["grounded"] is True
    assert c1["is_mock_mode"] is True
    assert "Mock Mode" in c1["answer"]
    assert len(c1["citations"]) >= 1
    assert c1["citations"][0]["filename"] == "enterprise_employee_handbook.pdf"
    assert c1["citations"][0]["page_number"] == 1
    assert "$1,500" in c1["citations"][0]["excerpt"]
    session_id = c1["session_id"]

    # Follow-up question in same session
    chat2 = client.post(
        "/api/chat",
        headers=alice_headers,
        json={
            "session_id": session_id,
            "question": "Within how many days must receipts be submitted?",
        },
    )
    assert chat2.status_code == 200
    assert chat2.json()["session_id"] == session_id
    assert len(chat2.json()["citations"]) >= 1

    # Chat history returns the session with 4 messages (2 user + 2 assistant)
    hist = client.get(f"/api/chat/history?session_id={session_id}", headers=alice_headers)
    assert hist.status_code == 200
    hdata = hist.json()
    assert len(hdata["sessions"]) == 1
    assert len(hdata["messages"]) == 4

    # Bob CANNOT read Alice's chat history session -> 403
    bob_snoop = client.get(f"/api/chat/history?session_id={session_id}", headers=bob_headers)
    assert bob_snoop.status_code == 403

    # Bob queries his own syllabus -> retrieves CS-418 instructor & grading
    bob_chat = client.post(
        "/api/chat",
        headers=bob_headers,
        json={"question": "Who is the instructor for CS-418 and when are office hours?"},
    )
    assert bob_chat.status_code == 200
    bc = bob_chat.json()
    assert bc["grounded"] is True
    assert bc["citations"][0]["filename"] == "university_ai_course_syllabus.pdf"
    assert "Deshmukh" in bc["citations"][0]["excerpt"]
    # Confirm zero leakage from Alice's documents
    assert all(
        c["filename"] == "university_ai_course_syllabus.pdf" for c in bc["citations"]
    )

    # Alice deletes her document -> succeeds and count drops to 1
    del_ok = client.delete(f"/api/documents/{alice_doc_id}", headers=alice_headers)
    assert del_ok.status_code == 200
    assert del_ok.json()["deleted"] is True
    assert client.get("/api/documents", headers=alice_headers).json()["total"] == 1


def test_error_handling_for_invalid_uploads_and_missing_resources(test_env):
    client = test_env["client"]
    headers = _register_and_headers(client, "Error Tester", "errors@test.example")

    # Non-PDF file -> 400
    bad_ext = client.post(
        "/api/documents/upload",
        headers=headers,
        files=[("files", ("malware.exe", b"MZ\x90\x00", "application/octet-stream"))],
    )
    assert bad_ext.status_code == 400

    # Fake PDF (wrong header magic bytes) -> 400
    fake_pdf = client.post(
        "/api/documents/upload",
        headers=headers,
        files=[("files", ("fake.pdf", b"plain text pretending to be pdf", "application/pdf"))],
    )
    assert fake_pdf.status_code == 400

    # Delete non-existent document -> 404
    missing_del = client.delete("/api/documents/non-existent-id", headers=headers)
    assert missing_del.status_code == 404

    # Chat before uploading any document -> graceful response (no crash)
    empty_chat = client.post(
        "/api/chat",
        headers=headers,
        json={"question": "Summarize my documents"},
    )
    assert empty_chat.status_code == 200
    assert empty_chat.json()["grounded"] is False
    assert "upload at least one PDF" in empty_chat.json()["answer"]


def test_faiss_auto_hydrates_from_sql_after_ephemeral_disk_wipe(test_env):
    """Simulate Render Free /tmp wipe: deleting FAISS files on disk must auto-restore from SQL."""
    import shutil

    client = test_env["client"]
    vector_store = test_env["vector_store"]
    headers = _register_and_headers(client, "Persist User", "persist@example.com")

    handbook_bytes = (SAMPLE_PDF_DIR / "enterprise_employee_handbook.pdf").read_bytes()
    up = client.post(
        "/api/documents/upload",
        headers=headers,
        files=[("files", ("enterprise_employee_handbook.pdf", handbook_bytes, "application/pdf"))],
    )
    assert up.status_code == 201

    # Wipe the entire local FAISS directory to simulate container restart on Render Free
    shutil.rmtree(vector_store.base_dir)
    vector_store.base_dir.mkdir(parents=True, exist_ok=True)

    # Chat should automatically hydrate FAISS vectors from SQL and answer with citations!
    chat = client.post(
        "/api/chat",
        headers=headers,
        json={"question": "What is the home office setup stipend?"},
    )
    assert chat.status_code == 200
    data = chat.json()
    assert data["grounded"] is True
    assert len(data["citations"]) >= 1
    assert data["citations"][0]["filename"] == "enterprise_employee_handbook.pdf"

