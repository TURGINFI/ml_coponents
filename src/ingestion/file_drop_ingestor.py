"""
File Drop Ingestor Module
Monitors a drop folder for new files and auto-ingests them.
Supports HTML, PDF, CSV, XLSX files.
"""

import time
import shutil
from pathlib import Path
from typing import Optional, Callable, List
from loguru import logger

from src.ingestion.orchestrator import IngestionOrchestrator
from src.stores.document_store import DocumentRecord


class FileDropIngestor:
    """
    Monitors a drop folder and auto-ingests new files.
    
    Usage:
        ingestor = FileDropIngestor(drop_folder="data/drop", archive_folder="data/processed")
        ingestor.start()  # Blocking, monitors continuously
        # Or use ingestor.process_all() for one-time processing
    """
    
    SUPPORTED_EXTENSIONS = {'.html', '.htm', '.pdf', '.csv', '.xlsx', '.xls'}
    
    def __init__(
        self,
        source_registry_path: str,
        drop_folder: str = "data/drop",
        archive_folder: str = "data/processed",
        failed_folder: str = "data/failed",
        output_dir: str = "data",
        poll_interval: float = 5.0,
        on_ingest: Optional[Callable[[DocumentRecord], None]] = None
    ):
        """
        Initialize file drop ingestor.
        
        Args:
            source_registry_path: Path to source registry YAML
            drop_folder: Folder to monitor for new files
            archive_folder: Folder to move successfully processed files
            failed_folder: Folder to move failed files
            output_dir: Output directory for document/vector stores
            poll_interval: Seconds between folder checks
            on_ingest: Optional callback function called after each successful ingestion
        """
        self.drop_folder = Path(drop_folder)
        self.archive_folder = Path(archive_folder)
        self.failed_folder = Path(failed_folder)
        self.poll_interval = poll_interval
        self.on_ingest = on_ingest
        
        # Create folders
        self.drop_folder.mkdir(parents=True, exist_ok=True)
        self.archive_folder.mkdir(parents=True, exist_ok=True)
        self.failed_folder.mkdir(parents=True, exist_ok=True)
        
        # Initialize orchestrator
        self.orchestrator = IngestionOrchestrator(
            source_registry_path=source_registry_path,
            output_dir=output_dir
        )
        
        self._running = False
        self._processed_count = 0
        self._failed_count = 0
    
    def process_all(self) -> List[dict]:
        """
        Process all files currently in the drop folder (one-time).
        
        Returns:
            List of processing results
        """
        results = []
        files = self._get_supported_files()
        
        if not files:
            logger.info("No files found in drop folder")
            return results
        
        logger.info(f"Found {len(files)} files to process")
        
        for file_path in files:
            result = self._process_file(file_path)
            results.append(result)
        
        # Save stores after processing
        if results:
            self.orchestrator.save_document_store()
            self.orchestrator.save_vector_store()
        
        return results
    
    def start(self):
        """
        Start continuous monitoring of the drop folder.
        Blocks until stopped with stop().
        """
        self._running = True
        logger.info(f"File drop ingestor started. Monitoring: {self.drop_folder}")
        logger.info(f"Supported formats: {', '.join(self.SUPPORTED_EXTENSIONS)}")
        
        try:
            while self._running:
                files = self._get_supported_files()
                
                for file_path in files:
                    if not self._running:
                        break
                    self._process_file(file_path)
                
                # Save stores periodically
                if self._processed_count > 0:
                    self.orchestrator.save_document_store()
                    self.orchestrator.save_vector_store()
                
                time.sleep(self.poll_interval)
        except KeyboardInterrupt:
            logger.info("File drop ingestor stopped by user")
        finally:
            self.stop()
    
    def stop(self):
        """Stop the file drop ingestor."""
        self._running = False
        logger.info("File drop ingestor stopping...")
        
        # Final save
        self.orchestrator.save_document_store()
        self.orchestrator.save_vector_store()
        
        logger.info(f"Final stats: {self._processed_count} processed, {self._failed_count} failed")
    
    def _get_supported_files(self) -> List[Path]:
        """Get all supported files in the drop folder."""
        files = []
        
        for ext in self.SUPPORTED_EXTENSIONS:
            files.extend(self.drop_folder.glob(f"*{ext}"))
            files.extend(self.drop_folder.glob(f"*{ext.upper()}"))
        
        return sorted(files)
    
    def _process_file(self, file_path: Path) -> dict:
        """
        Process a single file.
        
        Args:
            file_path: Path to file
            
        Returns:
            Processing result dictionary
        """
        logger.info(f"Processing file: {file_path.name}")
        
        try:
            # Ingest file
            doc = self.orchestrator.ingest_file(str(file_path))
            
            # Move to archive
            archive_path = self.archive_folder / file_path.name
            shutil.move(str(file_path), str(archive_path))
            
            self._processed_count += 1
            
            result = {
                'file': file_path.name,
                'status': 'success',
                'doc_id': doc.doc_id,
                'source_org': doc.source_org,
                'chunks_created': len([c for c in self.orchestrator.vector_store if c.doc_id == doc.doc_id]),
                'pii_risk': doc.pii_risk,
                'archived_to': str(archive_path)
            }
            
            logger.info(f"Successfully processed: {file_path.name} -> {doc.doc_id}")
            
            # Call callback if provided
            if self.on_ingest:
                self.on_ingest(doc)
            
            return result
            
        except Exception as e:
            logger.error(f"Failed to process {file_path.name}: {e}")
            
            # Move to failed folder
            failed_path = self.failed_folder / file_path.name
            shutil.move(str(file_path), str(failed_path))
            
            self._failed_count += 1
            
            result = {
                'file': file_path.name,
                'status': 'failed',
                'error': str(e),
                'moved_to': str(failed_path)
            }
            
            return result
    
    def get_stats(self) -> dict:
        """Get processing statistics."""
        return {
            'processed': self._processed_count,
            'failed': self._failed_count,
            'documents_in_store': len(self.orchestrator.document_store),
            'chunks_in_store': len(self.orchestrator.vector_store),
            'files_in_drop': len(self._get_supported_files())
        }
