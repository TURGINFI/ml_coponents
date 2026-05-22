"""
Embedding Module
Generates embeddings for chunks using sentence transformers.
"""

import hashlib
from typing import List
import numpy as np
from loguru import logger

from src.stores.vector_store import ChunkRecord


class Embedder:
    """
    Generates embeddings for text chunks using sentence transformers.
    """
    
    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        """
        Initialize embedder.
        
        Args:
            model_name: Sentence transformer model name
        """
        self.model_name = model_name
        self.model = None
    
    def load_model(self):
        """Load the embedding model."""
        try:
            from sentence_transformers import SentenceTransformer
            self.model = SentenceTransformer(self.model_name)
            logger.info(f"Loaded embedding model: {self.model_name}")
        except Exception as exc:
            logger.warning(
                f"Could not load sentence-transformers model {self.model_name!r}: {exc}. "
                "Using deterministic mock embeddings."
            )
            self.model = None
    
    def embed_chunks(self, chunks: List[ChunkRecord]) -> List[ChunkRecord]:
        """
        Generate embeddings for a list of chunks.
        
        Args:
            chunks: List of ChunkRecords
            
        Returns:
            List of ChunkRecords with embeddings
        """
        if not chunks:
            return chunks
        
        if self.model is None:
            self.load_model()
        
        texts = [chunk.chunk_text for chunk in chunks]
        
        if self.model:
            embeddings = self.model.encode(texts)
            for i, chunk in enumerate(chunks):
                chunk.embedding = embeddings[i].tolist()
        else:
            # Mock embeddings for testing
            for chunk in chunks:
                chunk.embedding = self._mock_embedding(chunk.chunk_text)
        
        return chunks
    
    def _mock_embedding(self, text: str) -> List[float]:
        """Generate mock embedding for testing."""
        # Simple hash-based mock embedding (384 dimensions like MiniLM).
        # Python's built-in hash is randomized per process, so use SHA-256 for
        # repeatable tests and persisted fixtures.
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        seed = int.from_bytes(digest[:8], byteorder="big", signed=False)
        rng = np.random.default_rng(seed)
        return rng.standard_normal(384).tolist()
