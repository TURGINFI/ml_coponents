"""
CLI Module - Command-line interface for the Medical Assistant MVP.

Provides reusable commands for:
- Initializing the project
- Ingesting files
- Running the file drop monitor
- Querying the vector store
- Managing the pipeline
"""

import argparse
import sys
from pathlib import Path
from loguru import logger
from dotenv import load_dotenv
import os

from src.ingestion.orchestrator import IngestionOrchestrator
from src.ingestion.file_drop_ingestor import FileDropIngestor
from src.quality.quality_gates import QualityGates
from src.registry.source_registry import SourceRegistry


def setup_logging(log_level: str = "INFO", log_file: str = None):
    """Configure logging for CLI."""
    logger.remove()  # Remove default handler
    
    # Console handler
    logger.add(
        sys.stderr,
        level=log_level,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>"
    )
    
    # File handler (if specified)
    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        logger.add(
            str(log_path),
            level=log_level,
            rotation="10 MB",
            retention="30 days",
            format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}"
        )


def load_environment():
    """Load environment variables from .env file."""
    env_path = Path(".env")
    if env_path.exists():
        load_dotenv(env_path)
        logger.debug("Loaded .env file")


def init_command(args):
    """Initialize project structure and configuration."""
    logger.info("Initializing Medical Assistant MVP project...")
    
    # Create directory structure
    dirs = [
        "data/raw",
        "data/processed",
        "data/drop",
        "data/failed",
        "data/document_store",
        "data/vector_store",
        "data/logs",
        "config",
        "models",
    ]
    
    for dir_path in dirs:
        Path(dir_path).mkdir(parents=True, exist_ok=True)
        logger.info(f"Created directory: {dir_path}")
    
    # Create .env if it doesn't exist
    env_path = Path(".env")
    if not env_path.exists():
        env_example = Path(".env.example")
        if env_example.exists():
            import shutil
            shutil.copy(env_example, env_path)
            logger.info("Created .env from .env.example")
            logger.warning("Please review and update .env with your settings")
        else:
            logger.warning(".env.example not found, skipping .env creation")
    
    logger.info("Project initialization complete!")
    logger.info("Next steps:")
    logger.info("  1. Review and update .env file")
    logger.info("  2. Review config/source_registry.yaml")
    logger.info("  3. Drop files into data/drop/ or run: ma-ingest --once")


def ingest_command(args):
    """Ingest files into the pipeline."""
    load_environment()
    setup_logging(args.log_level, os.getenv("LOG_FILE"))
    
    logger.info("Starting ingestion...")
    
    # Initialize orchestrator
    orchestrator = IngestionOrchestrator(
        source_registry_path=args.config or os.getenv("SOURCE_REGISTRY_PATH", "config/source_registry.yaml"),
        output_dir=args.output_dir or os.getenv("DATA_DIR", "data")
    )
    
    # Initialize quality gates
    quality = orchestrator.registry.quality
    quality_gates = QualityGates(
        min_extraction_quality=float(
            os.getenv("MIN_EXTRACTION_QUALITY", quality.min_extraction_quality)
        ),
        max_boilerplate_ratio=float(
            os.getenv("MAX_BOILERPLATE_RATIO", quality.max_boilerplate_ratio)
        ),
        dedup_threshold=float(os.getenv("DEDUP_THRESHOLD", quality.dedup_threshold))
    )
    
    results = []
    
    if args.files:
        # Ingest specific files
        for file_path in args.files:
            try:
                doc = orchestrator.ingest_file(file_path)
                check_result = quality_gates.run_all_checks(doc)
                
                results.append({
                    'file': file_path,
                    'status': 'success' if check_result['passed'] else 'warning',
                    'doc_id': doc.doc_id,
                    'quality_passed': check_result['passed']
                })
                
                logger.info(f"✓ Ingested: {file_path} -> {doc.doc_id}")
                
            except Exception as e:
                logger.error(f"✗ Failed to ingest {file_path}: {e}")
                results.append({
                    'file': file_path,
                    'status': 'failed',
                    'error': str(e)
                })
    
    elif args.drop_folder:
        # Process all files in drop folder
        drop_path = Path(args.drop_folder)
        if not drop_path.exists():
            logger.error(f"Drop folder not found: {drop_path}")
            sys.exit(1)
        
        files = list(drop_path.glob("*"))
        logger.info(f"Found {len(files)} files in {args.drop_folder}")
        
        for file_path in files:
            if file_path.is_file():
                try:
                    doc = orchestrator.ingest_file(str(file_path))
                    results.append({
                        'file': str(file_path),
                        'status': 'success',
                        'doc_id': doc.doc_id
                    })
                    logger.info(f"✓ Ingested: {file_path.name}")
                except Exception as e:
                    logger.error(f"✗ Failed: {file_path.name}: {e}")
                    results.append({
                        'file': str(file_path),
                        'status': 'failed',
                        'error': str(e)
                    })
    
    # Save results
    orchestrator.save_document_store()
    orchestrator.save_vector_store()
    
    # Print summary
    report = orchestrator.get_ingestion_report()
    logger.info(f"Ingestion complete: {report}")
    
    return results


