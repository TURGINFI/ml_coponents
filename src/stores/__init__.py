"""
Stores module - Document and Vector storage schemas.
"""

from .document_store import DocumentRecord, Section, Citation, SourceType, AudienceTag, QualityFlag
from .vector_store import ChunkRecord, ChunkMetadata
from .faiss_store import FAISSVectorStore

__all__ = [
    "DocumentRecord",
    "Section", 
    "Citation",
    "SourceType",
    "AudienceTag",
    "QualityFlag",
    "ChunkRecord",
    "ChunkMetadata",
    "FAISSVectorStore"
]
