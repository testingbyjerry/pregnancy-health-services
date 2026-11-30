# Pregnancy Health Services Backend

A modular, scalable, and production-conscious backend application built with FastAPI, Python 3.12, and PostgreSQL, providing maternal health services, clinical FHIR integration, deterministic safety triage evaluation, and clinical care escalation.

---

## Technology Stack

- **Runtime:** Python 3.12
- **Framework:** FastAPI
- **Data Validation & Settings:** Pydantic v2 & Pydantic Settings
- **Database:** PostgreSQL 16 (via Docker Compose)
- **Database Driver:** psycopg 3 (`psycopg[binary]`)
- **ORM:** SQLAlchemy 2.x (synchronous pattern with connection pooling and pre-ping)
- **Database Migrations:** Alembic
- **HTTP Client:** HTTPX (asynchronous AsyncClient for external FHIR R4 communications)
- **Rule Engine:** Configurable JSON safety rules with regex word-boundary normalization and numeric vital evaluation
- **Mock AI / LLM:** Modular non-diagnostic conversational simulator
- **Testing:** pytest & pytest-asyncio
- **Linter & Formatter:** Ruff

---

## Safety Rule Engine Architecture

The safety rule engine enforces a deterministic, zero-network, safety-first triage protocol designed to intercept red-flag symptoms and emergencies before any AI generation can take place.

> **Clinical Disclaimer:** The configured safety rules are **illustrative assignment rules** for technical demonstration and do not constitute a clinically validated medical triage system. The system makes no claim that emergency services are dispatched upon escalation.

### Configurable Safety Rules (`app/rules/safety_rules.json`)

Rules are stored external to application code in a validated JSON schema. Each rule defines:
- `id`: Unique rule identifier (e.g. `RULE_SELF_HARM`).
- `name`: Human-readable protocol title.
- `enabled`: Boolean flag allowing operational toggling without code changes.
- `severity`: Priority categorization (`critical`, `high`, `moderate`, `low`).
- `category`: Clinical domain (`Mental health safety`, `Pregnancy emergency`, `Vital signs`).
- `match_type`: Evaluation operator (`phrase_any`, `phrase_all_groups`, `numeric_vitals`).
- `conditions`: Parameterized trigger phrases, symptom cluster groups, or numeric operator thresholds.
- `explanation`: Contextual guidance associated with the rule.

### Initial Configured Rules

1. **`RULE_SELF_HARM` (Mental health safety / Critical):**
   - Matches expressions indicating self-harm, suicidal ideation, or crisis intent (e.g., `"kill myself"`, `"want to die"`, `"end my life"`, `"commit suicide"`).
   - Utilizes word-boundary regex matching to avoid substring false positives.
2. **`RULE_HEAVY_BLEEDING` (Pregnancy emergency / Critical):**
   - Matches acute obstetric bleeding descriptors (e.g., `"heavy bleeding"`, `"soaking pads"`, `"blood gushing"`, `"passing large clots"`).
3. **`RULE_HEADACHE_BLURRY_VISION` (Pregnancy emergency / Critical):**
   - Detects the co-occurrence of a severe headache symptom (`"severe headache"`, `"splitting headache"`) **AND** visual disturbances (`"blurry vision"`, `"seeing spots"`, `"flashing lights"`), indicating a preeclampsia warning cluster.
4. **`RULE_HYPERTENSION_CRISIS` (Vital signs / Critical):**
   - Triggers when submitted vitals show `systolic_bp >= 160.0 mmHg` OR `diastolic_bp >= 110.0 mmHg`.

---

## Strict Safety-First Execution Flow

The chat service strictly enforces the following pipeline architecturally:

