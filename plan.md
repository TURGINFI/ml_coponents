Key principle: For your MVP, do not ingest any patient-level or identifiable health data. Health data is “special category” under GDPR and is heavily restricted. 
Instead, build your medical assistant on official public health data + evidence-based guidelines.

1) Step‑1 Objective (What this ingestion step must produce)
✅ Output A — Canonical “Document Store” (structured)
A normalized record for every ingested item:

doc_id (stable hash)
source_org, source_url, source_type (API/HTML/PDF/etc.)
title, language (FI/SV/EN)
published_at, retrieved_at, version,checksum
license, usage_rights, jurisdiction=FI/EU
content_text (clean extracted text)
sections[] with anchors (heading/page/url fragment)
citations[] (URLs, dataset IDs, page refs)
audience_tags (patient / nurse / doctor)
quality_flags (parse quality, dedupe match, boilerplate ratio)
pii_risk (should be “low” for public corpora, but still check)

This “document store” is what makes your RAG traceable and auditable. [gdprinfo.eu], [kanta.fi]
✅ Output B — Vector Store (embeddings)
For retrieval later:

chunk_id, doc_id
chunk_text (bounded-size)
embedding
chunk_metadata (audience tags, topic tags, reliability tier, citation anchor)

THL explicitly supports open, machine-readable access via open APIs for many datasets; your system should capture provenance for every chunk. [gdprinfo.eu], [kanta.fi]

2) Data Usage Boundaries (Non‑negotiable safeguards)
2.1 Allowed data (public/open only)
You will ingest only sources that are:

Official or nationally recognized, and
Public/open, with clear reuse rights and provenance. [gdprinfo.eu], [fhir.fi]

Recommended MVP sources (Finland-focused):

THL Open Data + APIs (official public health datasets; open data contains no personal/confidential information and is licensed for reuse with attribution). [gdprinfo.eu], [gdpr-library.com]
Avoindata.fi (Finland’s national open data catalogue aggregating datasets/APIs; best for discovery and metadata). [fhir.fi], [stm.fi]
Current Care Guidelines (Käypä hoito / Duodecim) (evidence-based national clinical practice guidelines; very high value for grounding medical answers). [findata.fi], [simplifier.net]

2.2 Disallowed in this phase

Any patient-level data (even pseudonymized) — health data is special category under GDPR. [stm.fi], [yhteistyotilat.fi]
Kanta archives / restricted registers — those are governed by national healthcare information laws and require strict processes and assessments; not “public data”. [hel.fi], [kaypahoito.fi]
Secondary use register datasets via Findata — requires permit process under the Secondary Use Act (for later phases). [healthhubfinland.eu], [findata.fi]

2.3 Purpose boundary (write this into your product spec)
Your assistant should be explicitly:

Informational and retrieval-based, grounded in the ingested sources
Not a diagnostic tool; when evidence is missing, it escalates to professional advice

This aligns your behavior with safer medical guidance usage and reduces operational risk. [findata.fi], [yhteistyotilat.fi]

3) Data Quality Criteria (what gets in vs rejected)
3.1 Source eligibility checks
A source/document is eligible only if it has:

Authority (THL / national guideline publisher / official portal) [gdprinfo.eu], [findata.fi]
Provenance (stable URL or dataset ID, retrieval timestamp) [fhir.fi], [kanta.fi]
License/terms that allow use (THL open data uses an open license model and explicitly notes the data is open). [gdprinfo.eu], [linkedin.com]

3.2 Content integrity checks

Must be parseable to text with acceptable extraction quality (OCR permitted if needed) [kanta.fi], [gdprinfo.eu]
Must pass dedup/version control (ETag/Last-Modified/hash comparisons) [kanta.fi], [fhir.fi]
Must be non-personal for public corpora (still run scanning as defense-in-depth) [gdprinfo.eu], [yhteistyotilat.fi]


4) Collection Strategy (where to get data + how to fetch it)
4.1 Build a “Source Registry” first (governed ingestion)
Create a registry (YAML/DB) that lists:

