"""
Quality Gates Module
Implements quality checks and reporting for the ingestion pipeline.
"""

from typing import List, Dict
from loguru import logger

from src.stores.document_store import DocumentRecord
from src.stores.vector_store import ChunkRecord


class QualityGates:
    """
    Implements quality gates for the ingestion pipeline.
    """
    
    def __init__(self, min_extraction_quality: float = 0.7, 
                 max_boilerplate_ratio: float = 0.3,
                 dedup_threshold: float = 0.95):
        """
        Initialize quality gates.
        
        Args:
            min_extraction_quality: Minimum extraction quality score
            max_boilerplate_ratio: Maximum acceptable boilerplate ratio
            dedup_threshold: Similarity threshold for deduplication
        """
        self.min_extraction_quality = min_extraction_quality
        self.max_boilerplate_ratio = max_boilerplate_ratio
        self.dedup_threshold = dedup_threshold
    
    def check_extraction_quality(self, doc: DocumentRecord) -> bool:
        """
        Check if document meets extraction quality threshold.
        
        Args:
            doc: DocumentRecord to check
            
        Returns:
            True if quality is acceptable
        """
        # Check if content is non-empty
        if not doc.content_text or len(doc.content_text.strip()) < 50:
            logger.warning(f"Document {doc.doc_id} has insufficient content")
            return False
        
        # Check sections
        if not doc.sections:
            logger.warning(f"Document {doc.doc_id} has no sections")
            return False
        
        return True
    
    def check_boilerplate_ratio(self, doc: DocumentRecord) -> bool:
        """
        Check if boilerplate ratio is acceptable.
        
        Args:
            doc: DocumentRecord to check
            
        Returns:
            True if boilerplate ratio is acceptable
        """
        # This would be calculated during parsing
        # For now, we check quality flags
        if 'high_boilerplate' in [f.value for f in doc.quality_flags]:
            return False
        
        return True
    
    def check_deduplication(self, doc: DocumentRecord, existing_docs: List[DocumentRecord]) -> bool:
        """
        Check if document is duplicate of existing documents.
        
        Args:
            doc: DocumentRecord to check
            existing_docs: List of existing documents
            
        Returns:
            True if not a duplicate
        """
        for existing in existing_docs:
            if doc.doc_id == existing.doc_id:
                logger.warning(f"Duplicate document detected: {doc.doc_id}")
                return False
            
            # Check content similarity (simplified)
            similarity = self._calculate_similarity(doc.content_text, existing.content_text)
            if similarity >= self.dedup_threshold:
                logger.warning(f"High similarity detected between {doc.doc_id} and {existing.doc_id}")
                return False
        
        return True
    
    def check_pii_risk(self, doc: DocumentRecord) -> bool:
        """
        Check if PII risk is acceptable.
        
        Args:
            doc: DocumentRecord to check
            
        Returns:
            True if PII risk is low
        """
        if doc.pii_risk == 'high':
            logger.warning(f"High PII risk for document {doc.doc_id}")
            return False
        
        return True
    
    def run_all_checks(self, doc: DocumentRecord, existing_docs: List[DocumentRecord] = None) -> Dict:
        """
        Run all quality checks on a document.
        
        Args:
            doc: DocumentRecord to check
            existing_docs: List of existing documents for dedup check
            
        Returns:
            Dictionary with check results
        """
        if existing_docs is None:
            existing_docs = []
        
        results = {
            'doc_id': doc.doc_id,
            'extraction_quality': self.check_extraction_quality(doc),
            'boilerplate_ratio': self.check_boilerplate_ratio(doc),
            'deduplication': self.check_deduplication(doc, existing_docs),
            'pii_risk': self.check_pii_risk(doc),
            'passed': True
        }
        
        # Overall pass/fail
        results['passed'] = all([
            results['extraction_quality'],
            results['boilerplate_ratio'],
            results['deduplication'],
            results['pii_risk']
        ])
        
        return results
    
    def _calculate_similarity(self, text1: str, text2: str) -> float:
        """
        Calculate text similarity (simplified Jaccard similarity).
        
        Args:
            text1: First text
            text2: Second text
            
        Returns:
            Similarity score between 0.0 and 1.0
        """
        if not text1 or not text2:
            return 0.0
        
        # Simple word-based similarity
        words1 = set(text1.lower().split())
        words2 = set(text2.lower().split())
        
        if not words1 or not words2:
            return 0.0
        
        intersection = words1.intersection(words2)
        union = words1.union(words2)
        
        return len(intersection) / len(union)
    
    def generate_quality_report(self, documents: List[DocumentRecord]) -> Dict:
        """
        Generate quality report for a list of documents.
        
        Args:
            documents: List of DocumentRecords
            
        Returns:
            Quality report dictionary
        """
        report = {
            'total_documents': len(documents),
            'passed_quality': 0,
            'failed_quality': 0,
            'quality_flags': {},
            'pii_risk_distribution': {
                'low': 0,
                'medium': 0,
                'high': 0
            }
        }
        
        for doc in documents:
            # Count quality flags
            for flag in doc.quality_flags:
                flag_value = flag.value
                report['quality_flags'][flag_value] = report['quality_flags'].get(flag_value, 0) + 1
            
            # Count PII risk
            report['pii_risk_distribution'][doc.pii_risk] = report['pii_risk_distribution'].get(doc.pii_risk, 0) + 1
            
            # Check quality
            results = self.run_all_checks(doc)
            if results['passed']:
                report['passed_quality'] += 1
            else:
                report['failed_quality'] += 1
        
        report['pass_rate'] = report['passed_quality'] / max(1, report['total_documents'])
        
        return report
