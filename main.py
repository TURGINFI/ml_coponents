"""
Main entry point for the Medical Assistant MVP ingestion pipeline.
"""

import argparse
from pathlib import Path
from loguru import logger

from src.ingestion.orchestrator import IngestionOrchestrator
from src.quality.quality_gates import QualityGates
from src.registry.source_registry import SourceRegistry


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Medical Assistant MVP - Data Ingestion Pipeline")
    parser.add_argument("--config", default="config/source_registry.yaml", help="Path to source registry YAML")
    parser.add_argument("--output-dir", default="data", help="Output directory for processed data")
    parser.add_argument("--test-ingestion", action="store_true", help="Run test ingestion with sample data")
    
    args = parser.parse_args()
    
    logger.info("Starting Medical Assistant MVP Ingestion Pipeline")
    
    # Initialize orchestrator
    orchestrator = IngestionOrchestrator(
        source_registry_path=args.config,
        output_dir=args.output_dir
    )
    
    # Initialize quality gates
    registry = SourceRegistry.from_yaml(args.config)
    quality_gates = QualityGates(
        min_extraction_quality=registry.quality.min_extraction_quality,
        max_boilerplate_ratio=registry.quality.max_boilerplate_ratio,
        dedup_threshold=registry.quality.dedup_threshold
    )
    
    if args.test_ingestion:
        logger.info("Running test ingestion...")
        run_test_ingestion(orchestrator, quality_gates)
    else:
        logger.info("No ingestion method specified. Use --test-ingestion for demo.")
        logger.info("Or call orchestrator.ingest_* methods programmatically.")
    
    # Save results
    orchestrator.save_document_store()
    orchestrator.save_vector_store()
    
    # Print report
    report = orchestrator.get_ingestion_report()
    logger.info(f"Ingestion Report: {report}")
    
    return report


def run_test_ingestion(orchestrator: IngestionOrchestrator, quality_gates: QualityGates):
    """Run test ingestion with sample data."""
    logger.info("Running test ingestion with sample HTML content...")
    
    # Sample HTML content (simulating a Käypä hoito guideline page)
    sample_html = """
    <!DOCTYPE html>
    <html lang="fi">
    <head>
        <title>Diabetes - Käypä hoito -suositus</title>
    </head>
    <body>
        <nav>Navigation menu</nav>
        <main>
            <h1>Diabetes</h1>
            <p>Diabetes on yleinen sairaus, joka vaikuttaa moniin potilaisiin.</p>
            
            <h2>Hoito</h2>
            <p>Diabeteksen hoito sisältää insuliinihoidon ja elintapaohjauksen.</p>
            
            <h2>Ehkäisy</h2>
            <p>Diabeteksen ehkäisyyn liittyy terveelliset elintavat.</p>
        </main>
        <footer>Footer content</footer>
    </body>
    </html>
    """
    
    # Ingest HTML
    doc = orchestrator.ingest_html(
        html_content=sample_html,
        source_url="https://www.kaypahoito.fi/diabetes",
        source_org="kaypa_hoito"
    )
    
    # Run quality checks
    results = quality_gates.run_all_checks(doc)
    logger.info(f"Quality check results: {results}")
    
    logger.info(f"Test ingestion complete. Document ID: {doc.doc_id}")


if __name__ == "__main__":
    main()
