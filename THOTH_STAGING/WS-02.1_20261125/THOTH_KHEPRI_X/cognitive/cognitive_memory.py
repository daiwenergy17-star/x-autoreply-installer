"""
Cognitive Memory Fabric (Module 04)
Handles document ingestion, chunking, metadata tagging, provenance, and RAG retrieval.
"""
import sqlite3
import json
import time
import os

class DocumentMemoryFabric:
    def __init__(self, db_path="THOTH_KHEPRI_X/backups/cognitive_memory.db"):
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self.db_path = db_path
        self._init_db()

    def _get_conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._get_conn() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS memory_chunks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT,
                    content TEXT,
                    provenance TEXT,
                    timestamp REAL,
                    metadata TEXT
                )
            """)
            conn.commit()

    def ingest_document(self, title: str, text: str, provenance: str = "FounderUpload", chunk_size: int = 300) -> int:
        """Ingests a document, splits into chunks, and stores with provenance."""
        words = text.split()
        chunks = [" ".join(words[i:i+chunk_size]) for i in range(0, len(words), chunk_size)]
        
        timestamp = time.time()
        count = 0
        with self._get_conn() as conn:
            for chunk in chunks:
                if not chunk.strip():
                    continue
                conn.execute(
                    "INSERT INTO memory_chunks (title, content, provenance, timestamp, metadata) VALUES (?, ?, ?, ?, ?)",
                    (title, chunk, provenance, timestamp, json.dumps({"length": len(chunk)}))
                )
                count += 1
            conn.commit()
        return count

    def query_memory(self, query: str, top_k: int = 3) -> list[dict]:
        """Retrieves relevant memory chunks based on keyword matching (Lightweight RAG)."""
        keywords = [w.lower() for w in query.split() if len(w) > 2]
        if not keywords:
            return []

        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, title, content, provenance, timestamp FROM memory_chunks")
            rows = cursor.fetchall()

        scored = []
        for row in rows:
            content_lower = row["content"].lower()
            score = sum(content_lower.count(kw) for kw in keywords)
            if score > 0:
                scored.append({
                    "id": row["id"],
                    "title": row["title"],
                    "content": row["content"],
                    "provenance": row["provenance"],
                    "score": score
                })

        scored.sort(key=lambda x: x["score"], reverse=True)
        return scored[:top_k]

    def get_stats(self) -> dict:
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*), COUNT(DISTINCT title) FROM memory_chunks")
            total_chunks, total_docs = cursor.fetchone()
        return {"total_chunks": total_chunks, "total_documents": total_docs}

    def recall_relevant(self, query: str, top_k: int = 3, include_synthetic: bool = True, **kwargs) -> list[dict]:
        """Alias for query_memory, accepting additional runtime arguments."""
        return self.query_memory(query, top_k=top_k)
