"""
THL API Adapter Module
Fetches data from THL Open Data APIs.
"""

import requests
from typing import List, Dict, Optional
from loguru import logger
from datetime import datetime

from src.stores.document_store import DocumentRecord, SourceType, AudienceTag, Section
from src.utils.hashing import generate_stable_hash


class THLAPIAdapter:
    """
    Adapter for THL Open Data API.
    Provides machine-readable access to Finnish public health datasets.
    """
    
    BASE_URL = "https://data.thl.fi/api/3/action"
    TIMEOUT = 30
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'MedicalAssistantMVP/0.1.0',
            'Accept': 'application/json'
        })
    
    def fetch_dataset_metadata(self, dataset_id: str) -> Optional[Dict]:
        """
        Fetch metadata for a specific dataset.
        
        Args:
            dataset_id: THL dataset identifier
            
        Returns:
            Dataset metadata dictionary or None
        """
        url = f"{self.BASE_URL}/package_show"
        params = {'id': dataset_id}
        
        try:
            response = self.session.get(url, params=params, timeout=self.TIMEOUT)
            response.raise_for_status()
            data = response.json()
            
            if data.get('success'):
                return data.get('result')
            else:
                logger.error(f"API error: {data.get('error')}")
                return None
        except requests.RequestException as e:
            logger.error(f"Request failed: {e}")
            return None
    
    def fetch_dataset_list(self, limit: int = 100) -> List[Dict]:
        """
        Fetch list of available datasets.
        
        Args:
            limit: Maximum number of datasets to return
            
        Returns:
            List of dataset metadata dictionaries
        """
        url = f"{self.BASE_URL}/package_list"
        params = {'limit': limit}
        
        try:
            response = self.session.get(url, params=params, timeout=self.TIMEOUT)
            response.raise_for_status()
            data = response.json()
            
            if data.get('success'):
                return data.get('result', [])
            else:
                logger.error(f"API error: {data.get('error')}")
                return []
        except requests.RequestException as e:
            logger.error(f"Request failed: {e}")
            return []
    
    def fetch_resource_data(self, resource_id: str, limit: int = 1000) -> Optional[Dict]:
        """
        Fetch data from a specific resource.
        
        Args:
            resource_id: THL resource identifier
            limit: Maximum number of records to fetch
            
        Returns:
            Resource data dictionary or None
        """
        url = f"{self.BASE_URL}/datastore_search"
        params = {
            'resource_id': resource_id,
            'limit': limit
        }
        
        try:
            response = self.session.get(url, params=params, timeout=self.TIMEOUT)
            response.raise_for_status()
            data = response.json()
            
            if data.get('success'):
                return data.get('result')
            else:
                logger.error(f"API error: {data.get('error')}")
                return None
        except requests.RequestException as e:
            logger.error(f"Request failed: {e}")
            return None
    
    def create_document_from_dataset(self, dataset_id: str, resource_id: str) -> Optional[DocumentRecord]:
        """
        Create a DocumentRecord from THL dataset.
        
        Args:
            dataset_id: Dataset identifier
            resource_id: Resource identifier
            
        Returns:
            DocumentRecord or None
        """
        metadata = self.fetch_dataset_metadata(dataset_id)
        if not metadata:
            return None
        
        resource_data = self.fetch_resource_data(resource_id)
        if not resource_data:
            return None
        
        # Convert data to text synopsis for RAG
        content_text = self._create_data_synopsis(metadata, resource_data)
        
        # Generate stable hash
        doc_id = generate_stable_hash(content_text + dataset_id)
        
        # Create sections from data
        sections = self._create_sections_from_data(resource_data)
        
        # Determine audience tags
        audience_tags = self._determine_audience_tags(content_text)
        
        doc = DocumentRecord(
            doc_id=doc_id,
            source_org="thl",
            source_url=f"https://data.thl.fi/dataset/{dataset_id}",
            source_type=SourceType.API,
            title=metadata.get('title', dataset_id),
            language="FI",
            published_at=self._parse_date(metadata.get('metadata_created')),
            retrieved_at=datetime.now(),
            version=metadata.get('version', '1.0'),
            checksum=generate_stable_hash(content_text),
            license=metadata.get('license_title', 'CC BY 4.0'),
            usage_rights=metadata.get('license_title', 'Open data license'),
            content_text=content_text,
            sections=sections,
            audience_tags=audience_tags
        )
        
        return doc
    
    def _create_data_synopsis(self, metadata: Dict, resource_data: Dict) -> str:
        """Create a text synopsis of the dataset for RAG."""
        synopsis_parts = []
        
        # Dataset title and description
        synopsis_parts.append(f"Dataset: {metadata.get('title', 'Unknown')}")
        synopsis_parts.append(f"Description: {metadata.get('notes', 'No description')}")
        synopsis_parts.append("")
        
        # Data summary
        records = resource_data.get('records', [])
        fields = resource_data.get('fields', [])
        
        synopsis_parts.append(f"Total records: {len(records)}")
        synopsis_parts.append(f"Fields: {', '.join([f['id'] for f in fields])}")
        synopsis_parts.append("")
        
        # Sample records as text
        synopsis_parts.append("Sample data:")
        for i, record in enumerate(records[:10]):  # First 10 records
            record_text = ", ".join([f"{k}: {v}" for k, v in record.items()])
            synopsis_parts.append(f"  Record {i+1}: {record_text}")
        
        return "\n".join(synopsis_parts)
    
    def _create_sections_from_data(self, resource_data: Dict) -> List[Section]:
        """Create sections from resource data."""
        sections = []
        records = resource_data.get('records', [])
        
        # Group records by meaningful categories if possible
        if records:
            sections.append(Section(
                heading="Data Records",
                anchor="#data-records",
                content=f"Total {len(records)} records available"
            ))
        
        return sections
    
    def _determine_audience_tags(self, content: str) -> List[AudienceTag]:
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
    
    def _parse_date(self, date_str: Optional[str]) -> Optional[datetime]:
        """Parse date string from API response."""
        if not date_str:
            return None
        
        try:
            return datetime.fromisoformat(date_str.replace('Z', '+00:00'))
        except (ValueError, AttributeError):
            return None
