"""
PII Risk Scanner Module
Detects potential personally identifiable information in text content.
Defense-in-depth scanning even for public corpora.
"""

import re
from typing import Dict, List, Tuple
from loguru import logger


class PIIScanner:
    """
    Scans text for potential PII patterns.
    Implements defense-in-depth scanning for public data.
    """
    
    # PII patterns to detect
    PATTERNS = {
        'email': r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
        'phone_fi': r'(?:\+358|0)\d{9,10}',
        'phone_intl': r'\b\+\d{1,3}\s?\d{3,14}\b',
        'ssn_fi': r'\b\d{6}[A+-]\d{4}\b',  # Finnish personal identity code
        'ip_address': r'\b(?:\d{1,3}\.){3}\d{1,3}\b',
        'credit_card': r'\b(?:\d{4}[-\s]?){3}\d{4}\b',
        'full_name': r'\b[A-Z][a-z]{2,}\s[A-Z][a-z]{2,}\b',  # Potential full names
        'address': r'\b\d{1,5}\s[A-Z][a-z]+(?:\s[A-Z][a-z]+)*\s(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Drive|Dr|Lane|Ln|Way|Court|Ct|Place|Pl)\b',
    }
    
    def __init__(self, risk_threshold: float = 0.5):
        self.risk_threshold = risk_threshold
    
    def scan_text(self, text: str) -> Dict:
        """
        Scan text for PII patterns.
        
        Args:
            text: Text content to scan
            
        Returns:
            Dictionary with scan results
        """
        if not text:
            return {
                'pii_risk': 'low',
                'risk_score': 0.0,
                'findings': [],
                'patterns_matched': []
            }
        
        findings = []
        patterns_matched = []
        
        for pattern_name, pattern in self.PATTERNS.items():
            matches = re.finditer(pattern, text)
            match_list = list(matches)
            
            if match_list:
                patterns_matched.append(pattern_name)
                for match in match_list:
                    findings.append({
                        'pattern': pattern_name,
                        'match': match.group()[:20] + '...' if len(match.group()) > 20 else match.group(),
                        'position': match.start()
                    })
        
        # Calculate risk score
        risk_score = self._calculate_risk_score(findings, len(text))
        
        # Determine risk level
        if risk_score >= self.risk_threshold:
            risk_level = 'high'
        elif risk_score >= self.risk_threshold * 0.5:
            risk_level = 'medium'
        else:
            risk_level = 'low'
        
        return {
            'pii_risk': risk_level,
            'risk_score': risk_score,
            'findings': findings,
            'patterns_matched': patterns_matched
        }
    
    def _calculate_risk_score(self, findings: List[Dict], text_length: int) -> float:
        """
        Calculate PII risk score based on findings.
        
        Args:
            findings: List of PII findings
            text_length: Length of the scanned text
            
        Returns:
            Risk score between 0.0 and 1.0
        """
        if not findings:
            return 0.0
        
        # Weight different patterns by severity
        severity_weights = {
            'ssn_fi': 1.0,
            'email': 0.7,
            'phone_fi': 0.6,
            'phone_intl': 0.5,
            'credit_card': 0.9,
            'ip_address': 0.3,
            'full_name': 0.4,
            'address': 0.5
        }
        
        total_weight = sum(severity_weights.get(f['pattern'], 0.5) for f in findings)
        
        # Normalize by text length (longer texts can have more matches naturally)
        normalized_weight = total_weight / max(1, text_length / 1000)
        
        return min(1.0, normalized_weight)
