"""
Source Registry Module
Loads and validates the source registry configuration.
"""

import yaml
from pydantic import BaseModel, Field
from typing import List, Optional
from pathlib import Path


class SourceConfig(BaseModel):
    """Configuration for a single data source."""
    source_id: str
    name: str
    tier: int  # 1=official open data, 2=guidelines
    retrieval_method: str  # api/catalog/web
    base_url: str
    allowed_content_types: List[str]
    license: str
    attribution: str
    refresh_schedule: str
    robots_allowed: bool
    description: str
    languages: Optional[List[str]] = None


class PolicyConfig(BaseModel):
    """Policy settings for data ingestion."""
    allowed_jurisdictions: List[str]
    data_minimization: bool
    pii_scan_required: bool
    audit_logging: bool
    license_compliance_required: bool
    purpose_boundary: str
    not_diagnostic: bool
    escalation_to_professional: bool


class QualityConfig(BaseModel):
    """Quality threshold settings."""
    min_extraction_quality: float
    max_boilerplate_ratio: float
    dedup_threshold: float
    pii_risk_threshold: float


class SourceRegistry(BaseModel):
    """Complete source registry configuration."""
    sources: List[SourceConfig]
    policy: PolicyConfig
    quality: QualityConfig
    
    @classmethod
    def from_yaml(cls, yaml_path: str) -> "SourceRegistry":
        """Load source registry from YAML file."""
        with open(yaml_path, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f)
        return cls(**data)
    
    def get_source_by_id(self, source_id: str) -> Optional[SourceConfig]:
        """Get source configuration by ID."""
        for source in self.sources:
            if source.source_id == source_id:
                return source
        return None
    
    def get_sources_by_tier(self, tier: int) -> List[SourceConfig]:
        """Get all sources by tier."""
        return [s for s in self.sources if s.tier == tier]
    
    def is_source_approved(self, source_id: str) -> bool:
        """Check if a source is approved for ingestion."""
        return self.get_source_by_id(source_id) is not None