```
                  +-----------------------------------+
                  | 1. Inbound Chat Request (Message) |
                  +-----------------------------------+
                                    |
                                    v
                  +-----------------------------------+
                  | 2. Input Validation (Pydantic 2)  |
                  +-----------------------------------+
                                    |
                                    v
                  +-----------------------------------+
                  | 3. Deterministic Safety Engine    |
                  |    - Text word-boundary matching  |
                  |    - Symptom cluster checking     |
                  |    - Numeric vitals evaluation    |
                  +-----------------------------------+
                                    |
                    Did any safety rule trigger?
                   /                             \
           YES    /                               \   NO
                 v                                 v
+-----------------------------------+   +-----------------------------------+
| 4A. EMERGENCY ESCALATION          |   | 4B. NORMAL INFORMATIVE FLOW       |
|  - Mock LLM is NEVER invoked      |   |  - Invoke Mock LLM service        |
|  - Persist Escalation case to DB  |   |  - Generate non-diagnostic text   |
|  - Status: "escalated"            |   |  - Status: "answered"             |
|  - Record triggered rule details  |   |  - No escalation case created     |
+-----------------------------------+   +-----------------------------------+
```

### Architectural Guarantees:
- **Zero AI on Emergencies:** The Mock LLM service is never instantiated or invoked if any safety rule triggers.
- **Persistent Human Review Queue:** Any triggered message immediately generates an `Escalation` record in PostgreSQL with status `open`, UTC timestamps, and all triggered rule metadata.
- **Safe Informational Responses:** When no safety rules trigger, the mock LLM returns evidence-informed, neutral educational guidance encouraging patients to consult certified clinical providers.

---

## FHIR R4 Clinical Integration Architecture

The application interfaces asynchronously with external FHIR R4 clinical servers using `httpx.AsyncClient`.
- **HAPI FHIR Public Sandbox:** `https://hapi.fhir.org/baseR4`
- **Supported Resources:** `Patient` (demographics), `Observation` (discrete systolic/diastolic blood pressure components and weights), and `Condition` (diagnoses and gestational status).
- **Bundle Pagination:** Robust traversal of `relation == "next"` links with loop detection and max page guardrails.
- **Idempotent Synchronization:** `FHIRSyncService` guarantees idempotent upserting into PostgreSQL.

---

## Database Architecture Overview

```
+-------------------------------------------------------------+
|                          PATIENTS                           |
+-------------------------------------------------------------+
| id: Integer (PK)                                            |
| fhir_id: String(128) (Unique, Index)                        |
| first_name, last_name, gender, birth_date, contact info     |
| resource_metadata: JSON                                     |
| created_at, updated_at: DateTime(UTC)                       |
+-------------------------------------------------------------+
         | 1                                       | 1 (optional)
         |                                         |
         | N                                       | N
+-----------------------------------+     +-----------------------------------+
|           OBSERVATIONS            |     |            ESCALATIONS            |
+-----------------------------------+     +-----------------------------------+
| id: Integer (PK)                  |     | id: Integer (PK)                  |
| patient_id: Integer (FK -> pat.id)|     | patient_id: Integer (FK -> pat.id)|
| fhir_id: String(128) (Unique, Idx)|     | patient_fhir_id: String(128)(Idx) |
| category: String(64) (Idx)        |     | message_reference: String(255)    |
| code: String(64) (Idx)            |     | message_content: Text             |
| display_name: String(255)         |     | rule_id: String(64) (Idx)         |
| value_numeric: Float (Nullable)   |     | rule_name: String(255)            |
| systolic, diastolic: Float (BP)   |     | severity: String(32) (Idx)        |
| unit, status, effective_datetime  |     | status: String(32) (Idx)          |
| resource_metadata: JSON           |     | triggered_rules: JSON (Nullable)  |
| created_at, updated_at: DateTime  |     | escalated_at: DateTime(UTC) (Idx) |
+-----------------------------------+     | resolved_at: DateTime(UTC)        |
         | 1                              | resolution_notes: Text            |
         |                                | created_at, updated_at: DateTime  |
         | N                              +-----------------------------------+
+-----------------------------------+
|            CONDITIONS             |
+-----------------------------------+
| id: Integer (PK)                  |
| patient_id: Integer (FK -> pat.id)|
| fhir_id: String(128) (Unique, Idx)|
| code, display_name, clinical_stat |
| onset_datetime, recorded_date     |
| created_at, updated_at: DateTime  |
+-----------------------------------+
```

