# Medical Assistant MVP

GDPR-compliant medical assistant using public health data and evidence-based guidelines from Finnish sources.

**Reusable, installable, and production-ready** - anyone can clone this repo and start ingesting medical data immediately.

## Quick Start

```bash
# 1. Clone and install
git clone https://github.com/your-org/medical-assistant-mvp.git
cd medical-assistant-mvp
pip install -e .

# 2. Initialize project
medical-assistant init

# 3. Drop files and process
cp your_files.html data/drop/
medical-assistant drop --once

# 4. Check status
medical-assistant status
```

## Features

- **GDPR-Compliant**: Uses only public/open health data (no patient-level data)
- **Finnish-Focused**: THL Open Data, Käypä hoito guidelines, Avoindata.fi
- **Multi-Format**: HTML, PDF, CSV, XLSX with OCR fallback
- **Quality Gates**: Extraction quality, deduplication, PII scanning
- **Role-Aware**: Patient vs professional content tagging
- **Reusable**: pip-installable package with CLI and examples
- **Production-Ready**: Docker support, FAISS vector store, configurable

## Installation

### Option 1: pip (Recommended)

```bash
pip install -e .
```

### Option 2: Docker

```bash
docker-compose up -d
```

### Option 3: Development

```bash
make setup
```

## Usage

### CLI Commands

```bash
# Initialize project structure
medical-assistant init

# Ingest specific files
medical-assistant ingest file1.html file2.pdf

# Process drop folder
medical-assistant ingest --drop-folder data/drop

# Start file drop monitor
medical-assistant drop
medical-assistant drop --once  # One-time processing

# Check status
medical-assistant status
```

### Python API

```python
from src.ingestion.orchestrator import IngestionOrchestrator

# Initialize
orchestrator = IngestionOrchestrator(
    source_registry_path="config/source_registry.yaml",
    output_dir="data"
)

# Ingest HTML
doc = orchestrator.ingest_html(html_content, source_url, source_org="kaypa_hoito")

# Ingest file (auto-detect format)
doc = orchestrator.ingest_file("path/to/file.html")

# Save results
orchestrator.save_document_store()
orchestrator.save_vector_store()
```

### File Drop Processing

```python
from src.ingestion.file_drop_ingestor import FileDropIngestor

ingestor = FileDropIngestor(
    source_registry_path="config/source_registry.yaml",
    drop_folder="data/drop",
    output_dir="data"
)

# Process all files
results = ingestor.process_all()

# Or monitor continuously
ingestor.start()
```

## Project Structure

```
medical-assistant-mvp/
├── config/
│   └── source_registry.yaml    # Approved data sources
├── src/
│   ├── cli.py                  # CLI entry point
│   ├── registry/               # Source registry
│   ├── ingestion/              # Ingestion pipeline
│   │   ├── orchestrator.py     # Main orchestrator
│   │   ├── chunker.py          # Document chunking
│   │   ├── embedder.py         # Embedding generation
│   │   └── file_drop_ingestor.py  # File drop monitor
│   ├── parsers/                # Format-specific parsers
│   │   ├── html_parser.py      # HTML parsing
│   │   ├── pdf_parser.py       # PDF with OCR
│   │   ├── thl_api_adapter.py  # THL API
│   │   └── spreadsheet_parser.py  # CSV/XLSX
│   ├── stores/                 # Data storage
│   │   ├── document_store.py   # Document records
│   │   ├── vector_store.py     # Vector records
│   │   └── faiss_store.py      # FAISS vector store
│   ├── quality/                # Quality assurance
│   └── utils/                  # Utilities
├── examples/                   # Usage examples
├── tests/                      # Test suite
├── data/                       # Data directories
├── .env.example                # Environment template
├── pyproject.toml              # Package configuration
├── Dockerfile                  # Docker image
└── docker-compose.yml          # Docker Compose
```

## Configuration

### Environment Variables

Copy `.env.example` to `.env`:

```bash
cp .env.example .env
```

Key settings:
- `DATA_DIR`: Base data directory
- `EMBEDDING_MODEL`: Embedding model (default: all-MiniLM-L6-v2)
- `CHUNK_SIZE`: Chunk size for RAG (default: 500)
- `VECTOR_STORE_BACKEND`: Storage backend (json, faiss)

### Source Registry

Define approved sources in `config/source_registry.yaml`:

```yaml
sources:
  - source_id: thl_open_data
    name: "THL Open Data"
    tier: 1
    retrieval_method: api
    license: "CC BY 4.0"
```

## Examples

See `examples/` directory:

- `basic_ingestion.py` - Basic HTML ingestion
- `batch_processing.py` - Batch file processing
- `custom_config.py` - Custom configuration

Run examples:

```bash
python examples/basic_ingestion.py
python examples/batch_processing.py
python examples/custom_config.py
```

## Development

### Running Tests

```bash
pytest tests/ -v
```

### Code Quality

```bash
# Format code
black src/ tests/

# Run linter
ruff check src/ tests/
```

### Make Commands

```bash
make help          # Show all commands
make install       # Install package
make test          # Run tests
make lint          # Run linters
make format        # Format code
make init          # Initialize project
make drop          # Start file drop monitor
make docker-build  # Build Docker image
```

## Data Sources (MVP Scope)

### Tier 1 (Official Open Data)
- **THL Open Data**: ICD-10 statistics, infectious disease, vaccinations
- **Käypä hoito**: Guidelines for top 10 conditions

### Tier 2 (Discovery/Metadata)
- **Avoindata.fi**: National open data catalogue

## Compliance & Safety

- **No patient-level data**: Health data is special category under GDPR
- **Public data only**: Official sources with clear reuse rights
- **PII scanning**: Defense-in-depth even for public corpora
- **Provenance tracking**: Source URL/ID, retrieval time, hash chains
- **License compliance**: Attribution requirements tracked
- **Purpose boundary**: Informational/retrieval-only, not diagnostic

## Testing

```bash
# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ -v --cov=src --cov-report=html
```

## License

MIT License - see LICENSE file for details.

Data sources use various open licenses (CC BY 4.0, CC BY-NC-SA 4.0). See `config/source_registry.yaml` for source-specific license information.

## Support

- Documentation: GETTING_STARTED.md
- Issues: https://github.com/your-org/medical-assistant-mvp/issues
