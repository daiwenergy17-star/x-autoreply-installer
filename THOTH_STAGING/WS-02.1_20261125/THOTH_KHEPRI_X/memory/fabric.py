import re
import time
import threading
from typing import List, Optional

from THOTH_KHEPRI_X.governance.audit import DEFAULT_DB_PATH, get_connection

VALID_MEMORY_TYPES = {"SHORT_TERM", "LONG_TERM", "SEMANTIC", "EPISODIC", "PROCEDURAL"}
VALID_SOURCE_TYPES = {"VERIFIED_FACT", "OBSERVATION", "SYNTHETIC_DREAM", "MODEL_OUTPUT"}


class PrimaryMemoryFabric:
    """MODULE 04: Hybrid Memory Fabric with strict Fact vs Synthetic provenance separation."""

    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = db_path
        self._consolidation_lock = threading.Lock()
        self._init_tables()

    def _init_tables(self) -> None:
        conn = get_connection(self.db_path)
        try:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS cognitive_memories ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "memory_type TEXT NOT NULL, "
                "source_type TEXT NOT NULL, "
                "agent_name TEXT NOT NULL, "
                "topic_key TEXT NOT NULL, "
                "content TEXT NOT NULL, "
                "provenance TEXT NOT NULL, "
                "confidence REAL NOT NULL DEFAULT 0.5, "
                "version INTEGER NOT NULL DEFAULT 1, "
                "timestamp TEXT NOT NULL)"
            )
            conn.commit()
        finally:
            conn.close()

    def store(
        self,
        memory_type: str,
        source_type: str,
        agent_name: str,
        topic_key: str,
        content: str,
        provenance: str,
        confidence: float = 0.8,
    ) -> int:
        if memory_type not in VALID_MEMORY_TYPES:
            raise ValueError(f"Invalid memory_type: {memory_type}")
        if source_type not in VALID_SOURCE_TYPES:
            raise ValueError(f"Invalid source_type: {source_type}")
        ts = time.strftime("%Y-%m-%d %H:%M:%S")
        conn = get_connection(self.db_path)
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO cognitive_memories "
                "(memory_type, source_type, agent_name, topic_key, content, provenance, confidence, version, timestamp) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)",
                (memory_type, source_type, agent_name, topic_key, content, provenance, float(confidence), ts),
            )
            mem_id = cur.lastrowid
            conn.execute(
                "INSERT INTO agent_memory (agent_name, knowledge_key, content, timestamp) VALUES (?, ?, ?, ?)",
                (agent_name, f"{source_type}:{topic_key}", content, ts),
            )
            conn.commit()
            return mem_id
        finally:
            conn.close()

    def recall(
        self,
        query: str,
        verified_only: bool = False,
        memory_type: Optional[str] = None,
        limit: int = 10,
    ) -> List[dict]:
        clauses = ["(topic_key LIKE ? OR content LIKE ?)"]
        params: list = [f"%{query}%", f"%{query}%"]
        if verified_only:
            clauses.append("source_type = 'VERIFIED_FACT'")
        if memory_type:
            clauses.append("memory_type = ?")
            params.append(memory_type)
        params.append(int(limit))

        sql = (
            "SELECT id, memory_type, source_type, agent_name, topic_key, content, provenance, confidence, timestamp "
            f"FROM cognitive_memories WHERE {' AND '.join(clauses)} ORDER BY id DESC LIMIT ?"
        )
        conn = get_connection(self.db_path)
        try:
            rows = conn.execute(sql, params).fetchall()
        finally:
            conn.close()

        return [
            {
                "id": r[0],
                "memory_type": r[1],
                "source_type": r[2],
                "agent_name": r[3],
                "topic_key": r[4],
                "content": r[5],
                "provenance": r[6],
                "confidence": r[7],
                "timestamp": r[8],
            }
            for r in rows
        ]

    def recall_relevant(self, query: str, include_synthetic: bool = False, limit: int = 4) -> List[dict]:
        """Keyword + epistemic-weighted retrieval prioritizing VERIFIED_FACT over MODEL_OUTPUT."""
        stopwords = {"the", "and", "for", "with", "that", "this", "what", "why", "how", "are", "was", "from", "into", "your", "about", "state", "check"}
        tokens = {
            w for w in re.findall(r"[a-zA-Z0-9ก-๙_]{2,}", query.lower())
            if w not in stopwords
        }
        epistemic_bonus = {
            "VERIFIED_FACT": 1.5,
            "OBSERVATION": 0.5,
            "MODEL_OUTPUT": 0.2,
            "SYNTHETIC_DREAM": 0.0,
        }
        candidates = self.recall("", verified_only=False, limit=60)
        scored: list[tuple[float, dict]] = []
        for entry in candidates:
            if not include_synthetic and entry["source_type"] == "SYNTHETIC_DREAM":
                continue
            haystack = f"{entry['topic_key']} {entry['content']}".lower()
            hits = sum(1 for tok in tokens if tok in haystack)
            if hits > 0 or entry["source_type"] == "VERIFIED_FACT":
                score = (hits * 2.0) + epistemic_bonus.get(entry["source_type"], 0.0) + (float(entry["confidence"]) * 0.5)
                scored.append((score, entry))
        scored.sort(key=lambda item: (item[0], item[1]["id"]), reverse=True)
        return [item[1] for item in scored[:int(limit)]]

    def consolidate_recent_tasks(self, max_tasks: int = 5) -> Optional[dict]:
        """Consolidate completed tasks once per unique task provenance."""
        with self._consolidation_lock:
            conn = get_connection(self.db_path)
            try:
                rows = conn.execute(
                    "SELECT task_id, agent_name, task_payload, status FROM task_queue "
                    "WHERE status = 'COMPLETED' "
                    "ORDER BY task_id DESC LIMIT ?",
                    (int(max_tasks),),
                ).fetchall()
            finally:
                conn.close()

            if not rows:
                return None

            task_ids = ",".join(str(row[0]) for row in rows)
            provenance = f"dream_from_tasks:{task_ids}"
            insight = f"Consolidated {len(rows)} recently completed tasks."
            raw_text = " | ".join(
                f"#{row[0]}[{row[3]}]:{row[2][:60]}" for row in rows
            )
            ratio = round(
                max(len(raw_text) / max(len(insight), 1), 1.0), 2
            )

            # Skip a task set that has already been consolidated.
            conn = get_connection(self.db_path)
            try:
                existing = conn.execute(
                    "SELECT id FROM cognitive_memories "
                    "WHERE source_type = 'SYNTHETIC_DREAM' "
                    "AND topic_key = 'nightly_task_consolidation' "
                    "AND provenance = ? "
                    "ORDER BY id ASC LIMIT 1",
                    (provenance,),
                ).fetchone()
            finally:
                conn.close()

            if existing:
                return {
                    "memory_id": existing[0],
                    "insight": insight,
                    "compression_ratio": ratio,
                    "already_consolidated": True,
                }

            ts = time.strftime("%Y-%m-%d %H:%M:%S")
            mem_id = self.store(
                memory_type="SEMANTIC",
                source_type="SYNTHETIC_DREAM",
                agent_name="Khepri-Memory-Architect",
                topic_key="nightly_task_consolidation",
                content=insight,
                provenance=provenance,
                confidence=0.72,
            )

            conn = get_connection(self.db_path)
            try:
                conn.execute(
                    "INSERT INTO active_dream_logs "
                    "(agent_name, synthesized_insight, compression_ratio, timestamp) "
                    "VALUES (?, ?, ?, ?)",
                    ("Khepri-Memory-Architect", insight, ratio, ts),
                )
                conn.commit()
            finally:
                conn.close()

            return {
                "memory_id": mem_id,
                "insight": insight,
                "compression_ratio": ratio,
                "already_consolidated": False,
            }