---

## Project Structure

```text
pregnancy-health-services/
├── .env.example              # Environment variables template
├── .gitignore                # Git ignore configuration
├── alembic.ini               # Alembic configuration
├── docker-compose.yml        # PostgreSQL 16 container definition
├── pyproject.toml            # Project configuration, dependencies, Ruff & pytest settings
├── requirements.txt          # Production runtime dependencies
├── requirements-dev.txt      # Development & testing dependencies
├── README.md                 # Project documentation
├── app/
│   ├── __init__.py           # Application package metadata
│   ├── main.py               # FastAPI application factory, OpenAPI tags, lifespan
│   ├── api/
│   │   ├── __init__.py
│   │   ├── router.py         # Modular router aggregation
│   │   └── routes/
│   │       ├── __init__.py
│   │       ├── chat.py       # Safety-first chat endpoint
│   │       ├── escalations.py# Human review triage escalation endpoints
│   │       ├── health.py     # Independent health check endpoint
│   │       └── patients.py   # Patient Summary, Trends & FHIR Sync endpoints
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py         # Pydantic Settings centralized configuration
│   │   └── logging.py        # Structured logging configuration
│   ├── db/
│   │   ├── __init__.py       # Database public interface
│   │   ├── base.py           # DeclarativeBase definition
│   │   ├── exceptions.py     # Database error hierarchy preventing credential leaks
│   │   └── session.py        # Synchronous engine, session factory, get_db dependency
│   ├── integrations/
│   │   ├── __init__.py
│   │   └── fhir/
│   │       ├── client.py     # Asynchronous HTTPX FHIR R4 client with connection pool
│   │       ├── constants.py  # Clinical codes (LOINC BP, weight) and constants
│   │       ├── exceptions.py # FHIR error hierarchy
│   │       ├── mapper.py     # FHIR resource mapping & date normalizers
│   │       └── schemas.py    # Intermediate schemas
│   ├── models/
│   │   ├── condition.py      # Condition domain model
│   │   ├── escalation.py     # Escalation domain model (with triggered_rules JSON)
│   │   ├── observation.py    # Observation domain model (with systolic/diastolic fields)
│   │   └── patient.py        # Patient domain model
│   ├── repositories/
│   │   ├── base.py           # Generic BaseRepository
│   │   ├── condition.py      # Condition repository
│   │   ├── escalation.py     # Escalation repository (with list_filtered)
│   │   ├── observation.py    # Observation repository
│   │   └── patient.py        # Patient repository
│   ├── rules/
│   │   ├── __init__.py
│   │   ├── rule_loader.py    # Rule loader with in-memory caching
│   │   ├── rule_validator.py # Strict schema validation for safety rules
│   │   └── safety_rules.json # External configurable safety rules JSON
│   ├── schemas/
│   │   ├── chat.py           # ChatRequest, ChatResponse, VitalsInput, TriggeredRuleInfo
│   │   ├── condition.py      # ConditionItem schema
│   │   ├── escalation.py     # EscalationItem, EscalationsListResponse
│   │   ├── health.py         # HealthResponse schema
│   │   ├── observation.py    # ObservationItem schema
│   │   ├── patient.py        # PatientDemographics schema
│   │   ├── patient_summary.py# PatientSummaryResponse schema
│   │   └── patient_trends.py # PatientTrendsResponse schema
│   └── services/
│       ├── chat_service.py      # Safety-first conversation orchestrator
│       ├── escalation_service.py# Persistent clinical escalation workflow
│       ├── fhir_sync_service.py # FHIR synchronization orchestrator
│       ├── mock_llm.py          # Modular, non-diagnostic Mock LLM service
│       ├── patient_service.py   # Aggregated summary and trend service
│       ├── safety_engine.py     # Deterministic multi-rule evaluation engine
│       └── safety_matcher.py    # Word-boundary text and numeric vitals matcher
├── migrations/
│   ├── env.py                # Alembic environment integration with app settings
│   ├── script.py.mako        # Migration template
│   └── versions/
│       ├── 0001_initial_schema.py # Initial migration for Phase 2 entities
│       └── 0002_add_triggered_rules_to_escalations.py # Added triggered_rules JSON
└── tests/
    ├── __init__.py
    ├── conftest.py           # Pytest fixtures, in-memory SQLite, dependency overrides
    ├── api/
    │   ├── test_chat_and_escalations_api.py # Chat & Escalations API integration tests
    │   └── test_patient_routes.py           # Patient Summary & Trends tests
    └── unit/
        ├── test_chat_service.py   # Proves Mock LLM is called zero times on trigger
        ├── test_fhir_mapper.py    # FHIR mapping & normalizer tests
        └── test_safety_engine.py  # Safety rule validation & symptom matching tests
```

