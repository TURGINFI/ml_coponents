"""
Vector Store Schema
Defines the chunk record structure for embedding and retrieval.
"""

from typing import List, Optional

from pydantic import BaseModel, Field


class ChunkMetadata(BaseModel):
    """Metadata attached to each chunk for filtering and citation."""
    audience_tags: List[str] = Field(default_factory=list)
    topic_tags: List[str] = Field(default_factory=list)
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
    