source_id, name, tier (1=official open data, 2=guidelines)
retrieval_method (API/catalog/web)
allowed_content_types (datasets, guideline pages, PDFs)
license and attribution requirements
refresh_schedule
robots/terms flags for web sources

This prevents accidental ingestion of non-approved sources and enforces governance. [fhir.fi], [gdprinfo.eu]
4.2 Preferred method: API ingestion (THL)
THL provides open data and mentions open APIs for machine-readable access. [gdprinfo.eu], [kanta.fi]
Process:

Pull dataset metadata (title, dimensions, update times)
Pull data in chunks/pages (avoid huge payloads)
Store raw JSON replies (immutable “bronze”)
Normalize into canonical docs (“silver”)
Create RAG-friendly descriptions for tables (“gold”)

4.3 Discovery method: Avoindata.fi catalogue
Use Avoindata.fi to:

discover datasets/APIs,
capture canonical metadata (publisher, license, update cadence), and
link out to the authoritative endpoint for ingestion. [fhir.fi], [stm.fi]

4.4 Guideline ingestion: Käypä hoito (web content)
Käypä hoito provides national guideline pages (Finnish/Swedish; many abstracts in English) and is one of the most valuable sources for clinical grounding. [findata.fi], [simplifier.net]
Process (terms-aware):

Fetch HTML pages at a polite rate
Extract main content, preserve headings and “Updated” date
Store HTML snapshot + extracted text
Version by checksum and guideline update date


5) Format-Agnostic Ingestion Pipeline (supports XML/HTML/PDF/TXT/DOCX/XLSX/images)
Design ingestion as a consistent set of stages:
5.1 Pipeline stages (reusable services)
Stage 0 — Intake

Accept: URL/API response/file drop
Attach: source_id, retrieved_at, mime_type [gdprinfo.eu], [fhir.fi]

Stage 1 — Parse & Extract
By type:

HTML: boilerplate removal; keep headings/anchors for citations [findata.fi], [simplifier.net]
PDF: text extraction; OCR if scanned; keep page index for citations [gdprinfo.eu], [kanta.fi]
TXT/MD: normalize encoding; preserve sections if headers exist [gdprinfo.eu], [stm.fi]
DOCX: extract headings/paragraphs/tables; ignore author metadata if not necessary (minimization) [yhteistyotilat.fi], [stm.fi]
XLSX/CSV: parse sheets; infer schema; convert to data+text synopsis for RAG [linkedin.com], [gdprinfo.eu]
XML: parse into structured JSON; preserve element paths for traceability [kanta.fi], [gdprinfo.eu]
Images: OCR only if it’s document-like; otherwise avoid storing unnecessary image content [yhteistyotilat.fi], [stm.fi]

Stage 2 — Normalize
Convert everything into the canonical “document” schema and store it. [kanta.fi], [gdprinfo.eu]
Stage 3 — Clean

Remove duplicated headers/footers, navigation menus
Fix whitespace, punctuation, encoding
Normalize units/symbols where safe (µg, mmol/L)
De-duplicate documents by hash/version

This improves retrieval accuracy and reduces hallucination risk. [kanta.fi], [findata.fi]
Stage 4 — Risk Scan (defense-in-depth)
Even though you’re using public data, run basic scans to avoid accidental PII ingestion:

emails, phone numbers, addresses, IDs, full names in internal uploads (if any later)
mark pii_risk; reject/quarantine if above threshold

Health data is sensitive under GDPR, so this step is a strong safety habit. [yhteistyotilat.fi], [stm.fi]
Stage 5 — Chunk for RAG
Chunk by:

guideline headings / sections first
then size-based chunking with overlap

Attach metadata:

audience_tag: patient vs professional
reliability_tier: vs “open statistics”
citation_anchor: URL + heading + page number

Guidelines are explicitly meant to support care decisions and public understanding, so role tagging is natural and crucial. [findata.fi], [simplifier.net]
Stage 6 — Embed & Index

