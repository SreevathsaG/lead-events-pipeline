# Lead Lifecycle Data Engineering Project

## Overview

This project implements an end-to-end lead lifecycle data pipeline.

It performs:

1. Incremental data extraction from Azure Database for PostgreSQL  
2. Data movement using Azure Data Factory (ADF)  
3. Loading into Snowflake (raw `LEADS` table)  
4. Transformation into lifecycle events (`LEAD_EVENTS`) using Python  
5. Idempotent upsert into Snowflake  

The solution is designed for extensibility, maintainability, and production readiness.

---

# Final Architecture

Azure Database for PostgreSQL (Flexible Server)
        ↓
Azure Data Factory (AutoResolveIntegrationRuntime)
        ↓
Snowflake (LEADS table)
        ↓
Python Transformation Layer
        ↓
Snowflake (LEAD_EVENTS table)

---

# Why Azure PostgreSQL (Flexible Server)?

Self-hosted Integration Runtime is not supported on macOS.

Therefore:
- The source database was deployed as Azure Database for PostgreSQL (Flexible Server).
- Azure-managed AutoResolveIntegrationRuntime was used in ADF.
- No self-hosted IR is required.

---

# Repository Structure

.
├── adf/                     # ADF Git-mode artifacts (datasets, pipelines, triggers)
├── data/                    # Sample CSV (optional seeding)
├── sql/
│   ├── azure_postgres/      # PostgreSQL setup scripts
│   └── snowflake/           # Snowflake warehouse & table setup
├── src/                     # Python application code
│   ├── config/
│   ├── models/
│   ├── services/
│   ├── transformations/
│   └── utils/
├── tests/                   # Unit tests
├── main.py                  # Pipeline entrypoint
├── pytest.ini
├── requirements.txt
└── README.md

---

# Part 1 — Azure Database for PostgreSQL

Database setup scripts:

sql/azure_postgres/
  01_create_database.sql
  02_create_table.sql
  03_insert_data.sql

Tables Created:

Leads
- Id (UUID)
- State (0–3)
- CreatedDateUtc
- CancellationRequestDateUtc
- CancellationDateUtc
- CancellationRejectionDateUtc
- SoldEmployee
- CancelledEmployee
- UpdatedDateUtc

PIPELINE_WATERMARK
- TABLE_NAME
- LAST_LOADED_UTC

Watermark initialized to:
1900-01-01 00:00:00

---

# Part 2 — Azure Data Factory

ADF performs:

- Incremental extraction from PostgreSQL
- Watermark-based filtering
- Load into Snowflake LEADS
- Trigger every 30 minutes

## GitHub Integration

ADF is connected to GitHub.

Branch structure:

- main → development artifacts (datasets, linked services, pipeline, trigger)
- adf_publish → ARM template deployment artifacts

Artifacts stored under:
Additionally, the /arm_template folder contains the published ARM templates
generated from the adf_publish branch after clicking Publish in ADF Studio.

- /adf            → Development artifacts (main branch)
- /arm_template   → Deployment-ready ARM templates


This enables:
- Version control
- Collaboration
- CI/CD readiness
- Reproducible deployments

---

## Incremental Load Design

Pipeline:
PL_IncrementalLoad_PostgresToSnowflake

Trigger:
TR_Incremental_Leads_30Min

Mechanism:
- Reads LAST_LOADED_UTC from PIPELINE_WATERMARK
- Extracts records with UPDATED_DATE_UTC > watermark
- Loads into Snowflake
- Updates watermark after successful load

Ensures:
- No duplicates
- No full reload
- Idempotent execution

---

# Part 3 — Snowflake Setup

Script:

sql/snowflake/01_snowflake_setup.sql

Creates:

- Virtual warehouse (LEAD_WH)
- Database (LEAD_MANAGEMENT)
- Schema (LEADS_SCHEMA)
- Table LEADS
- Table LEAD_EVENTS
- Watermark table

---

# Part 4 — Python Transformation Layer

The Python layer transforms raw leads into lifecycle events.

Business Rules:

State 0 → LeadSold → CreatedDateUtc → SoldEmployee  
State 1 → CancellationRequested → CancellationRequestDateUtc → UNKNOWN  
State 2 → CancellationConfirmed → CancellationDateUtc → CancelledEmployee  
State 3 → CancellationRejected → CancellationRejectionDateUtc → UNKNOWN  

Each lead produces exactly one lifecycle event.

---

## Run Locally

Create environment:

python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

Run pipeline:

python main.py

Run tests:

pytest

All tests must pass.

---

# Unit Testing

Tests cover:

- Event type correctness
- Event date selection
- Employee mapping
- Invalid state handling
- Idempotent behavior
- Empty input handling

18 unit tests validate transformation logic.

---

# Email Alerts on Failure (Design Provided)

Due to Azure tenant permission limitations, email alerts were not executed.

Recommended implementation:

Option 1 — Logic App + Web Activity

1. Create Logic App with HTTP trigger
2. Add email action (Outlook / SendGrid)
3. Add Web activity in ADF on failure dependency
4. POST pipeline run details to Logic App

Option 2 — Azure Monitor Alerts

1. Enable ADF diagnostic logs
2. Send logs to Log Analytics
3. Create alert rule with Action Group (Email)

---

# Extensibility & Maintainability

- Clear separation of concerns (config, services, transformation)
- No secrets in code
- Environment-based configuration
- Git-controlled ADF artifacts
- ARM template export available
- Watermark-driven incremental loads
- Unit-tested business logic

---

# Result

The solution delivers:

- Incremental ingestion
- Git-integrated ADF
- Snowflake data model
- Python transformation engine
- Production-ready structure
- Testable business logic
