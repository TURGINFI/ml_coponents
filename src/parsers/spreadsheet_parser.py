"""
CSV/XLSX Parser Module
Parses spreadsheet files with schema inference and RAG-friendly text conversion.
"""

import pandas as pd
from typing import List, Dict, Optional
from pathlib import Path
from loguru import logger

from src.stores.document_store import Section, DocumentRecord, SourceType, AudienceTag
from src.utils.hashing import generate_stable_hash


class SpreadsheetParser:
    """
    Parser for CSV and XLSX files with schema inference and text conversion.
    """
    
    def __init__(self):
        self.extraction_quality = 0.0
    
    def parse(self, file_path: str, source_url: str, source_org: str = "thl") -> DocumentRecord:
        """
        Parse CSV/XLSX file into a DocumentRecord.
        
        Args:
            file_path: Path to file
            source_url: URL of the source
            source_org: Organization name
            
        Returns:
            DocumentRecord with extracted content and metadata
        """
        file_path = Path(file_path)
        
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        # Read file based on extension
        if file_path.suffix.lower() == '.csv':
            df = self._read_csv(file_path)
        elif file_path.suffix.lower() in ['.xlsx', '.xls']:
            df = self._read_excel(file_path)
        else:
            raise ValueError(f"Unsupported file format: {file_path.suffix}")
        
        # Infer schema
        schema = self._infer_schema(df)
        
        # Convert to text synopsis
        content_text = self._create_text_synopsis(df, schema)
        
        # Generate stable hash
        doc_id = generate_stable_hash(content_text + source_url)
        
        # Create sections
        sections = self._create_sections(df, schema)
        
        # Determine audience tags
        audience_tags = self._determine_audience_tags(content_text)
        
        doc = DocumentRecord(
            doc_id=doc_id,
            source_org=source_org,
            source_url=source_url,
            source_type=SourceType.CSV if file_path.suffix == '.csv' else SourceType.XLSX,
            title=file_path.stem,
            language="FI",
            retrieved_at=__import__('datetime').datetime.now(),
            version="1.0",
            checksum=generate_stable_hash(content_text),
            license="CC BY 4.0",
            usage_rights="Open data license",
            content_text=content_text,
            sections=sections,
            audience_tags=audience_tags
        )
        
        self.extraction_quality = min(1.0, len(content_text) / 1000)
        
        return doc
    
    def _read_csv(self, file_path: Path) -> pd.DataFrame:
        """Read CSV file with encoding detection."""
        encodings = ['utf-8', 'latin-1', 'iso-8859-1', 'cp1252']
        
        for encoding in encodings:
            try:
                df = pd.read_csv(file_path, encoding=encoding)
                return df
            except UnicodeDecodeError:
                continue
        
        raise ValueError(f"Could not read CSV file with any supported encoding")
    
    def _read_excel(self, file_path: Path) -> pd.DataFrame:
        """Read Excel file."""
        try:
            df = pd.read_excel(file_path)
            return df
        except Exception as e:
            logger.error(f"Error reading Excel file: {e}")
            raise
    
    def _infer_schema(self, df: pd.DataFrame) -> Dict:
        """Infer schema from DataFrame."""
        schema = {}
        
        for col in df.columns:
            dtype = str(df[col].dtype)
            non_null = df[col].notna().sum()
            unique = df[col].nunique()
            
            schema[col] = {
                'dtype': dtype,
                'non_null_count': int(non_null),
                'unique_count': int(unique),
                'sample_values': df[col].dropna().head(3).tolist()
            }
        
        return schema
    
    def _create_text_synopsis(self, df: pd.DataFrame, schema: Dict) -> str:
        """Create RAG-friendly text synopsis of the data."""
        synopsis_parts = []
        
        # Header
        synopsis_parts.append(f"Dataset with {len(df)} rows and {len(df.columns)} columns")
        synopsis_parts.append("")
        
        # Schema description
        synopsis_parts.append("Schema:")
        for col, info in schema.items():
            synopsis_parts.append(f"  {col}: {info['dtype']} ({info['non_null_count']} non-null, {info['unique_count']} unique)")
        synopsis_parts.append("")
        
        # Sample data as text
        synopsis_parts.append("Sample data (first 10 rows):")
        for i, row in df.head(10).iterrows():
            row_text = ", ".join([f"{col}: {row[col]}" for col in df.columns])
            synopsis_parts.append(f"  Row {i+1}: {row_text}")
        
        # Summary statistics for numeric columns
        numeric_cols = df.select_dtypes(include=['number']).columns
        if len(numeric_cols) > 0:
            synopsis_parts.append("")
            synopsis_parts.append("Summary statistics:")
            for col in numeric_cols:
                synopsis_parts.append(f"  {col}: mean={df[col].mean():.2f}, min={df[col].min()}, max={df[col].max()}")
        
        return "\n".join(synopsis_parts)
    
    def _create_sections(self, df: pd.DataFrame, schema: Dict) -> List[Section]:
        """Create sections from spreadsheet data."""
        sections = []
        
        # Schema section
        schema_text = "\n".join([f"{col}: {info['dtype']}" for col, info in schema.items()])
        sections.append(Section(
            heading="Schema",
            anchor="#schema",
            content=schema_text
        ))
        
        # Data section
        sections.append(Section(
            heading="Data",
            anchor="#data",
            content=f"{len(df)} rows of data"
        ))
        
        return sections
    
    def _determine_audience_tags(self, content: str):
        """Determine audience tags based on content."""
        tags = []
        content_lower = content.lower()
        
        patient_indicators = ['potilas', 'tilastot', 'statistics', 'prevalence', 'incidence']
        if any(indicator in content_lower for indicator in patient_indicators):
            tags.append(AudienceTag.PATIENT)
        
        professional_indicators = ['icd', 'diagnosis', 'treatment', 'clinical', 'hoito']
        if any(indicator in content_lower for indicator in professional_indicators):
            tags.append(AudienceTag.PROFESSIONAL)
            tags.append(AudienceTag.DOCTOR)
        
        if not tags:
            tags = [AudienceTag.PATIENT, AudienceTag.PROFESSIONAL]
        
        return list(set(tags))
