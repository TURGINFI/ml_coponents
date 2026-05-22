"""
Example 1: Basic HTML Ingestion

This example demonstrates how to ingest a single HTML file
into the Medical Assistant MVP pipeline.

Usage:
    python examples/basic_ingestion.py
"""

from src.ingestion.orchestrator import IngestionOrchestrator
from src.quality.quality_gates import QualityGates
from loguru import logger


def main():
    logger.info("Example 1: Basic HTML Ingestion")
    logger.info("=" * 50)
    
    # Initialize orchestrator
    orchestrator = IngestionOrchestrator(
        source_registry_path="config/source_registry.yaml",
        output_dir="data"
    )
    
    # Sample HTML content (simulating a Käypä hoito guideline page)
    sample_html = """
    <!DOCTYPE html>
    <html lang="fi">
    <head>
        <title>Diabetes - Käypä hoito -suositus</title>
    </head>
    <body>
        <nav>Navigation menu - will be removed</nav>
        <main>
            <h1>Diabetes</h1>
            <p>Diabetes on yleinen sairaus, joka vaikuttaa moniin potilaisiin Suomessa.</p>
            
            <h2>Hoito</h2>
            <p>Diabeteksen hoito sisältää insuliinihoidon ja elintapaohjauksen. 
            Potilaan veren glukoositasoa seurataan säännöllisesti.</p>
            
            <h2>Ehkäisy</h2>
            <p>Diabeteksen ehkäisyyn liittyy terveelliset elintavat, 
            kuten liikunta ja tasapainoinen ruokavalio.</p>
        </main>
        <footer>Footer content - will be removed</footer>
    </body>
    </html>
    """
    
    # Ingest HTML
    logger.info("Ingesting HTML content...")
    doc = orchestrator.ingest_html(
        html_content=sample_html,
        source_url="https://www.kaypahoito.fi/diabetes",
        source_org="kaypa_hoito"
    )
    
    # Display results
    logger.info(f"Document ID: {doc.doc_id}")
    logger.info(f"Title: {doc.title}")
    logger.info(f"Language: {doc.language}")
    logger.info(f"Sections: {len(doc.sections)}")
    logger.info(f"Audience Tags: {[tag.value for tag in doc.audience_tags]}")
    logger.info(f"PII Risk: {doc.pii_risk}")
    logger.info(f"Chunks Created: {len([c for c in orchestrator.vector_store if c.doc_id == doc.doc_id])}")
    
    # Save to disk
    orchestrator.save_document_store()
    orchestrator.save_vector_store()
    
    logger.info("Documents saved to data/document_store/documents.json")
    logger.info("Vectors saved to data/vector_store/vectors.json")


if __name__ == "__main__":
    main()