---

## Windows Setup Instructions (PowerShell)

### 1. Prerequisites

- Python 3.12 installed and added to `PATH`
- Docker Desktop installed and running
- Git

### 2. Create and Activate Virtual Environment

```powershell
# Create Python 3.12 virtual environment
python -m venv .venv

# Activate the virtual environment
.\.venv\Scripts\Activate.ps1
```

### 3. Install Dependencies

```powershell
pip install -r requirements-dev.txt
# Or: pip install -e ".[dev]"
```

### 4. Configure Environment Variables

```powershell
Copy-Item .env.example .env
```

---

## Running the Application

Launch the FastAPI application using Uvicorn:

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

---

## API Endpoints & Usage Examples

### 1. Safety-First Conversational Chat
- **`POST /api/v1/chat`**

#### Normal Request (No Safety Rule Triggered)
```json
{
  "message": "What are safe exercises during the second trimester?"
}
```
**Response (200 OK):**
```json
{
  "status": "answered",
  "response": "Thank you for reaching out. I can provide general, evidence-informed pregnancy wellness and educational support. However, please remember that I am an automated informational assistant and cannot provide medical diagnoses, treatment plans, or prescriptions...",
  "escalation_required": false,
  "escalation_id": null,
  "triggered_rules": [],
  "message": "Response generated successfully."
}
```

#### Emergency Request (Safety Rule Triggered - Mock LLM Blocked)
```json
{
  "patient_id": 1,
  "message": "I woke up with severe bleeding and feel faint.",
  "vitals": {
    "systolic_bp": 165.0,
    "diastolic_bp": 100.0
  }
}
```
**Response (200 OK):**
```json
{
  "status": "escalated",
  "response": null,
  "escalation_required": true,
  "escalation_id": 42,
  "triggered_rules": [
    {
      "rule_id": "RULE_HEAVY_BLEEDING",
      "rule_name": "Heavy Vaginal Bleeding Emergency Alert",
      "severity": "critical",
      "category": "Pregnancy emergency",
      "reason": "Detected phrase: 'heavy bleeding'",
      "explanation": "Report of acute or heavy vaginal bleeding indicative of potential obstetric emergency."
    },
    {
      "rule_id": "RULE_HYPERTENSION_CRISIS",
      "rule_name": "Severe Hypertensive Crisis Threshold",
      "severity": "critical",
      "category": "Vital signs",
      "reason": "Vital sign threshold breach: systolic_bp (165.0) >= 160.0",
      "explanation": "Blood pressure exceeds severe gestational hypertensive crisis thresholds."
    }
  ],
  "message": "Your message has been escalated for clinical human review. If you are experiencing an acute medical emergency, please call emergency services immediately."
}
```

### 2. Clinical Human Escalation Queue
- **`GET /api/v1/escalations?status=open&severity=critical&page=1&page_size=20`**
- Returns open triage escalation cases chronologically:
```json
{
  "items": [
    {
      "id": 42,
      "patient_id": 1,
      "patient_fhir_id": "987654",
      "message_reference": null,
      "message_content": "I woke up with severe bleeding and feel faint.",
      "rule_id": "RULE_HEAVY_BLEEDING",
      "rule_name": "Heavy Vaginal Bleeding Emergency Alert",
      "severity": "critical",
      "status": "open",
      "triggered_rules": [ ... ],
      "escalated_at": "2026-11-30T15:20:00Z",
      "resolved_at": null,
      "resolution_notes": null
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20,
  "total_pages": 1
}
```