def drop_command(args):
    """Run the file drop ingestor."""
    load_environment()
    setup_logging(args.log_level, os.getenv("LOG_FILE"))
    
    logger.info("Starting File Drop Ingestor...")
    
    ingestor = FileDropIngestor(
        source_registry_path=args.config or os.getenv("SOURCE_REGISTRY_PATH", "config/source_registry.yaml"),
        drop_folder=args.drop_folder or os.getenv("DROP_FOLDER", "data/drop"),
        archive_folder=args.archive_folder or os.getenv("PROCESSED_DATA_DIR", "data/processed"),
        failed_folder=args.failed_folder or os.getenv("FAILED_FOLDER", "data/failed"),
        output_dir=args.output_dir or os.getenv("DATA_DIR", "data"),
        poll_interval=float(args.poll_interval or os.getenv("POLL_INTERVAL", "5.0"))
    )
    
    if args.once:
        logger.info("Running one-time processing...")
        results = ingestor.process_all()
        
        if results:
            logger.info(f"Processed {len(results)} files:")
            for result in results:
                if result['status'] == 'success':
                    logger.info(f"  ✓ {result['file']} -> {result['doc_id']}")
                else:
                    logger.error(f"  ✗ {result['file']} -> {result['error']}")
        
        stats = ingestor.get_stats()
        logger.info(f"Stats: {stats}")
    else:
        logger.info(f"Monitoring: {args.drop_folder or 'data/drop'}")
        logger.info("Press Ctrl+C to stop")
        ingestor.start()


def query_command(args):
    """Query the vector store (placeholder for future RAG implementation)."""
    load_environment()
    setup_logging(args.log_level)
    
    logger.info("Query functionality will be implemented in the next phase")
    logger.info("This will include:")
    logger.info("  - Semantic search over ingested documents")
    logger.info("  - Role-aware retrieval (patient vs professional)")
    logger.info("  - Citation-aware responses")
    logger.info("  - Source attribution")


def status_command(args):
    """Show pipeline status and statistics."""
    load_environment()
    
    data_dir = Path(args.output_dir or os.getenv("DATA_DIR", "data"))
    
    logger.info("Medical Assistant MVP - Status")
    logger.info("=" * 50)
    
    # Check directories
    dirs = {
        'Drop Folder': data_dir / 'drop',
        'Processed': data_dir / 'processed',
        'Failed': data_dir / 'failed',
        'Document Store': data_dir / 'document_store',
        'Vector Store': data_dir / 'vector_store',
    }
    
    for name, path in dirs.items():
        if path.exists():
            file_count = len(list(path.glob('*')))
            logger.info(f"{name}: {file_count} files")
        else:
            logger.warning(f"{name}: Not found")
    
    # Check configuration
    config_path = Path(args.config or os.getenv("SOURCE_REGISTRY_PATH", "config/source_registry.yaml"))
    if config_path.exists():
        registry = SourceRegistry.from_yaml(str(config_path))
        logger.info(f"Source Registry: {len(registry.sources)} sources configured")
        logger.info(f"  Tier 1 (Official): {len(registry.get_sources_by_tier(1))}")
        logger.info(f"  Tier 2 (Guidelines): {len(registry.get_sources_by_tier(2))}")
    else:
        logger.warning(f"Source Registry: Not found at {config_path}")
    
    # Check .env
    env_path = Path(".env")
    if env_path.exists():
        logger.info("Environment: .env file found")
    else:
        logger.warning("Environment: .env file not found (copy from .env.example)")


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Medical Assistant MVP - GDPR-compliant medical data ingestion and RAG pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Initialize project
  medical-assistant init

  # Ingest specific files
  medical-assistant ingest file1.html file2.pdf

  # Process drop folder once
  medical-assistant ingest --drop-folder data/drop

  # Start file drop monitor
  medical-assistant drop

  # Check status
  medical-assistant status
        """
    )
    
    parser.add_argument("--log-level", default="INFO", help="Logging level")
    parser.add_argument("--config", help="Path to source registry YAML")
    parser.add_argument("--output-dir", help="Output data directory")
    
    subparsers = parser.add_subparsers(dest="command", help="Available commands")
    
    # Init command
    init_parser = subparsers.add_parser("init", help="Initialize project structure")
    init_parser.set_defaults(func=init_command)
    
    # Ingest command
    ingest_parser = subparsers.add_parser("ingest", help="Ingest files")
    ingest_parser.add_argument("files", nargs="*", help="Files to ingest")
    ingest_parser.add_argument("--drop-folder", help="Process all files in folder")
    ingest_parser.set_defaults(func=ingest_command)
    
    # Drop command
    drop_parser = subparsers.add_parser("drop", help="Run file drop monitor")
    drop_parser.add_argument("--drop-folder", help="Drop folder path")
    drop_parser.add_argument("--archive-folder", help="Archive folder path")
    drop_parser.add_argument("--failed-folder", help="Failed folder path")
    drop_parser.add_argument("--poll-interval", help="Poll interval in seconds")
    drop_parser.add_argument("--once", action="store_true", help="Process once and exit")
    drop_parser.set_defaults(func=drop_command)
    
    # Query command
    query_parser = subparsers.add_parser("query", help="Query vector store")
    query_parser.add_argument("query", help="Search query")
    query_parser.set_defaults(func=query_command)
    
    # Status command
    status_parser = subparsers.add_parser("status", help="Show pipeline status")
    status_parser.set_defaults(func=status_command)
    
    args = parser.parse_args()
    
    if args.command is None:
        parser.print_help()
        sys.exit(0)
    
    args.func(args)


if __name__ == "__main__":
    main()
