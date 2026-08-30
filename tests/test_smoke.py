from fastapi.testclient import TestClient

import app.main as main


class FakeRAG:
    def list_documents(self):
        return [{"file": "demo.txt", "chunks": 2}]

    def delete_document(self, source):
        return None

    def answer(self, question, history=None, top_k=None):
        return "Grounded demo answer [Source 1].", [
            {"source": "demo.txt", "file_name": "demo.txt", "chunk_index": 0, "distance": 0.1, "snippet": "demo"}
        ]


client = TestClient(main.app)


def test_root_and_health():
    assert client.get("/").status_code == 200
    assert client.get("/health").status_code == 200


def test_documents_and_query(monkeypatch):
    monkeypatch.setattr(main, "get_rag", lambda: FakeRAG())
    docs = client.get("/documents")
    assert docs.status_code == 200
    assert docs.json()["documents"][0]["file"] == "demo.txt"

    response = client.post("/query", json={"question": "What is in the file?", "session_id": "test"})
    assert response.status_code == 200
    body = response.json()
    assert "Grounded demo answer" in body["answer"]
    assert body["sources"][0]["source"] == "demo.txt"
