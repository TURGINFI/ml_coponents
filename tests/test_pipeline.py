"""
Tests for the Medical Assistant MVP ingestion pipeline.
"""

import pytest
import json
from pathlib import Path
from datetime import datetime

from src.stores.document_store import DocumentRecord, SourceType, AudienceTag
from src.stores.vector_store import ChunkRecord, ChunkMetadata
from src.registry.source_registry import SourceRegistry
from src.parsers.html_parser import HTMLParser
from src.utils.hashing import generate_stable_hash, generate_chunk_hash
from src.utils.pii_scanner import PIIScanner
from src.ingestion.chunker import Chunker
from src.ingestion.orchestrator import IngestionOrchestrator
from src.quality.quality_gates import QualityGates


class TestDocumentStore:
    """Tests for document store schema."""
    
    def test_document_record_creation(self):
        """Test creating a DocumentRecord."""
        doc = DocumentRecord(
            doc_id="test123",
            source_org="test_org",
            source_url="https://example.com",
            source_type=SourceType.HTML,
            title="Test Document",
            language="FI",
            retrieved_at=datetime.now(),
            version="1.0",
            checksum="abc123",
            license="CC BY 4.0",
            usage_rights="Open license",
            content_text="Test content"
        )
        
        assert doc.doc_id == "test123"
        assert doc.source_org == "test_org"
        assert doc.language == "FI"
        assert doc.pii_risk == "low"
    
    def test_document_with_sections(self):
        """Test DocumentRecord with sections."""
        from src.stores.document_store import Section
        
        doc = DocumentRecord(
            doc_id="test123",
            source_org="test_org",
            source_url="https://example.com",
            source_type=SourceType.HTML,
            title="Test Document",
            language="FI",
            retrieved_at=datetime.now(),
            version="1.0",
            checksum="abc123",
            license="CC BY 4.0",
            usage_rights="Open license",
            content_text="Test content",
            sections=[
                Section(heading="Introduction", anchor="#intro", content="Intro content")
            ]
        )
        
        assert len(doc.sections) == 1
        assert doc.sections[0].heading == "Introduction"


class TestSourceRegistry:
    """Tests for source registry."""
    
    def test_load_registry(self):
        """Test loading source registry from YAML."""
        registry_path = Path("config/source_registry.yaml")
        
        if registry_path.exists():
            registry = SourceRegistry.from_yaml(str(registry_path))
            
            assert len(registry.sources) > 0
            assert registry.policy.pii_scan_required is True
            assert registry.quality.min_extraction_quality > 0
    
    def test_get_source_by_id(self):
        """Test getting source by ID."""
        registry_path = Path("config/source_registry.yaml")
        
        if registry_path.exists():
            registry = SourceRegistry.from_yaml(str(registry_path))
            
            thl_source = registry.get_source_by_id("thl_open_data")
            assert thl_source is not None
            assert thl_source.tier == 1


class TestHTMLParser:
    """Tests for HTML parser."""
    
    def test_parse_simple_html(self):
        """Test parsing simple HTML."""
        parser = HTMLParser()
        
        html = """
        <html lang="fi">
        <head><title>Test Page</title></head>
        <body>
            <h1>Main Heading</h1>
            <p>First paragraph content.</p>
            <h2>Section Two</h2>
            <p>Second paragraph content.</p>
        </body>
        </html>
        """
        
        doc = parser.parse(html, "https://example.com")
        
        assert doc.title == "Test Page"
        assert doc.language == "FI"
        assert len(doc.sections) >= 1
        assert "First paragraph content" in doc.content_text
        assert doc.sections[0].heading == "Main Heading"
    
    def test_boilerplate_removal(self):
        """Test boilerplate element removal."""
        parser = HTMLParser()
        
        html = """
        <html>
        <body>
            <nav>Navigation</nav>
            <main>
                <p>Main content</p>
            </main>
            <footer>Footer</footer>
            <script>alert('test')</script>
        </body>
        </html>
        """
        
        doc = parser.parse(html, "https://example.com")
        
        assert "Navigation" not in doc.content_text
        assert "Footer" not in doc.content_text
        assert "Main content" in doc.content_text


class TestPIIScanner:
    """Tests for PII scanner."""
    
    def test_scan_clean_text(self):
        """Test scanning text without PII."""
        scanner = PIIScanner()
        
        text = "This is a clean medical guideline about diabetes treatment."
        result = scanner.scan_text(text)
        
        assert result['pii_risk'] == 'low'
        assert result['risk_score'] == 0.0
    
    def test_scan_email(self):
        """Test scanning text with email."""
        scanner = PIIScanner()
        
        text = "Contact us at test@example.com for more information."
        result = scanner.scan_text(text)
        
        assert 'email' in result['patterns_matched']
        assert result['pii_risk'] in ['medium', 'high']
    
    def test_scan_phone(self):
        """Test scanning text with phone number."""
        scanner = PIIScanner()
        
        text = "Call +358401234567 for appointments."
        result = scanner.scan_text(text)
        
        assert 'phone_fi' in result['patterns_matched']


