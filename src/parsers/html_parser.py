"""
HTML Parser Module
Extracts content from HTML pages with boilerplate removal and heading preservation.
Designed for Käypä hoito guideline pages.
"""

from bs4 import BeautifulSoup
from typing import List, Dict, Optional
import re
from loguru import logger

from src.stores.document_store import Section, DocumentRecord, SourceType, AudienceTag
from src.utils.hashing import generate_stable_hash


class HTMLParser:
    """
    Parser for HTML content with boilerplate removal and structure preservation.
    """
    
    # Elements to remove as boilerplate
    BOILERPLATE_SELECTORS = [
        'nav', 'header', 'footer', 'script', 'style', 
        'noscript', 'iframe', 'form', 'button'
    ]
    
    # Elements that indicate content sections
    SECTION_SELECTORS = ['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'section', 'article', 'div.content']
    
    def __init__(self):
        self.extraction_quality = 0.0
    
    def parse(self, html_content: str, source_url: str, source_org: str = "kaypa_hoito") -> DocumentRecord:
        """
        Parse HTML content into a DocumentRecord.
        
        Args:
            html_content: Raw HTML string
            source_url: URL of the source
            source_org: Organization name
            
        Returns:
            DocumentRecord with extracted content and metadata
        """
        soup = BeautifulSoup(html_content, 'lxml')
        
        # Remove boilerplate elements
        self._remove_boilerplate(soup)
        
        # Extract title
        title = self._extract_title(soup)
        
        # Extract language
        language = self._extract_language(soup)
        
        # Extract main content
        content_text, sections = self._extract_content_and_sections(soup)
        
        # Calculate boilerplate ratio
        boilerplate_ratio = self._calculate_boilerplate_ratio(html_content, content_text)
        
        # Generate stable hash
        doc_id = generate_stable_hash(content_text + source_url)
        
        # Determine audience tags based on content
        audience_tags = self._determine_audience_tags(content_text)
        
        # Create document record
        doc = DocumentRecord(
            doc_id=doc_id,
            source_org=source_org,
            source_url=source_url,
            source_type=SourceType.HTML,
            title=title,
            language=language,
            retrieved_at=__import__('datetime').datetime.now(),
            version="1.0",
            checksum=generate_stable_hash(content_text),
            license="CC BY-NC-SA 4.0",
            usage_rights="Attribution-NonCommercial-ShareAlike 4.0 International",
            content_text=content_text,
            sections=sections,
            audience_tags=audience_tags
        )
        
        # Set extraction quality
        self.extraction_quality = 1.0 - boilerplate_ratio
        
        return doc
    
    def _remove_boilerplate(self, soup: BeautifulSoup) -> None:
        """Remove boilerplate elements from HTML."""
        for selector in self.BOILERPLATE_SELECTORS:
            for element in soup.select(selector):
                element.decompose()
    
    def _extract_title(self, soup: BeautifulSoup) -> str:
        """Extract page title."""
        title_tag = soup.find('title')
        if title_tag:
            return title_tag.get_text(strip=True)
        
        h1_tag = soup.find('h1')
        if h1_tag:
            return h1_tag.get_text(strip=True)
        
        return "Untitled Document"
    
    def _extract_language(self, soup: BeautifulSoup) -> str:
        """Extract document language."""
        html_tag = soup.find('html')
        if html_tag and html_tag.get('lang'):
            lang = html_tag['lang']
            if lang.startswith('fi'):
                return 'FI'
            elif lang.startswith('sv'):
                return 'SV'
            elif lang.startswith('en'):
                return 'EN'
        
        return 'FI'  # Default to Finnish
    
    def _extract_content_and_sections(self, soup: BeautifulSoup) -> tuple:
        """Extract main content and sections from HTML."""
        sections = []
        content_parts = []
        current_heading = "Introduction"
        current_anchor = "#introduction"
        current_content = []
        
        # Find main content area
        main_content = soup.find('main') or soup.find('article') or soup.find('div', class_='content') or soup.body
        
        if not main_content:
            main_content = soup
        
        for element in main_content.find_all(['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'ul', 'ol', 'table', 'div']):
            if element.name in ['h1', 'h2', 'h3', 'h4', 'h5', 'h6']:
                # Save previous section
                if current_content:
                    section_content = '\n'.join(current_content)
                    sections.append(Section(
                        heading=current_heading,
                        anchor=current_anchor,
                        content=section_content
                    ))
                    content_parts.append(section_content)
                
                # Start new section
                current_heading = element.get_text(strip=True)
                current_anchor = f"#{self._slugify(current_heading)}"
                current_content = []
            elif element.name in ['p', 'ul', 'ol']:
                text = element.get_text(strip=True)
                if text:
                    current_content.append(text)
        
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
    
    def _calculate_boilerplate_ratio(self, original_html: str, extracted_text: str) -> float:
        """Calculate ratio of boilerplate to content."""
        if not original_html or not extracted_text:
            return 1.0
        
        original_length = len(original_html)
        extracted_length = len(extracted_text)
        
        if original_length == 0:
            return 1.0
        
        # Higher ratio means more boilerplate
        ratio = 1.0 - (extracted_length / original_length)
        return max(0.0, min(1.0, ratio))
    
    def _determine_audience_tags(self, content: str) -> List[AudienceTag]:
        """Determine audience tags based on content analysis."""
        tags = []
        content_lower = content.lower()
        
        # Patient-friendly indicators
        patient_indicators = ['potilas', 'itsehoito', 'ehkäisy', 'prevention', 'self-care', 'patient']
        if any(indicator in content_lower for indicator in patient_indicators):
            tags.append(AudienceTag.PATIENT)
        
        # Professional indicators
        professional_indicators = ['diagnoosi', 'hoito', 'lääkitys', 'diagnosis', 'treatment', 'medication', 'clinical']
        if any(indicator in content_lower for indicator in professional_indicators):
            tags.append(AudienceTag.PROFESSIONAL)
            tags.append(AudienceTag.DOCTOR)
        
        # Default to both if unclear
        if not tags:
            tags = [AudienceTag.PATIENT, AudienceTag.PROFESSIONAL]
        
        return list(set(tags))  # Remove duplicates
    
    def _slugify(self, text: str) -> str:
        """Convert text to URL-friendly slug."""
        text = text.lower()
        text = re.sub(r'[^\w\s-]', '', text)
        text = re.sub(r'[\s_-]+', '-', text)
        return text.strip('-')