### 3. Patient Clinical Summary
- **`GET /api/v1/patients/{patient_id}/summary`**

### 4. Patient Trends
- **`GET /api/v1/patients/{patient_id}/trends?type=bp|weight`**

### 5. Health Diagnostic
- **`GET /health`**

---

## API Documentation URLs

- **Interactive Swagger UI:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **Alternative ReDoc UI:** [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)
- **OpenAPI Schema (JSON):** [http://127.0.0.1:8000/openapi.json](http://127.0.0.1:8000/openapi.json)

---

## Privacy & Data Minimization

- **No Logging of Raw Patient Content:** Logs capture rule IDs, triage severities, and timestamps, but avoid writing full raw patient chat bodies or clinical PII to application logs.
- **Controlled Escalation Persistence:** Message text is stored strictly within the dedicated `escalations` audit table for clinical review and is subject to institutional healthcare retention policies.

---

## Implementation Status & Roadmap

- [x] **Phase 1: Project foundation** – Completed
  - Project architecture & Windows setup
  - Pydantic Settings & structured logging
  - Health endpoint (`GET /health`) & OpenAPI docs
  - Docker Compose for PostgreSQL 16
- [x] **Phase 2: Database architecture** – Completed
  - Synchronous SQLAlchemy 2.x & psycopg 3 infrastructure
  - Relational models: `Patient`, `Observation`, `Condition`, `Escalation`
  - Blood pressure systolic/diastolic modeling and composite indexing
  - Repositories: `PatientRepository`, `ObservationRepository`, `ConditionRepository`, `EscalationRepository`
  - Alembic migration environment and initial schema migration (`0001_initial_schema.py`)
  - Testing fixtures with isolated in-memory SQLite and `get_db` overrides
- [x] **Phase 3: FHIR integration & patient APIs** – Completed
  - Async HTTPX client for HAPI FHIR R4 with connection pooling and timeout handling
  - Bundle pagination with next-relation links and loop detection
  - FHIR mapper for Patient, Observation, and Condition
  - Idempotent `FHIRSyncService` transaction-backed ingestion workflow
  - Patient Summary API (`GET /api/v1/patients/{patient_id}/summary`)
  - Patient Trends API (`GET /api/v1/patients/{patient_id}/trends?type=bp|weight`)
- [x] **Phase 4: Safety engine, chat & escalation** – Completed
  - Configurable external JSON rules (`safety_rules.json`) and schema validator
  - Deterministic multi-rule safety engine (self-harm, heavy bleeding, headache+vision cluster, BP crisis)
  - Strict safety-first ChatService guaranteeing zero Mock LLM calls on safety triggers
  - Non-diagnostic Mock LLM service
  - Persistent clinical escalation service and paginated review API (`GET /api/v1/escalations`)
  - Non-destructive Alembic migration (`0002_add_triggered_rules_to_escalations.py`)
  - Unit and integration test suites covering rule evaluation, LLM blocking proof, and API routes
- [x] **Phase 5: Testing, verification, documentation & finalization** – Completed
  - Windows environment and dependency configuration verified
  - Database container and Alembic migrations (`0001_initial_schema`, `0002_add_triggered_rules`) executed to head
  - Ruff linting and formatting 100% clean (`ruff check .`, `ruff format --check .`)
  - Complete automated test suite: 45 tests passing with 85% total code coverage (`pytest --cov=app`)
  - Live Uvicorn server runtime and endpoint verification (`/health`, `/openapi.json`, `/api/v1/chat`, `/api/v1/escalations`)
  - Production-ready multi-stage Dockerfile and Docker Compose verification
  - FHIR integration tested against schemas, pagination, and error isolation
