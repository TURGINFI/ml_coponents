"""
PDF Parser Module
Extracts text from PDFs with OCR fallback for scanned documents.
"""

import PyPDF2
import pdfplumber
import pytesseract
from PIL import Image
import io
from typing import List, Optional
from pathlib import Path
from loguru import logger

from src.stores.document_store import Section, DocumentRecord, SourceType, AudienceTag
from src.utils.hashing import generate_stable_hash


class PDFParser:
    """
    Parser for PDF documents with text extraction and OCR fallback.
    """
    
    def __init__(self, use_ocr: bool = True):
        self.use_ocr = use_ocr
        self.extraction_quality = 0.0
    
    def parse(self, pdf_path: str, source_url: str, source_org: str = "thl") -> DocumentRecord:
        """
        Parse PDF file into a DocumentRecord.
        
        Args:
            pdf_path: Path to PDF file
            source_url: URL of the source
            source_org: Organization name
            
        Returns:
            DocumentRecord with extracted content and metadata
        """
        pdf_path = Path(pdf_path)
        
        if not pdf_path.exists():
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")
        
        # Try text extraction first
        content_text, sections = self._extract_text_with_pdfplumber(pdf_path)
        
        # If extraction quality is low, try OCR
        if len(content_text.strip()) < 100 and self.use_ocr:
            logger.info(f"Low text extraction quality, attempting OCR for {pdf_path}")
            content_text, sections = self._extract_text_with_ocr(pdf_path)
        
        # Calculate extraction quality
        self.extraction_quality = min(1.0, len(content_text) / 1000)  # Normalize
        
        # Generate stable hash
        doc_id = generate_stable_hash(content_text + source_url)
        
        # Determine audience tags
        audience_tags = self._determine_audience_tags(content_text)
        
        # Create document record
        doc = DocumentRecord(
            doc_id=doc_id,
            source_org=source_org,
            source_url=source_url,
            source_type=SourceType.PDF,
            title=pdf_path.stem,
            language="FI",  # Default, can be improved with language detection
            retrieved_at=__import__('datetime').datetime.now(),
            version="1.0",
            checksum=generate_stable_hash(content_text),
            license="CC BY 4.0",
            usage_rights="Open data license",
            content_text=content_text,
            sections=sections,
            audience_tags=audience_tags
        )
        
        return doc
    
    def _extract_text_with_pdfplumber(self, pdf_path: Path) -> tuple:
        """Extract text using pdfplumber for better structure preservation."""
        content_parts = []
        sections = []
        current_heading = "Introduction"
        current_anchor = "#introduction"
        current_content = []
        
        try:
            with pdfplumber.open(pdf_path) as pdf:
                for page_num, page in enumerate(pdf.pages, 1):
                    text = page.extract_text()
                    if text:
                        # Process page text to identify sections
                        lines = text.split('\n')
                        for line in lines:
                            line = line.strip()
                            if not line:
                                continue
                            
                            # Heuristic: lines that are short and uppercase might be headings
                            if len(line) < 100 and (line.isupper() or line.startswith(('1.', '2.', '3.', '4.', '5.', '6.', '7.', '8.', '9.', '10.'))):
                                # Save previous section
                                if current_content:
                                    section_content = '\n'.join(current_content)
                                    sections.append(Section(
                                        heading=current_heading,
                                        anchor=current_anchor,
                                        content=section_content,
                                        page_number=page_num
                                    ))
                                    content_parts.append(section_content)
                                
                                current_heading = line
                                current_anchor = f"#page-{page_num}-{self._slugify(line)}"
                                current_content = []
                            else:
                                current_content.append(line)
        
        except Exception as e:
            logger.error(f"Error extracting text with pdfplumber: {e}")
            # Fallback to PyPDF2
            return self._extract_text_with_pypdf2(pdf_path)
        
        # Save last section
        if current_content:
            section_content = '\n'.join(current_content)
            sections.append(Section(
                heading=current_heading,
                anchor=current_anchor,
                content=section_content
            ))
            content_parts.append(section_content)
        
        full_content = '\n\n'.join(content_parts)
        return full_content, sections
    
    def _extract_text_with_pypdf2(self, pdf_path: Path) -> tuple:
        """Fallback text extraction using PyPDF2."""
        content_parts = []
        sections = []
        
        try:
            with open(pdf_path, 'rb') as f:
                reader = PyPDF2.PdfReader(f)
                for page_num, page in enumerate(reader.pages, 1):
                    text = page.extract_text()
                    if text:
                        content_parts.append(text)
                        sections.append(Section(
                            heading=f"Page {page_num}",
                            anchor=f"#page-{page_num}",
                            content=text,
                            page_number=page_num
                        ))
        except Exception as e:
            logger.error(f"Error extracting text with PyPDF2: {e}")
            return "", []
        
        full_content = '\n\n'.join(content_parts)
        return full_content, sections
    
    def _extract_text_with_ocr(self, pdf_path: Path) -> tuple:
        """Extract text using OCR for scanned PDFs."""
        try:
            import fitz  # PyMuPDF
        except ImportError:
            logger.warning("PyMuPDF not installed, OCR fallback unavailable")
            return "", []
        
        content_parts = []
        sections = []
        
        try:
            doc = fitz.open(pdf_path)
            for page_num in range(len(doc)):
                page = doc[page_num]
                pix = page.get_pixmap()
                img = Image.open(io.BytesIO(pix.tobytes("png")))
                
                # OCR
                text = pytesseract.image_to_string(img, lang='fin+eng')
                if text.strip():
                    content_parts.append(text)
                    sections.append(Section(
                        heading=f"Page {page_num + 1} (OCR)",
                        anchor=f"#page-{page_num + 1}-ocr",
                        content=text,
                        page_number=page_num + 1
                    ))
            
            doc.close()
        except Exception as e:
            logger.error(f"Error during OCR extraction: {e}")
            return "", []
        
        full_content = '\n\n'.join(content_parts)
        return full_content, sections
    
    def _determine_audience_tags(self, content: str):
        """Determine audience tags based on content analysis."""
        tags = []
        content_lower = content.lower()
        
        patient_indicators = ['potilas', 'itsehoito', 'ehkäisy', 'prevention', 'self-care', 'patient']
        if any(indicator in content_lower for indicator in patient_indicators):
            tags.append(AudienceTag.PATIENT)
        
        professional_indicators = ['diagnoosi', 'hoito', 'lääkitys', 'diagnosis', 'treatment', 'medication', 'clinical']
        if any(indicator in content_lower for indicator in professional_indicators):
            tags.append(AudienceTag.PROFESSIONAL)
            tags.append(AudienceTag.DOCTOR)
        
        if not tags:
            tags = [AudienceTag.PATIENT, AudienceTag.PROFESSIONAL]
        
        return list(set(tags))
    
    def _slugify(self, text: str) -> str:
        """Convert text to URL-friendly slug."""
        import re
        text = text.lower()
        text = re.sub(r'[^\w\s-]', '', text)
        text = re.sub(r'[\s_-]+', '-', text)
        return text.strip('-')
