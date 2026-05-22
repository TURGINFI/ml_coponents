"""
Ingestion Orchestrator Module
Coordinates the full ingestion pipeline: fetch → extract → normalize → clean → scan → chunk → embed → index
"""

from typing import List, Optional
from pathlib import Path
from loguru import logger
from datetime import datetime

from src.registry.source_registry import SourceRegistry
from src.stores.document_store import DocumentRecord
from src.stores.vector_store import ChunkRecord
from src.parsers.html_parser import HTMLParser
from src.parsers.pdf_parser import PDFParser
from src.parsers.thl_api_adapter import THLAPIAdapter
from src.parsers.spreadsheet_parser import SpreadsheetParser
from src.ingestion.chunker import Chunker
from src.ingestion.embedder import Embedder
from src.utils.pii_scanner import PIIScanner
from src.utils.hashing import generate_stable_hash


class IngestionOrchestrator:
    """
    Orchestrates the complete data ingestion pipeline.
    """
    
    def __init__(self, source_registry_path: str, output_dir: str = "data"):
        """
        Initialize orchestrator.
        
        Args:
            source_registry_path: Path to source registry YAML
            output_dir: Directory for output data
        """
        self.registry = SourceRegistry.from_yaml(source_registry_path)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize components
        self.html_parser = HTMLParser()
        self.pdf_parser = PDFParser()
        self.thl_adapter = THLAPIAdapter()
        self.spreadsheet_parser = SpreadsheetParser()
        self.chunker = Chunker()
        self.embedder = Embedder()
        self.pii_scanner = PIIScanner(risk_threshold=self.registry.quality.pii_risk_threshold)
        
        # Storage
        self.document_store = []
        self.vector_store = []
    
    def ingest_html_file(self, file_path: str, source_url: str = None, source_org: str = None) -> DocumentRecord:
        """
        Ingest HTML file directly from disk.
        
        Args:
            file_path: Path to HTML file
            source_url: Source URL (extracted from filename if not provided)
            source_org: Source organization (auto-detected from path if not provided)
            
        Returns:
            DocumentRecord
        """
        file_path = Path(file_path)
        
        if not file_path.exists():
            raise FileNotFoundError(f"HTML file not found: {file_path}")
        
        # Read HTML content
        with open(file_path, 'r', encoding='utf-8') as f:
            html_content = f.read()
        
        # Auto-detect source_org from path if not provided
        if source_org is None:
            path_parts = file_path.parts
            if 'kaypahoito' in str(file_path).lower():
                source_org = 'kaypa_hoito'
            elif 'thl' in str(file_path).lower():
                source_org = 'thl'
            else:
                source_org = 'unknown'
        
        # Auto-generate source_url from filename if not provided
        if source_url is None:
            source_url = f"file://{file_path.absolute()}"
        
        logger.info(f"Ingesting HTML file: {file_path}")
        return self.ingest_html(html_content, source_url, source_org)
    
    def ingest_file(self, file_path: str, source_url: str = None, source_org: str = None) -> DocumentRecord:
        """
        Auto-detect file type and ingest through appropriate parser.
        
        Args:
            file_path: Path to file
            source_url: Source URL (auto-generated if not provided)
            source_org: Source organization (auto-detected if not provided)
            
        Returns:
            DocumentRecord
        """
        file_path = Path(file_path)
        
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        suffix = file_path.suffix.lower()
        
        if source_url is None:
            source_url = f"file://{file_path.absolute()}"
        
        if suffix in ['.html', '.htm']:
            return self.ingest_html_file(file_path, source_url, source_org)
        elif suffix == '.pdf':
            return self.ingest_pdf(file_path, source_url, source_org)
        elif suffix in ['.csv', '.xlsx', '.xls']:
            return self.ingest_spreadsheet(file_path, source_url, source_org)
        else:
            raise ValueError(f"Unsupported file type: {suffix}")
    
    def ingest_html(self, html_content: str, source_url: str, source_org: str = "kaypa_hoito") -> DocumentRecord:
        """
        Ingest HTML content through the pipeline.
        
        Args:
            html_content: Raw HTML string
            source_url: Source URL
            source_org: Source organization
            
        Returns:
            DocumentRecord
        """
        logger.info(f"Ingesting HTML from {source_url}")
        
        # Stage 1: Parse & Extract
        doc = self.html_parser.parse(html_content, source_url, source_org)
        
        # Stage 4: Risk Scan
        scan_result = self.pii_scanner.scan_text(doc.content_text)
        doc.pii_risk = scan_result['pii_risk']
        
        if scan_result['pii_risk'] == 'high':
            logger.warning(f"High PII risk detected for {source_url}")
        
        # Stage 5: Chunk
        chunks = self.chunker.chunk_document(doc)
        
        # Stage 6: Embed
        chunks = self.embedder.embed_chunks(chunks)
        
        # Store
        self.document_store.append(doc)
        self.vector_store.extend(chunks)
        
        logger.info(f"Successfully ingested HTML: {doc.doc_id}")
        return doc
    
    def ingest_pdf(self, pdf_path: str, source_url: str, source_org: str = "thl") -> DocumentRecord:
        """
        Ingest PDF file through the pipeline.
        
        Args:
            pdf_path: Path to PDF file
            source_url: Source URL
            source_org: Source organization
            
        Returns:
            DocumentRecord
        """
        logger.info(f"Ingesting PDF from {pdf_path}")
        
        # Stage 1: Parse & Extract
        doc = self.pdf_parser.parse(pdf_path, source_url, source_org)
        
        # Stage 4: Risk Scan
        scan_result = self.pii_scanner.scan_text(doc.content_text)
        doc.pii_risk = scan_result['pii_risk']
        
        # Stage 5: Chunk
        chunks = self.chunker.chunk_document(doc)
        
        # Stage 6: Embed
        chunks = self.embedder.embed_chunks(chunks)
        
        # Store
        self.document_store.append(doc)
        self.vector_store.extend(chunks)
        
        logger.info(f"Successfully ingested PDF: {doc.doc_id}")
        return doc
    
    def ingest_spreadsheet(self, file_path: str, source_url: str, source_org: str = "thl") -> DocumentRecord:
        """
        Ingest CSV/XLSX file through the pipeline.
        
        Args:
            file_path: Path to file
            source_url: Source URL
            source_org: Source organization
            
        Returns:
            DocumentRecord
        """
        logger.info(f"Ingesting spreadsheet from {file_path}")
        
        # Stage 1: Parse & Extract
        doc = self.spreadsheet_parser.parse(file_path, source_url, source_org)
        
        # Stage 4: Risk Scan
        scan_result = self.pii_scanner.scan_text(doc.content_text)
        doc.pii_risk = scan_result['pii_risk']
        
        # Stage 5: Chunk
        chunks = self.chunker.chunk_document(doc)
        
        # Stage 6: Embed
        chunks = self.embedder.embed_chunks(chunks)
        
        # Store
        self.document_store.append(doc)
        self.vector_store.extend(chunks)
        
        logger.info(f"Successfully ingested spreadsheet: {doc.doc_id}")
        return doc
    
    def ingest_thl_dataset(self, dataset_id: str, resource_id: str) -> Optional[DocumentRecord]:
        """
        Ingest THL dataset through the pipeline.
        
        Args:
            dataset_id: THL dataset ID
            resource_id: THL resource ID
            
        Returns:
            DocumentRecord or None
        """
        logger.info(f"Ingesting THL dataset: {dataset_id}")
        
        # Stage 1: Fetch & Extract via API
        doc = self.thl_adapter.create_document_from_dataset(dataset_id, resource_id)
        
        if not doc:
            logger.error(f"Failed to ingest THL dataset: {dataset_id}")
            return None
        
        # Stage 4: Risk Scan
        scan_result = self.pii_scanner.scan_text(doc.content_text)
        doc.pii_risk = scan_result['pii_risk']
        
        # Stage 5: Chunk
        chunks = self.chunker.chunk_document(doc)
        
        # Stage 6: Embed
        chunks = self.embedder.embed_chunks(chunks)
        
        # Store
        self.document_store.append(doc)
        self.vector_store.extend(chunks)
        
        logger.info(f"Successfully ingested THL dataset: {doc.doc_id}")
        return doc
    
    def save_document_store(self, output_path: str = None):
        """Save document store to JSON."""
        if output_path is None:
            output_path = self.output_dir / "document_store" / "documents.json"
        
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        import json
        from datetime import datetime
        
        # Convert to serializable format
        docs_data = []
        for doc in self.document_store:
            doc_dict = doc.dict()
            # Convert datetime objects to strings
            for key, value in doc_dict.items():
                if isinstance(value, datetime):
                    doc_dict[key] = value.isoformat()
            docs_data.append(doc_dict)
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(docs_data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"Saved {len(self.document_store)} documents to {output_path}")
    
    def save_vector_store(self, output_path: str = None):
        """Save vector store to JSON."""
        if output_path is None:
            output_path = self.output_dir / "vector_store" / "vectors.json"
        
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        import json
        
        chunks_data = []
        for chunk in self.vector_store:
            chunk_dict = chunk.dict()
            chunks_data.append(chunk_dict)
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(chunks_data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"Saved {len(self.vector_store)} chunks to {output_path}")
    
    def get_ingestion_report(self) -> dict:
        """Generate ingestion report."""
        return {
            'documents_ingested': len(self.document_store),
            'chunks_created': len(self.vector_store),
            'sources_used': list(set(doc.source_org for doc in self.document_store)),
            'languages': list(set(doc.language for doc in self.document_store)),
            'pii_risk_summary': {
                'low': sum(1 for doc in self.document_store if doc.pii_risk == 'low'),
                'medium': sum(1 for doc in self.document_store if doc.pii_risk == 'medium'),
                'high': sum(1 for doc in self.document_store if doc.pii_risk == 'high')
            },
            'timestamp': datetime.now().isoformat()
        }
