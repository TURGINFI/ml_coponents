"""
Example 2: Batch File Processing

This example demonstrates how to process multiple files
from a directory in batch mode.

Usage:
    python examples/batch_processing.py
"""

from pathlib import Path
from src.ingestion.orchestrator import IngestionOrchestrator
from src.ingestion.file_drop_ingestor import FileDropIngestor
from loguru import logger


def main():
    logger.info("Example 2: Batch File Processing")
    logger.info("=" * 50)
    
    # Create sample files for demonstration
    sample_dir = Path("data/raw/samples")
    sample_dir.mkdir(parents=True, exist_ok=True)
    
    # Create sample HTML files
    samples = [
        {
            'filename': 'hypertension.html',
            'content': """
            <!DOCTYPE html>
            <html lang="fi">
            <head><title>Hypertension - Käypä hoito</title></head>
            <body>
                <main>
                    <h1>Hypertension (Kohonnut verenpaine)</h1>
                    <p>Hypertension on yleinen sairaus joka vaikuttaa verenpaineeseen.</p>
                    <h2>Diagnoosi</h2>
                    <p>Diagnoosi perustuu verenpaineen mittaukseen.</p>
                    <h2>Hoito</h2>
                    <p>Hoito sisältää lääkityksen ja elintapaohjauksen.</p>
                </main>
            </body>
            </html>
            """
        },
        {
            'filename': 'asthma.html',
            'content': """
            <!DOCTYPE html>
            <html lang="fi">
            <head><title>Asthma - Käypä hoito</title></head>
            <body>
                <main>
                    <h1>Asthma (Astma)</h1>
                    <p>Asthma on krooninen hengitystiesairaus.</p>
                    <h2>Oireet</h2>
                    <p>Oireita ovat hengenahdistus, yskä ja vinkuva hengitys.</p>
                    <h2>Hoito</h2>
                    <p>Hoito sisältää inhaloitavat kortikosteroidit.</p>
                </main>
            </body>
            </html>
            """
        }
    ]
    
    # Write sample files
    for sample in samples:
        file_path = sample_dir / sample['filename']
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(sample['content'])
        logger.info(f"Created sample file: {file_path}")
    
    # Method 1: Process files one by one
    logger.info("\nMethod 1: Processing files individually...")
    orchestrator = IngestionOrchestrator(
        source_registry_path="config/source_registry.yaml",
        output_dir="data"
    )
    
    for file_path in sample_dir.glob("*.html"):
        try:
            doc = orchestrator.ingest_html_file(
                file_path=str(file_path),
                source_org="kaypa_hoito"
            )
            logger.info(f"✓ Processed: {file_path.name} -> {doc.doc_id[:16]}...")
        except Exception as e:
            logger.error(f"✗ Failed: {file_path.name}: {e}")
    
    # Method 2: Use FileDropIngestor for batch processing
    logger.info("\nMethod 2: Using FileDropIngestor for batch processing...")
    
    # Copy files to drop folder
    drop_folder = Path("data/drop")
    drop_folder.mkdir(parents=True, exist_ok=True)
    
    for file_path in sample_dir.glob("*.html"):
        import shutil
        shutil.copy(file_path, drop_folder / file_path.name)
    
    # Process all files in drop folder
    ingestor = FileDropIngestor(
        source_registry_path="config/source_registry.yaml",
        drop_folder="data/drop",
        archive_folder="data/processed",
        failed_folder="data/failed",
        output_dir="data"
    )
    
    results = ingestor.process_all()
    
    logger.info(f"\nBatch processing complete:")
    logger.info(f"  Total files: {len(results)}")
    logger.info(f"  Successful: {sum(1 for r in results if r['status'] == 'success')}")
    logger.info(f"  Failed: {sum(1 for r in results if r['status'] == 'failed')}")
    
    # Save final results
    orchestrator.save_document_store()
    orchestrator.save_vector_store()
    
    logger.info("\nResults saved to data/")


if __name__ == "__main__":
    main()
