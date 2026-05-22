"""
Hashing utilities for generating stable document identifiers.
"""

import hashlib
from typing import Union


def generate_stable_hash(content: str) -> str:
    """
    Generate a stable hash for document identification.
    Uses SHA-256 for consistency and collision resistance.
    
    Args:
        content: String content to hash
        
    Returns:
        Hex digest string
    """
    if not content:
        return hashlib.sha256(b"").hexdigest()
    
    return hashlib.sha256(content.encode('utf-8')).hexdigest()


def generate_chunk_hash(doc_id: str, chunk_index: int) -> str:
    """
    Generate a stable hash for a chunk.
    
    Args:
        doc_id: Parent document ID
        chunk_index: Index of the chunk within the document
        
    Returns:
        Hex digest string
    """
    content = f"{doc_id}:chunk:{chunk_index}"
    return generate_stable_hash(content)
