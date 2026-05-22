"""
File Drop Ingestor CLI
Monitor a folder for new files and auto-ingest them.

Usage:
    python file_drop_ingestor.py                          # Continuous monitoring
    python file_drop_ingestor.py --once                   # Process all files once
    python file_drop_ingestor.py --drop-folder /path/to   # Custom drop folder
"""

import argparse
from pathlib import Path
from loguru import logger

from src.ingestion.file_drop_ingestor import FileDropIngestor


def main():
    parser = argparse.ArgumentParser(description="File Drop Ingestor - Auto-ingest dropped files")
    parser.add_argument("--config", default="config/source_registry.yaml", help="Path to source registry YAML")
    parser.add_argument("--drop-folder", default="data/drop", help="Folder to monitor for new files")
    parser.add_argument("--archive-folder", default="data/processed", help="Folder for successfully processed files")
    parser.add_argument("--failed-folder", default="data/failed", help="Folder for failed files")
    parser.add_argument("--output-dir", default="data", help="Output directory for stores")
    parser.add_argument("--poll-interval", type=float, default=5.0, help="Seconds between folder checks")
    parser.add_argument("--once", action="store_true", help="Process all files once and exit")
    
    args = parser.parse_args()
    
    logger.info("Starting File Drop Ingestor")
    logger.info(f"Drop folder: {args.drop_folder}")
    logger.info(f"Archive folder: {args.archive_folder}")
    logger.info(f"Supported formats: .html, .htm, .pdf, .csv, .xlsx, .xls")
    
    ingestor = FileDropIngestor(
        source_registry_path=args.config,
        drop_folder=args.drop_folder,
        archive_folder=args.archive_folder,
        failed_folder=args.failed_folder,
        output_dir=args.output_dir,
        poll_interval=args.poll_interval
    )
    
    if args.once:
        logger.info("Running one-time processing...")
        results = ingestor.process_all()
        
        if results:
            logger.info(f"Processed {len(results)} files:")
            for result in results:
                status = result['status']
                if status == 'success':
                    logger.info(f"  ✓ {result['file']} -> {result['doc_id']} ({result['chunks_created']} chunks)")
                else:
                    logger.error(f"  ✗ {result['file']} -> {result['error']}")
        else:
            logger.info("No files to process")
        
        stats = ingestor.get_stats()
        logger.info(f"Stats: {stats}")
    else:
        logger.info("Starting continuous monitoring (Ctrl+C to stop)...")
        ingestor.start()


if __name__ == "__main__":
    main()
