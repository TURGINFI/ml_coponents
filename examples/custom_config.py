"""
Example 3: Custom Configuration

This example demonstrates how to customize the pipeline
with different settings for chunking, embedding, and quality gates.

Usage:
    python examples/custom_config.py
"""

from src.ingestion.orchestrator import IngestionOrchestrator
from src.ingestion.chunker import Chunker
from src.ingestion.embedder import Embedder
from src.quality.quality_gates import QualityGates
from src.utils.pii_scanner import PIIScanner
from loguru import logger


def main():
    logger.info("Example 3: Custom Configuration")
    logger.info("=" * 50)
    
    # Custom chunking settings
    logger.info("Configuring custom chunker...")
    chunker = Chunker(
        chunk_size=300,  # Smaller chunks for more precise retrieval
        chunk_overlap=30  # Less overlap
    )
    
    # Custom quality thresholds
    logger.info("Configuring custom quality gates...")
    quality_gates = QualityGates(
        min_extraction_quality=0.8,  # Higher quality threshold
        max_boilerplate_ratio=0.2,   # Stricter boilerplate limit
        dedup_threshold=0.90         # More aggressive deduplication
    )
    
    # Custom PII scanner
    logger.info("Configuring custom PII scanner...")
    pii_scanner = PIIScanner(
        risk_threshold=0.3  # More sensitive PII detection
    )
    
    # Initialize orchestrator with custom settings
    orchestrator = IngestionOrchestrator(
        source_registry_path="config/source_registry.yaml",
        output_dir="data/custom_output"
    )
    
    # Override default components
    orchestrator.chunker = chunker
    orchestrator.pii_scanner = pii_scanner
    
    # Sample content
    sample_html = """
    <!DOCTYPE html>
    <html lang="en">
    <head><title>Custom Configuration Test</title></head>
    <body>
        <main>
            <h1>Medical Guideline</h1>
            <p>This is a test document for custom configuration.</p>
            <h2>Section 1</h2>
            <p>Content for section 1 with detailed medical information.</p>
            <h2>Section 2</h2>
            <p>Content for section 2 with treatment guidelines.</p>
            <h2>Section 3</h2>
            <p>Content for section 3 with patient instructions.</p>
        </main>
    </body>
    </html>
    """
    
    # Ingest with custom settings
    logger.info("Ingesting with custom configuration...")
    doc = orchestrator.ingest_html(
        html_content=sample_html,
        source_url="https://example.com/guideline",
        source_org="custom"
    )
    
    # Display results
    logger.info(f"\nDocument processed with custom settings:")
    logger.info(f"  Document ID: {doc.doc_id[:16]}...")
    logger.info(f"  Chunks created: {len([c for c in orchestrator.vector_store if c.doc_id == doc.doc_id])}")
    logger.info(f"  PII Risk: {doc.pii_risk}")
    
    # Run quality checks
    results = quality_gates.run_all_checks(doc)
    logger.info(f"\nQuality check results:")
    logger.info(f"  Extraction Quality: {results['extraction_quality']}")
    logger.info(f"  Boilerplate Ratio: {results['boilerplate_ratio']}")
    logger.info(f"  Deduplication: {results['deduplication']}")
    logger.info(f"  PII Risk: {results['pii_risk']}")
    logger.info(f"  Overall Passed: {results['passed']}")
    
    # Save results
    orchestrator.save_document_store()
    orchestrator.save_vector_store()
    
    logger.info("\nCustom configuration example complete!")


if __name__ == "__main__":
    main()
