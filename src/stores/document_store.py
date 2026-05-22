"""
Document Store Schema
Defines the canonical document record structure for the RAG system.
"""

from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime
from enum import Enum


class SourceType(str, Enum):
    API = "api"
    HTML = "html"
    PDF = "pdf"
    TXT = "txt"
    DOCX = "docx"
    XLSX = "xlsx"
    CSV = "csv"
    XML = "xml"
    IMAGE = "image"


class AudienceTag(str, Enum):
    PATIENT = "patient"
    NURSE = "nurse"
    DOCTOR = "doctor"
    PROFESSIONAL = "professional"


class QualityFlag(str, Enum):
    HIGH_QUALITY = "high_quality"
    LOW_QUALITY = "low_quality"
    DEDUPE_MATCH = "dedupe_match"
    HIGH_BOILERPLATE = "high_boilerplate"
    PARSE_ERROR = "parse_error"


class Section(BaseModel):
    """Document section with anchor for citation."""
    heading: str
    anchor: str  # heading/page/url fragment
    content: str
    page_number: Optional[int] = None


class Citation(BaseModel):
    """Citation reference for traceability."""
    url: Optional[str] = None
    dataset_id: Optional[str] = None
    page_ref: Optional[int] = None
    source_org: Optional[str] = None


class DocumentRecord(BaseModel):
    """
    Canonical document record for the Document Store.
    Makes RAG traceable and auditable.
    """
    doc_id: str  # Stable hash
    source_org: str
    source_url: str
    source_type: SourceType
    title: str
    language: str  # FI/SV/EN
    published_at: Optional[datetime] = None
    retrieved_at: datetime
    version: str
    checksum: str
    license: str
    usage_rights: str
    jurisdiction: str = "FI/EU"
    content_text: str  # Clean extracted text
    sections: List[Section] = []
    citations: List[Citation] = []
    audience_tags: List[AudienceTag] = []
    quality_flags: List[QualityFlag] = []
    pii_risk: str = "low"  # Should be "low" for public corpora
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
