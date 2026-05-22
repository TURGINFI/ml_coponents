"""
Chunking Module
Implements chunking strategy for RAG: guideline headings first, then size-based with overlap.
"""

from typing import List
from loguru import logger

from src.stores.document_store import DocumentRecord, Section
from src.stores.vector_store import ChunkRecord, ChunkMetadata
from src.utils.hashing import generate_chunk_hash


class Chunker:
    """
    Chunks documents for RAG retrieval.
    Strategy: Section-based first, then size-based with overlap.
    """
    
    def __init__(self, chunk_size: int = 500, chunk_overlap: int = 50):
        """
        Initialize chunker.
        
        Args:
            chunk_size: Maximum characters per chunk
            chunk_overlap: Overlap between consecutive chunks
        """
        if chunk_size <= 0:
            raise ValueError("chunk_size must be greater than zero")
        if chunk_overlap < 0:
            raise ValueError("chunk_overlap cannot be negative")
        if chunk_overlap >= chunk_size:
            raise ValueError("chunk_overlap must be smaller than chunk_size")

        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
    
    def chunk_document(self, doc: DocumentRecord) -> List[ChunkRecord]:
        """
        Chunk a document into retrieval-ready chunks.
        
        Args:
            doc: DocumentRecord to chunk
            
        Returns:
            List of ChunkRecords
        """
        chunks = []
        
        if doc.sections:
            # Section-based chunking first
            chunks = self._chunk_by_sections(doc)
        else:
            # Fallback to size-based chunking
            chunks = self._chunk_by_size(doc)
        
        # Apply overlap if needed
        if self.chunk_overlap > 0 and len(chunks) > 1:
            chunks = self._apply_overlap(chunks)
        
        logger.info(f"Created {len(chunks)} chunks from document {doc.doc_id}")
        return chunks
    
    def _chunk_by_sections(self, doc: DocumentRecord) -> List[ChunkRecord]:
        """Chunk document by its sections."""
        chunks = []
        chunk_index = 0
        
        for section in doc.sections:
            section_text = f"{section.heading}\n{section.content}"
            
            if len(section_text) <= self.chunk_size:
                # Section fits in one chunk
                chunk = self._create_chunk(
                    doc_id=doc.doc_id,
                    chunk_index=chunk_index,
                    chunk_text=section_text,
                    doc=doc,
                    section=section
                )
                chunks.append(chunk)
                chunk_index += 1
            else:
                # Section needs to be split
                sub_chunks = self._split_text(section_text, self.chunk_size)
                for i, sub_text in enumerate(sub_chunks):
                    chunk = self._create_chunk(
                        doc_id=doc.doc_id,
                        chunk_index=chunk_index,
                        chunk_text=sub_text,
                        doc=doc,
                        section=section
                    )
                    chunks.append(chunk)
                    chunk_index += 1
        
        return chunks
    
    def _chunk_by_size(self, doc: DocumentRecord) -> List[ChunkRecord]:
        """Chunk document by size when no sections available."""
        chunks = []
        chunk_index = 0
        
        sub_chunks = self._split_text(doc.content_text, self.chunk_size)
        for sub_text in sub_chunks:
            chunk = self._create_chunk(
                doc_id=doc.doc_id,
                chunk_index=chunk_index,
                chunk_text=sub_text,
                doc=doc
            )
            chunks.append(chunk)
            chunk_index += 1
        
        return chunks
    
    def _split_text(self, text: str, max_size: int) -> List[str]:
        """Split text into chunks of maximum size."""
        if len(text) <= max_size:
            return [text]
        
        chunks = []
        start = 0
        
        while start < len(text):
            end = start + max_size
            
            # Try to break at sentence boundary
            if end < len(text):
                # Look for sentence end
                sentence_end = text.rfind('.', start, end)
                if sentence_end > start + max_size * 0.5:  # Only if we're past halfway
                    end = sentence_end + 1
            
            chunks.append(text[start:end].strip())
            start = end

        return chunks
    
    def _apply_overlap(self, chunks: List[ChunkRecord]) -> List[ChunkRecord]:
        """Apply overlap between consecutive chunks."""
        if len(chunks) <= 1:
            return chunks
        
        overlapped_chunks = []
        
        for i, chunk in enumerate(chunks):
            if i == 0:
                overlapped_chunks.append(chunk)
                continue
            
            # Get overlap from previous chunk
            prev_chunk = chunks[i - 1]
            overlap_text = prev_chunk.chunk_text[-self.chunk_overlap:]
            
            # Prepend overlap to current chunk
            new_text = overlap_text + " " + chunk.chunk_text
            chunk.chunk_text = new_text
            overlapped_chunks.append(chunk)
        
        return overlapped_chunks
    
    def _create_chunk(self, doc_id: str, chunk_index: int, chunk_text: str, 
                     doc: DocumentRecord, section: Section = None) -> ChunkRecord:
        """Create a ChunkRecord with metadata."""
        chunk_id = generate_chunk_hash(doc_id, chunk_index)
        
        # Build citation anchor
        if section:
            citation_anchor = f"{doc.source_url}#{section.anchor}"
        else:
            citation_anchor = f"{doc.source_url}#chunk-{chunk_index}"
        
        metadata = ChunkMetadata(
            audience_tags=[tag.value for tag in doc.audience_tags],
            topic_tags=self._extract_topic_tags(chunk_text),
            reliability_tier="guideline" if doc.source_type.value in ['html', 'pdf'] else "open_statistics",
            citation_anchor=citation_anchor
        )
        
        return ChunkRecord(
            chunk_id=chunk_id,
            doc_id=doc_id,
            chunk_text=chunk_text,
            chunk_metadata=metadata
        )
    
    def _extract_topic_tags(self, text: str) -> List[str]:
        """Extract simple topic tags from text."""
        tags = []
        text_lower = text.lower()
        
        # Medical topic indicators
        topic_indicators = {
            'diabetes': ['diabetes', 'insuliini', 'glukoosi'],
            'hypertension': ['hypertension', 'verenpaine', 'blood pressure'],
            'asthma': ['asthma', 'hengitys', 'breathing'],
            'depression': ['depression', 'masennus', 'mood'],
            'vaccination': ['rokote', 'vaccination', 'immunization'],
            'infectious_disease': ['infektio', 'tartunta', 'infectious'],
            'icd10': ['icd', 'diagnosis', 'tautiluokitus']
        }
        
        for topic, keywords in topic_indicators.items():
            if any(kw in text_lower for kw in keywords):
                tags.append(topic)
        
        return tags