Generate embeddings on chunk_text
Write to vector DB with doc_id/chunk_id
Keep deletion linkage for re-indexing (license updates, takedown requests)

THL’s open data model and APIs make it practical to rebuild indexes when updates happen. [gdprinfo.eu], [kanta.fi]

6) Role-Aware Data Strategy (patients + professionals)
Because your assistant serves both groups, your ingestion needs role-aware labeling at ingest time:
6.1 Audience tagging rules (simple, effective)

Patient-friendly content

public guideline summaries, prevention advice, self-care, general explanations


Professional content

diagnostic criteria, treatment algorithms, medication details, clinical monitoring sections



Guidelines are used by professionals and accessible to the public; labeling helps you generate safe, appropriate responses. [findata.fi], [simplifier.net]
6.2 Retrieval boundary by role
At query time (later step), retrieval uses metadata filters:

Patient role → “patient_tag=true” + high caution + simplified language
Professional role → includes more technical chunks and clinical terms

This lets you reuse the same corpus while controlling output scope. [findata.fi], [yhteistyotilat.fi]

7) GDPR / EU / Finnish Compliance (for public data only)
Even with public/open data, implement these compliance habits now:
7.1 Legal positioning

You are processing non-personal public datasets (e.g., THL open data) and public guideline content. THL explicitly notes open data does not include personal/confidential info. [gdprinfo.eu], [gdpr-library.com]
You are not processing patient records, avoiding GDPR special category health data issues. [stm.fi], [yhteistyotilat.fi]

7.2 Governance controls

Provenance + audit logs: store source URL/ID, retrieval time, transformations (hash chain). [kanta.fi], [gdprinfo.eu]
License compliance: store license/attribution fields and show citations in answers. [gdprinfo.eu], [linkedin.com]
Data minimization: don’t store unnecessary metadata (e.g., author names from DOCX if not needed). [yhteistyotilat.fi], [stm.fi]

7.3 Finnish-law awareness (future-proofing)
While you’re not using restricted data now, document that:

Patient/client data processing in Finland is governed by national acts (Client Data Act / Kanta requirements). [hel.fi], [kaypahoito.fi]
Secondary use of register data requires permit processes (Findata / Secondary Use Act). [healthhubfinland.eu], [findata.fi]

This makes it clear you intentionally chose the public-data-only path.

8) Concrete Deliverables (what you should build in Step‑1)
Deliverable 1 — Source Registry + Policy File (Week 1)

Approved sources (THL, Avoindata catalogue feeds, Käypä hoito pages)
License rules, refresh schedule, allowed formats [gdprinfo.eu], [fhir.fi]

Deliverable 2 — Ingestion Orchestrator (Week 1–2)
A service that runs:

fetch → extract → normalize → clean → scan → chunk → embed → index
and writes:
Document Store + Vector Store [gdprinfo.eu], [kanta.fi]

Deliverable 3 — Parsers for Formats (Week 2–3)

HTML extractor (guidelines)
API adapter (THL open APIs)
PDF parser + OCR fallback
CSV/XLSX parser with schema inference
XML parser
Image OCR path with strict safeguards [kanta.fi], [yhteistyotilat.fi]

Deliverable 4 — Quality Gates + Reports (Week 3)

extraction quality score
dup/version report
chunk coverage report
“what changed since last run” report [kanta.fi], [gdprinfo.eu]


9) Suggested MVP Scope (so you finish fast, correctly)
Start small and high-quality:

THL open datasets via API: pick 2–3 high-value cubes first (e.g., ICD-10 diagnosis statistics, infectious disease incidence, vaccinations). [gdprinfo.eu], [kanta.fi]
Käypä hoito: ingest guideline pages for top 10 conditions (diabetes, hypertension, asthma, depression, etc.), preserving “Updated date” and citations. [findata.fi], [simplifier.net]
Avoindata.fi: use as discovery + metadata only, then ingest from the authoritative publisher endpoints. [fhir.fi], [stm.fi]

This gives you a strong, Finnish-relevant RAG base without touching restricted data.