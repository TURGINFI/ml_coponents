"""
FAISS Vector Store Implementation
Production-ready vector store using FAISS for efficient similarity search.
"""

import json
import numpy as np
from pathlib import Path
from typing import List, Optional, Tuple
from loguru import logger

try:
    import faiss
    FAISS_AVAILABLE = True
except ImportError:
    FAISS_AVAILABLE = False
    logger.warning("FAISS not installed. Install with: pip install faiss-cpu")

from src.stores.vector_store import ChunkRecord


class FAISSVectorStore:
    """
    FAISS-based vector store for efficient similarity search.
    Supports persistence and incremental updates.
    """
    
    def __init__(self, index_path: str = "data/vector_store", embedding_dim: int = 384):
        """
        Initialize FAISS vector store.
        
        Args:
            index_path: Directory to store index and metadata
            embedding_dim: Dimension of embeddings
        """
        self.index_path = Path(index_path)
        self.index_path.mkdir(parents=True, exist_ok=True)
        
        self.embedding_dim = embedding_dim
        self.index = None
        self.chunks = []  # Metadata for each vector
        self.id_map = {}  # chunk_id -> index position
        
        if FAISS_AVAILABLE:
            self._init_index()
        else:
            logger.error("FAISS not available. Cannot initialize vector store.")
    
    def _init_index(self):
        """Initialize FAISS index."""
        # Use IndexFlatL2 for exact search (good for small-medium datasets)
        self.index = faiss.IndexFlatL2(self.embedding_dim)
        logger.info(f"Initialized FAISS index with dimension {self.embedding_dim}")
    
    def add_chunks(self, chunks: List[ChunkRecord]):
        """
        Add chunks to the vector store.
        
        Args:
            chunks: List of ChunkRecords with embeddings
        """
        if not FAISS_AVAILABLE:
            logger.error("FAISS not available")
            return
        
        embeddings = []
        for chunk in chunks:
            if chunk.embedding is None:
                logger.warning(f"Chunk {chunk.chunk_id} has no embedding, skipping")
                continue
            
            embeddings.append(chunk.embedding)
            self.chunks.append(chunk)
            self.id_map[chunk.chunk_id] = len(self.chunks) - 1
        
        if embeddings:
            embeddings_array = np.array(embeddings).astype('float32')
            self.index.add(embeddings_array)
            logger.info(f"Added {len(embeddings)} chunks to FAISS index")
    
    def search(self, query_embedding: List[float], top_k: int = 5) -> List[Tuple[ChunkRecord, float]]:
        """
        Search for similar chunks.
        
        Args:
            query_embedding: Query embedding vector
            top_k: Number of results to return
            
        Returns:
            List of (chunk, distance) tuples
        """
        if not FAISS_AVAILABLE:
            logger.error("FAISS not available")
            return []
        
        if self.index is None or self.index.ntotal == 0:
            logger.warning("Vector store is empty")
            return []
        
        query_array = np.array([query_embedding]).astype('float32')
        distances, indices = self.index.search(query_array, top_k)
        
        results = []
        for i, idx in enumerate(indices[0]):
            if idx == -1:  # FAISS returns -1 for empty slots
                continue
            
            chunk = self.chunks[idx]
            distance = float(distances[0][i])
            results.append((chunk, distance))
        
        return results
    
    def search_with_filter(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        audience_filter: Optional[str] = None
    ) -> List[Tuple[ChunkRecord, float]]:
        """
        Search with metadata filtering.
        
        Args:
            query_embedding: Query embedding vector
            top_k: Number of results to return
            audience_filter: Filter by audience tag (e.g., 'patient', 'professional')
            
        Returns:
            List of (chunk, distance) tuples
        """
        results = self.search(query_embedding, top_k * 2)  # Get more results for filtering
        
        if audience_filter:
            results = [
                (chunk, distance)
                for chunk, distance in results
                if audience_filter in chunk.chunk_metadata.audience_tags
            ]
        
        return results[:top_k]
    
    def remove_chunk(self, chunk_id: str) -> bool:
        """
        Remove a chunk from the store.
        Note: FAISS doesn't support deletion, so we rebuild the index.
        
        Args:
            chunk_id: ID of chunk to remove
            
        Returns:
            True if chunk was found and removed
        """
        if chunk_id not in self.id_map:
            return False
        
        # Remove from metadata
        idx = self.id_map.pop(chunk_id)
        self.chunks.pop(idx)
        
        # Rebuild index
        self._rebuild_index()
        
        logger.info(f"Removed chunk {chunk_id} from vector store")
        return True
    
    def _rebuild_index(self):
        """Rebuild FAISS index from metadata."""
        if not FAISS_AVAILABLE:
            return
        
        self._init_index()
        self.id_map = {}
        
        embeddings = []
        indexed_chunks = []
        for chunk in self.chunks:
            if chunk.embedding:
                embeddings.append(chunk.embedding)
                self.id_map[chunk.chunk_id] = len(indexed_chunks)
                indexed_chunks.append(chunk)

        self.chunks = indexed_chunks
        
        if embeddings:
            embeddings_array = np.array(embeddings).astype('float32')
            self.index.add(embeddings_array)
    
    def save(self):
        """Save index and metadata to disk."""
        if not FAISS_AVAILABLE:
            logger.error("FAISS not available")
            return
        
        # Save FAISS index
        index_file = self.index_path / "vector_index.faiss"
        faiss.write_index(self.index, str(index_file))
        
        # Save chunk metadata
        metadata_file = self.index_path / "chunks_metadata.json"
        chunks_data = []
        for chunk in self.chunks:
            chunk_dict = chunk.model_dump(mode="json")
            chunks_data.append(chunk_dict)
        
        with open(metadata_file, 'w', encoding='utf-8') as f:
            json.dump(chunks_data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"Saved FAISS index to {index_file}")
        logger.info(f"Saved {len(self.chunks)} chunk metadata to {metadata_file}")
    
    def load(self):
        """Load index and metadata from disk."""
        if not FAISS_AVAILABLE:
            logger.error("FAISS not available")
            return
        
        index_file = self.index_path / "vector_index.faiss"
        metadata_file = self.index_path / "chunks_metadata.json"
        
        if not index_file.exists() or not metadata_file.exists():
            logger.warning("No saved index found")
            return
        
        # Load FAISS index
        self.index = faiss.read_index(str(index_file))
        
        # Load chunk metadata
        with open(metadata_file, 'r', encoding='utf-8') as f:
            chunks_data = json.load(f)
        
        self.chunks = []
        self.id_map = {}
        for i, chunk_dict in enumerate(chunks_data):
            chunk = ChunkRecord(**chunk_dict)
            self.chunks.append(chunk)
            self.id_map[chunk.chunk_id] = i
        
        logger.info(f"Loaded FAISS index with {self.index.ntotal} vectors")
        logger.info(f"Loaded {len(self.chunks)} chunk metadata")
    
    def get_stats(self) -> dict:
        """Get vector store statistics."""
        return {
            'total_vectors': self.index.ntotal if self.index else 0,
            'total_chunks': len(self.chunks),
            'embedding_dim': self.embedding_dim,
            'index_type': 'IndexFlatL2' if FAISS_AVAILABLE else 'N/A'
        }
