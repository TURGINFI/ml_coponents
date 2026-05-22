# Getting Started with Medical Assistant MVP

This guide will help you set up and use the Medical Assistant MVP project from scratch.

## Prerequisites

- Python 3.10 or higher
- pip (Python package manager)
- (Optional) Docker and Docker Compose

## Quick Start

### Option 1: Using pip (Recommended)

```bash
# 1. Clone the repository
git clone https://github.com/your-org/medical-assistant-mvp.git
cd medical-assistant-mvp

# 2. Install the package
pip install -e .

# 3. Initialize project structure
medical-assistant init

# 4. Review and update configuration
# Edit .env and config/source_registry.yaml as needed

# 5. Drop files into the drop folder
cp your_files.html data/drop/

# 6. Process files
medical-assistant drop --once

# 7. Check status
medical-assistant status
```

### Option 2: Using Docker

```bash
# 1. Clone the repository
git clone https://github.com/your-org/medical-assistant-mvp.git
cd medical-assistant-mvp

# 2. Build and run with Docker Compose
docker-compose up -d

# 3. Check logs
docker-compose logs -f

# 4. Drop files into data/drop/ (they will be auto-processed)
```

### Option 3: Using Make

```bash
# 1. Clone the repository
git clone https://github.com/your-org/medical-assistant-mvp.git
cd medical-assistant-mvp

# 2. Setup development environment
make setup

# 3. Initialize project
make init

# 4. Process files
make drop
```

## Project Structure

```
medical-assistant-mvp/
├── config/
│   └── source_registry.yaml    # Approved data sources
├── src/
│   ├── registry/               # Source registry management
│   ├── ingestion/              # Ingestion pipeline
│   │   ├── orchestrator.py     # Main orchestrator
│   │   ├── chunker.py          # Document chunking
│   │   ├── embedder.py         # Embedding generation
│   │   └── file_drop_ingestor.py  # File drop monitoring
│   ├── parsers/                # Format-specific parsers
│   │   ├── html_parser.py      # HTML parsing
│   │   ├── pdf_parser.py       # PDF parsing with OCR
│   │   ├── thl_api_adapter.py  # THL API integration
│   │   └── spreadsheet_parser.py  # CSV/XLSX parsing
│   ├── stores/                 # Data storage
│   │   ├── document_store.py   # Document records
│   │   ├── vector_store.py     # Vector records
│   │   └── faiss_store.py      # FAISS vector store
│   ├── quality/                # Quality assurance
│   │   └── quality_gates.py    # Quality checks
│   ├── utils/                  # Utilities
│   │   ├── hashing.py          # Hash generation
│   │   └── pii_scanner.py      # PII detection
│   └── cli.py                  # CLI entry point
├── examples/                   # Usage examples
├── tests/                      # Test suite
├── data/                       # Data directories
│   ├── drop/                   # Drop files here
│   ├── processed/              # Successfully processed
│   ├── failed/                 # Failed files
│   ├── document_store/         # Document store output
│   └── vector_store/           # Vector store output
├── .env.example                # Environment template
├── pyproject.toml              # Package configuration
├── Dockerfile                  # Docker image
└── docker-compose.yml          # Docker Compose
```

## Configuration

### Environment Variables (.env)

Copy `.env.example` to `.env` and customize:

```bash
cp .env.example .env
```

Key settings:
- `DATA_DIR`: Base data directory
- `SOURCE_REGISTRY_PATH`: Path to source registry
- `EMBEDDING_MODEL`: Embedding model name
- `CHUNK_SIZE`: Chunk size for RAG
- `VECTOR_STORE_BACKEND`: Storage backend (json, faiss)

### Source Registry (config/source_registry.yaml)

Defines approved data sources:

```yaml
sources:
  - source_id: thl_open_data
    name: "THL Open Data"
    tier: 1
    retrieval_method: api
    base_url: "https://data.thl.fi/api/3/action"
    license: "CC BY 4.0"
    refresh_schedule: "weekly"
```

## Usage Examples

### 1. Basic HTML Ingestion

```python
from src.ingestion.orchestrator import IngestionOrchestrator

orchestrator = IngestionOrchestrator(
    source_registry_path="config/source_registry.yaml",
    output_dir="data"
)

# Ingest HTML content
doc = orchestrator.ingest_html(
    html_content="<html>...</html>",
    source_url="https://example.com/guideline",
    source_org="kaypa_hoito"
)

# Save results
orchestrator.save_document_store()
orchestrator.save_vector_store()
```

### 2. File Drop Processing

```python
from src.ingestion.file_drop_ingestor import FileDropIngestor

ingestor = FileDropIngestor(
    source_registry_path="config/source_registry.yaml",
    drop_folder="data/drop",
    archive_folder="data/processed",
    output_dir="data"
)

# Process all files once
results = ingestor.process_all()

# Or start continuous monitoring
ingestor.start()
```

### 3. Custom Configuration

```python
from src.ingestion.chunker import Chunker
from src.quality.quality_gates import QualityGates

# Custom chunking
chunker = Chunker(chunk_size=300, chunk_overlap=30)

# Custom quality gates
quality_gates = QualityGates(
    min_extraction_quality=0.8,
    max_boilerplate_ratio=0.2
)
```

### 4. FAISS Vector Store

```python
from src.stores.faiss_store import FAISSVectorStore

# Initialize
store = FAISSVectorStore(
    index_path="data/vector_store",
    embedding_dim=384
)

# Add chunks
store.add_chunks(chunks)

# Search
results = store.search(query_embedding, top_k=5)

# Save/Load
store.save()
store.load()
```

## CLI Commands

```bash
# Initialize project
medical-assistant init

# Ingest files
medical-assistant ingest file1.html file2.pdf
medical-assistant ingest --drop-folder data/drop

# File drop monitor
medical-assistant drop
medical-assistant drop --once

# Check status
medical-assistant status

# Query (future)
medical-assistant query "diabetes treatment"
```

## Development

### Running Tests

```bash
# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ -v --cov=src --cov-report=html
```

### Code Formatting

```bash
# Format code
black src/ tests/

# Run linter
ruff check src/ tests/
```

### Adding New Parsers

1. Create a new parser in `src/parsers/`
2. Implement the `parse()` method returning a `DocumentRecord`
3. Register the parser in `IngestionOrchestrator`
4. Add tests in `tests/`

## Troubleshooting

### Common Issues

1. **Import errors**: Run `pip install -e .` to install the package
2. **Missing .env**: Run `medical-assistant init` to create it
3. **FAISS not available**: Install with `pip install faiss-cpu`
4. **OCR not working**: Install tesseract: `apt-get install tesseract-ocr`

### Logs

Logs are stored in `data/logs/` and can be configured via `.env`:

```bash
LOG_LEVEL=DEBUG
LOG_FILE=data/logs/ingestion.log
```

## Next Steps

1. Review the examples in `examples/`
2. Configure your data sources in `config/source_registry.yaml`
3. Start ingesting your medical guidelines
4. Implement the RAG query layer (future phase)

## Support

- Documentation: README.md
- Issues: https://github.com/your-org/medical-assistant-mvp/issues
- License: MIT
