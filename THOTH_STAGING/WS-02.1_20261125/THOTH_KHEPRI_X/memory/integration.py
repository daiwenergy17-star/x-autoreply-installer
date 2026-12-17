"""
T.H.O.T.H. KHEPRI-X
Cognitive Memory Integration v1.0

Connects Document Memory to Primary Memory.
Document retrieval never automatically creates verified facts.
"""

class CognitiveMemoryIntegration:
    """Bridge between Document Memory and Primary Memory."""

    def __init__(self, document_memory, primary_memory):
        if not callable(getattr(document_memory, "query_memory", None)):
            raise TypeError("Document Memory must provide query_memory().")

        if not callable(getattr(primary_memory, "store", None)):
            raise TypeError("Primary Memory must provide store().")

        self.document_memory = document_memory
        self.primary_memory = primary_memory

    def search_documents(self, query: str, top_k: int = 3) -> list[dict]:
        """Retrieve document chunks without changing either memory."""

        if not isinstance(query, str) or not query.strip():
            raise ValueError("Query must not be empty.")

        if not isinstance(top_k, int) or top_k < 1:
            raise ValueError("top_k must be a positive integer.")

        results = self.document_memory.query_memory(
            query.strip(), top_k=top_k
        )

        return [
            {
                **item,
                "memory_source": "DOCUMENT_MEMORY",
                "epistemic_status": "UNVERIFIED_DOCUMENT",
            }
            for item in results
        ]


    def recall_relevant(self, query: str, top_k: int = 3, **kwargs) -> list[dict]:
        """Alias for search_documents for compatibility with runtime_server.py."""
        return self.search_documents(query=query, top_k=top_k)

    def store_as_observation(
        self,
        document: dict,
        topic_key: str,
        agent_name: str = "Khepri-Document-Bridge",
        confidence: float = 0.5,
    ) -> int:
        """Explicitly transfer a document as OBSERVATION, never VERIFIED_FACT."""

        if not isinstance(document, dict):
            raise TypeError("document must be a dictionary.")

        required = ("id", "title", "content", "provenance")
        missing = [key for key in required if key not in document]

        if missing:
            raise ValueError(f"Missing document fields: {missing}")

        if not isinstance(topic_key, str) or not topic_key.strip():
            raise ValueError("topic_key must not be empty.")

        confidence = float(confidence)
        if not 0.0 <= confidence <= 1.0:
            raise ValueError("confidence must be between 0.0 and 1.0.")

        provenance = (
            f"document_memory:id={document['id']};"
            f"title={document['title']};"
            f"source={document['provenance']}"
        )

        return self.primary_memory.store(
            memory_type="SEMANTIC",
            source_type="OBSERVATION",
            agent_name=agent_name,
            topic_key=topic_key.strip(),
            content=str(document["content"]),
            provenance=provenance,
            confidence=confidence,
        )
