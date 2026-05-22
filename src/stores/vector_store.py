"""
Vector Store Schema
Defines the chunk record structure for embedding and retrieval.
"""

from pydantic import BaseModel, Field
from typing import List, Optional
import numpy as np


class ChunkMetadata(BaseModel):
    """Metadata attached to each chunk for filtering and citation."""
    audience_tags: List[str] = []
    topic_tags: List[str] = []
    reliability_tier: str = "open_statistics"  # vs "guideline"
    citation_anchor: str  # URL + heading + page number


class ChunkRecord(BaseModel):
    """
    Vector store record for RAG retrieval.
    Each chunk is bounded-size with embedding and metadata.
    """
    chunk_id: str
    doc_id: str
    chunk_text: str
    embedding: Optional[List[float]] = None
    chunk_metadata: ChunkMetadata
    
    class Config:
        arbitrary_types_allowed = True