class TestChunker:
    """Tests for chunker."""
    
    def test_chunk_by_sections(self):
        """Test chunking by sections."""
        from src.stores.document_store import Section
        
        doc = DocumentRecord(
            doc_id="test123",
            source_org="test",
            source_url="https://example.com",
            source_type=SourceType.HTML,
            title="Test",
            language="FI",
            retrieved_at=datetime.now(),
            version="1.0",
            checksum="abc",
            license="CC BY 4.0",
            usage_rights="Open",
            content_text="Section 1\n\nSection 2",
            sections=[
                Section(heading="Section 1", anchor="#s1", content="Content 1"),
                Section(heading="Section 2", anchor="#s2", content="Content 2")
            ],
            audience_tags=[AudienceTag.PATIENT]
        )
        
        chunker = Chunker(chunk_size=500, chunk_overlap=50)
        chunks = chunker.chunk_document(doc)
        
        assert len(chunks) >= 2
        assert chunks[0].doc_id == "test123"
    
    def test_chunk_with_overlap(self):
        """Test chunking with overlap."""
        doc = DocumentRecord(
            doc_id="test123",
            source_org="test",
            source_url="https://example.com",
            source_type=SourceType.HTML,
            title="Test",
            language="FI",
            retrieved_at=datetime.now(),
            version="1.0",
            checksum="abc",
            license="CC BY 4.0",
            usage_rights="Open",
            content_text="A" * 1000,
            audience_tags=[AudienceTag.PATIENT]
        )
        
        chunker = Chunker(chunk_size=300, chunk_overlap=50)
        chunks = chunker.chunk_document(doc)
        
        assert len(chunks) > 1
        # Check overlap exists
        if len(chunks) > 1:
            assert chunks[1].chunk_text.startswith(chunks[0].chunk_text[-50:])


class TestQualityGates:
    """Tests for quality gates."""
    
    def test_quality_check_pass(self):
        """Test quality check passing."""
        doc = DocumentRecord(
            doc_id="test123",
            source_org="test",
            source_url="https://example.com",
            source_type=SourceType.HTML,
            title="Test",
            language="FI",
            retrieved_at=datetime.now(),
            version="1.0",
            checksum="abc",
            license="CC BY 4.0",
            usage_rights="Open",
            content_text="A" * 200,
            sections=[],
            audience_tags=[AudienceTag.PATIENT]
        )
        
        gates = QualityGates()
        results = gates.run_all_checks(doc)
        
        # Should pass basic checks
        assert results['doc_id'] == "test123"
    
    def test_quality_check_fail_empty_content(self):
        """Test quality check failing on empty content."""
        doc = DocumentRecord(
            doc_id="test123",
            source_org="test",
            source_url="https://example.com",
            source_type=SourceType.HTML,
            title="Test",
            language="FI",
            retrieved_at=datetime.now(),
            version="1.0",
            checksum="abc",
            license="CC BY 4.0",
            usage_rights="Open",
            content_text="",
            audience_tags=[AudienceTag.PATIENT]
        )
        
        gates = QualityGates()
        results = gates.run_all_checks(doc)
        
        assert results['extraction_quality'] is False


class TestIngestionOrchestrator:
    """Tests for ingestion orchestrator."""
    
    def test_ingest_html(self):
        """Test HTML ingestion through orchestrator."""
        orchestrator = IngestionOrchestrator(
            source_registry_path="config/source_registry.yaml",
            output_dir="data/test_output"
        )
        
        html = """
        <html lang="fi">
        <head><title>Test</title></head>
        <body>
            <h1>Test Heading</h1>
            <p>Test content for ingestion pipeline.</p>
        </body>
        </html>
        """
        
        doc = orchestrator.ingest_html(html, "https://example.com")
        
        assert doc.doc_id is not None
        assert len(orchestrator.document_store) == 1
        assert len(orchestrator.vector_store) > 0
    
    def test_ingestion_report(self):
        """Test ingestion report generation."""
        orchestrator = IngestionOrchestrator(
            source_registry_path="config/source_registry.yaml",
            output_dir="data/test_output"
        )
        
        report = orchestrator.get_ingestion_report()
        
        assert 'documents_ingested' in report
        assert 'chunks_created' in report
        assert 'pii_risk_summary' in report


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
