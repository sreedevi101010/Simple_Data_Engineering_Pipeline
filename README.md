<div align="center">

# OURTASK — CSV Lakehouse API

**A secure, locally-deployable data platform that ingests CSV files, refines them through a Bronze → Silver → Gold Medallion pipeline, and serves them through a role-protected REST API.**

[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Cosmos DB](https://img.shields.io/badge/Azure%20Cosmos%20DB-Emulator-0078D4?logo=microsoftazure&logoColor=white)](https://learn.microsoft.com/azure/cosmos-db/)
[![Azurite](https://img.shields.io/badge/Azurite-Blob%20Storage-0078D4?logo=microsoftazure&logoColor=white)](https://github.com/Azure/Azurite)
[![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)
[![Auth](https://img.shields.io/badge/Auth-JWT%20%2B%20RBAC-6D28D9)](#authentication-and-authorization)
![Status](https://img.shields.io/badge/status-in%20development-orange)

</div>

---

## Table of Contents

1. [Overview](#overview)
2. [Key Features](#key-features)
3. [Architecture](#architecture)
4. [Technology Stack](#technology-stack)
5. [Data Pipeline](#data-pipeline)
6. [Database Design](#database-design)
7. [Authentication and Authorization](#authentication-and-authorization)
8. [API Reference](#api-reference)
9. [Getting Started](#getting-started)
10. [Project Structure](#project-structure)
11. [Verification](#verification)
12. [Implementation Status](#implementation-status)
13. [Roadmap](#roadmap)
14. [Security Notes](#security-notes)

---

## Overview

OURTASK is a backend workflow for uploading CSV files, preserving the originals, processing their contents through three refinement layers, and restricting access by user role.

The system separates four responsibilities:

| Area | Responsibility |
| :-- | :-- |
| **Infrastructure** | Docker runs the local Cosmos DB Emulator and Azurite. |
| **Storage & processing** | Original CSVs live in Blob Storage; extracted records move through Bronze, Silver and Gold containers in Cosmos DB. |
| **Application** | FastAPI exposes uploads and data reads as REST endpoints. |
| **Security** | JWT authenticates users; hierarchical RBAC decides what each user may do. |

## Key Features

- **Raw-file preservation** — the original CSV is always kept in Blob Storage, so any layer can be rebuilt.
- **Medallion data model** — Bronze (raw), Silver (typed), Gold (aggregated), each in its own Cosmos DB container.
- **Deterministic ingestion** — Bronze document IDs are derived from `source file + row number`, so re-ingesting a file updates records instead of duplicating them.
- **JWT authentication** — Argon2 password hashing, 30-minute signed access tokens.
- **Hierarchical RBAC** — four roles with recursive permission inheritance and per-endpoint permission checks.
- **Paginated read APIs** — `page` / `page_size` query parameters on every data layer.
- **Fully local development** — no Azure subscription required; everything runs against emulators.

---

## Architecture

### System architecture

```mermaid
flowchart TB
    CLIENT["<b>API Client</b><br/>Swagger UI / curl / apps"]

    subgraph API["FastAPI Application · Uvicorn · local Python environment"]
        AUTH["<b>JWT Authentication</b><br/>auth.py"]
        RBAC["<b>Hierarchical RBAC</b><br/>rbac.py"]
        EP["<b>REST Endpoints</b><br/>main.py<br/>/upload · /bronze · /silver · /gold"]
        AUTH --> RBAC --> EP
    end

    BLOB[("<b>Azurite Blob Storage</b><br/>raw-files container<br/>original CSV files")]

    subgraph COSMOS["Cosmos DB Emulator · database: ourtask"]
        USERS[("<b>users</b><br/>pk: /email")]
        BRONZE[("<b>bronze</b><br/>pk: /source_file")]
        SILVER[("<b>silver</b><br/>pk: /source_file")]
        GOLD[("<b>gold</b><br/>pk: /summary_type")]
        BRONZE -- "silver.py" --> SILVER
        SILVER -- "silver_to_gold.py" --> GOLD
    end

    CLIENT -- "HTTP + Bearer JWT" --> AUTH
    AUTH -- "user lookup" --> USERS
    EP -- "POST /upload" --> BLOB
    BLOB -- "ingestion.py" --> BRONZE
    EP -. "paginated reads" .-> BRONZE
    EP -. "paginated reads" .-> SILVER
    EP -. "paginated reads" .-> GOLD

    classDef client fill:#DBEAFE,stroke:#2563EB,color:#0F172A
    classDef auth fill:#DBEAFE,stroke:#2563EB,color:#0F172A
    classDef rbac fill:#EDE9FE,stroke:#6D28D9,color:#0F172A
    classDef api fill:#CCFBF1,stroke:#0F766E,color:#0F172A
    classDef blob fill:#E8EDF3,stroke:#64748B,color:#0F172A
    classDef bronze fill:#F8E7D8,stroke:#B45F1E,color:#0F172A
    classDef silver fill:#E8EDF3,stroke:#64748B,color:#0F172A
    classDef gold fill:#FBF1CC,stroke:#B8860B,color:#0F172A
    class CLIENT client
    class AUTH,USERS auth
    class RBAC rbac
    class EP api
    class BLOB blob
    class BRONZE bronze
    class SILVER silver
    class GOLD gold
```

### Local deployment view

The FastAPI application runs directly in the local Python environment under Uvicorn. Docker hosts only the supporting services.

```mermaid
flowchart TB
    subgraph HOST["Windows Development Machine"]
        PY["Python environment<br/>FastAPI + Uvicorn"]
        subgraph DOCKER["Docker Desktop"]
            COSMOS["Cosmos DB Emulator<br/>Container"]
            AZURITE["Azurite<br/>Container"]
        end
        PY <-->|"Cosmos endpoint<br/>localhost:8081"| COSMOS
        PY <-->|"Blob endpoint<br/>127.0.0.1:10000"| AZURITE
    end
```

> The FastAPI application has not been containerized yet — see the [Roadmap](#roadmap).

## Technology Stack

| Technology | Role |
| :-- | :-- |
| **Python** | Application and data-processing language |
| **FastAPI** | REST API framework |
| **Uvicorn** | ASGI server for local development |
| **Azure Cosmos DB Emulator** | Local NoSQL document database |
| **Azurite** | Local Azure Blob Storage emulator |
| **Docker Desktop** | Runs the emulator containers |
| **azure-cosmos** / **azure-storage-blob** | Python SDKs for Cosmos DB and Blob Storage |
| **PyJWT** | JWT creation and validation |
| **pwdlib (Argon2)** | Password hashing and verification |
| **Pydantic** | Request validation (including email format) |
| **python-dotenv** | Loads local environment configuration |
| **Swagger UI** | Interactive API testing at `/docs` |

---

## Data Pipeline

### End-to-end flow

```mermaid
flowchart TD
    A[User selects CSV] --> B[POST /upload]
    B --> C{CSV file valid<br/>and non-empty?}
    C -- No --> D[400 Bad Request]
    C -- Yes --> E[Store original file in<br/>Azurite raw-files container]
    E --> F[ingestion.py reads CSV]
    F --> G[Create row-level documents]
    G --> H[(Bronze)]
    H --> I[silver.py cleans and casts types]
    I --> J[(Silver)]
    J --> K[silver_to_gold.py aggregates]
    K --> L[(Gold)]
```

Upload, ingestion, transformation and aggregation are deliberately separate steps. This keeps every stage traceable and lets any layer be reprocessed from the original file.

### Medallion layers

```mermaid
flowchart LR
    SRC["<b>Source CSV</b><br/>Azurite Blob<br/>raw-files"]
    B["<b>🥉 BRONZE · Raw</b><br/>Row-level documents<br/>Source values preserved<br/>+ source_file, row_number,<br/>ingestion_timestamp<br/><br/><b>35,000 records</b><br/>pk: /source_file"]
    S["<b>🥈 SILVER · Cleaned & typed</b><br/>Reads from Bronze<br/>Casts to Integer, Float, Boolean<br/>Structured dataset<br/>for downstream use<br/><br/><b>35,000 records</b><br/>pk: /source_file"]
    G["<b>🥇 GOLD · Aggregated</b><br/>Reads from Silver<br/>Groups by product,<br/>date and campaign<br/>Totals and averages<br/><br/><b>3 summary types</b><br/>pk: /summary_type"]
    SRC -- "ingestion.py" --> B -- "silver.py" --> S -- "silver_to_gold.py" --> G

    style SRC fill:#E8EDF3,stroke:#64748B,color:#0F172A
    style B fill:#F8E7D8,stroke:#B45F1E,stroke-width:2px,color:#0F172A
    style S fill:#E8EDF3,stroke:#64748B,stroke-width:2px,color:#0F172A
    style G fill:#FBF1CC,stroke:#B8860B,stroke-width:2px,color:#0F172A
```

#### 🥉 Bronze — raw data

Row-level documents extracted from each CSV, with source values preserved. Ingestion decodes files as UTF-8 (BOM-safe) and writes one document per row:

```json
{
  "id": "<uuid5 of '<blob_name>:<row_number>'>",
  "source_file": "<blob_name>.csv",
  "row_number": 1,
  "ingestion_timestamp": "<UTC ISO-8601 timestamp>",
  "data": { "<column>": "<raw value>" }
}
```

Because `id` is deterministic and documents are written with `upsert`, re-running ingestion on the same file is idempotent.

**Verified:** 35,000 Bronze records.

#### 🥈 Silver — cleaned and typed data

Reads Bronze records and converts values into proper data types:

| Field | Silver type |
| :-- | :-- |
| `Date`, `Product_ID`, `Marketing_Campaign` | String |
| `Base_Sales`, `Stock_Availability`, `Demand` | Integer |
| `Marketing_Effect`, `Seasonal_Effect`, `Price`, `Discount`, `Competitor_Price` | Float |
| `Public_Holiday` | Boolean |

**Verified:** 35,000 Silver records.

#### 🥇 Gold — aggregated data

`silver_to_gold.py` streams every Silver record once and produces three families of summary documents:

```mermaid
flowchart LR
    SILVER["<b>SILVER</b><br/>35,000 typed records<br/><br/><i>Fields read</i><br/>Product_ID · Date · Marketing_Campaign<br/>Demand · Base_Sales · Price<br/>Marketing_Effect · Discount"]

    P["<b>product_demand_summary</b><br/>Group by Product_ID<br/>id: product_‹Product_ID›<br/><br/>total_demand · average_demand<br/>total_base_sales · average_price<br/>record_count"]
    D["<b>daily_demand_summary</b><br/>Group by Date<br/>id: daily_‹Date›<br/><br/>total_demand · average_demand<br/>total_base_sales · record_count"]
    C["<b>campaign_performance</b><br/>Group by Marketing_Campaign<br/>id: campaign_‹Marketing_Campaign›<br/><br/>total_demand · average_demand<br/>average_marketing_effect<br/>average_discount · record_count"]

    SILVER --> P
    SILVER --> D
    SILVER --> C

    style SILVER fill:#E8EDF3,stroke:#64748B,stroke-width:2px,color:#0F172A
    style P fill:#F8E7D8,stroke:#B45F1E,color:#0F172A
    style D fill:#DBEAFE,stroke:#2563EB,color:#0F172A
    style C fill:#DCFCE7,stroke:#15803D,color:#0F172A
```

| `summary_type` | Grouped by | Metrics |
| :-- | :-- | :-- |
| `product_demand_summary` | `Product_ID` | total & average demand, total base sales, average price, record count |
| `daily_demand_summary` | `Date` | total & average demand, total base sales, record count |
| `campaign_performance` | `Marketing_Campaign` | total & average demand, average marketing effect, average discount, record count |

Example Gold document (documents are upserted; the partition key is `/summary_type`):

```json
{
  "id": "product_<Product_ID>",
  "summary_type": "product_demand_summary",
  "Product_ID": "<Product_ID>",
  "total_demand": 0,
  "average_demand": 0.0,
  "total_base_sales": 0,
  "average_price": 0.0,
  "record_count": 0
}
```

---

## Database Design

A single Cosmos DB database, `ourtask`, holds four containers. Original CSVs are stored separately in the Azurite `raw-files` blob container.

| Container | Partition key | Purpose |
| :-- | :-- | :-- |
| `users` | `/email` | Accounts, password hashes, roles and account status |
| `bronze` | `/source_file` | Raw ingested row documents |
| `silver` | `/source_file` | Cleaned and typed row documents |
| `gold` | `/summary_type` | Aggregated summary documents |

---

## Authentication and Authorization

> **Authentication** answers *who is making this request?*  
> **Authorization** answers *what is this user allowed to do?*

### JWT authentication

- New registrations receive the default `UPLOADER` role; users cannot choose a privileged role.
- Passwords are hashed with **Argon2** and a minimum length of 8 characters is enforced.
- Login verifies credentials and account status, then returns a signed **HS256** JWT valid for **30 minutes**.
- Protected requests send `Authorization: Bearer <token>`.
- On every request the user record is re-read from Cosmos DB, so **role changes and account deactivation take effect immediately** instead of being frozen inside a token claim.

```mermaid
sequenceDiagram
    participant C as Client
    participant F as FastAPI
    participant DB as Cosmos DB
    C->>F: POST /auth/login (email, password)
    F->>DB: Read user by email
    DB-->>F: User document
    F->>F: Verify Argon2 password hash
    F->>F: Generate signed JWT
    F-->>C: access_token
    C->>F: Protected request + Bearer token
    F->>F: Validate JWT and expiration
    F->>DB: Fetch current user
    DB-->>F: Current role and account status
    F-->>C: Continue to authorization
```

### Hierarchical RBAC

Four roles are defined. `DATA_ENGINEER` inherits from both `UPLOADER` and `DATA_ANALYST`, and `ADMIN` inherits from `DATA_ENGINEER`. Inheritance is resolved recursively.

```mermaid
flowchart TD
    ADMIN["<b>ADMIN</b><br/>manage_users<br/>manage_roles"]
    ENG["<b>DATA_ENGINEER</b><br/>read_bronze · trigger_ingestion<br/>transform_silver · transform_gold"]
    UP["<b>UPLOADER</b><br/>upload_csv"]
    AN["<b>DATA_ANALYST</b><br/>read_silver · read_gold"]
    ADMIN -- inherits --> ENG
    ENG -- inherits --> UP
    ENG -- inherits --> AN

    style ADMIN fill:#EDE9FE,stroke:#6D28D9,stroke-width:2px,color:#0F172A
    style ENG fill:#CCFBF1,stroke:#0F766E,stroke-width:2px,color:#0F172A
    style UP fill:#DBEAFE,stroke:#2563EB,stroke-width:2px,color:#0F172A
    style AN fill:#DCFCE7,stroke:#15803D,stroke-width:2px,color:#0F172A
```

| Role | Direct permissions | Inherits from |
| :-- | :-- | :-- |
| `UPLOADER` | `upload_csv` | — |
| `DATA_ANALYST` | `read_silver`, `read_gold` | — |
| `DATA_ENGINEER` | `read_bronze`, `trigger_ingestion`, `transform_silver`, `transform_gold` | `UPLOADER`, `DATA_ANALYST` |
| `ADMIN` | `manage_users`, `manage_roles` | `DATA_ENGINEER` |

#### Effective permission matrix

| Permission | `UPLOADER` | `DATA_ANALYST` | `DATA_ENGINEER` | `ADMIN` |
| :-- | :-: | :-: | :-: | :-: |
| `upload_csv` | ✅ | ➖ | ✅ | ✅ |
| `read_bronze` | ➖ | ➖ | ✅ | ✅ |
| `read_silver` | ➖ | ✅ | ✅ | ✅ |
| `read_gold` | ➖ | ✅ | ✅ | ✅ |
| `trigger_ingestion` | ➖ | ➖ | ✅ | ✅ |
| `transform_silver` | ➖ | ➖ | ✅ | ✅ |
| `transform_gold` | ➖ | ➖ | ✅ | ✅ |
| `manage_users` | ➖ | ➖ | ➖ | ✅ |
| `manage_roles` | ➖ | ➖ | ➖ | ✅ |

### Authorization flow

```mermaid
flowchart TD
    R[Protected API request] --> T[Extract Bearer token]
    T --> V{JWT valid and<br/>not expired?}
    V -- No --> U[401 Unauthorized]
    V -- Yes --> P[Retrieve current user from Cosmos DB]
    P --> A{Account active?}
    A -- No --> F[403 Account inactive]
    A -- Yes --> ROLE[Resolve effective role permissions]
    ROLE --> CHECK{Required permission<br/>available?}
    CHECK -- Yes --> OK[Execute endpoint]
    CHECK -- No --> DENY[403 Forbidden]
```

| HTTP status | Meaning in this API |
| :-- | :-- |
| `400` | Invalid input — non-CSV file, empty file, or password shorter than 8 characters |
| `401` | Missing, invalid or expired token, or wrong login credentials |
| `403` | Authenticated, but the account is inactive or the role lacks the required permission |
| `409` | A user with that email already exists |

---

## API Reference

Interactive documentation is served at **`http://127.0.0.1:8000/docs`**.

| Method | Endpoint | Required permission | Purpose | Status |
| :-- | :-- | :-- | :-- | :-- |
| `GET` | `/` | Public | Health message | ✅ Implemented |
| `POST` | `/auth/register` | Public | Register a user (role `UPLOADER`) | ✅ Implemented |
| `POST` | `/auth/login` | Public | Authenticate and obtain a JWT | ✅ Implemented |
| `GET` | `/auth/me` | Any authenticated user | Retrieve own profile | ✅ Implemented & tested |
| `POST` | `/upload` | `upload_csv` | Upload a CSV to Blob Storage | ✅ Implemented & tested |
| `GET` | `/bronze` | `read_bronze` | Paginated Bronze records | 🟡 Implemented, verification pending |
| `GET` | `/silver` | `read_silver` | Paginated Silver records | 🟡 Implemented, verification pending |
| `GET` | `/gold` | `read_gold` | Paginated Gold records | 🟡 Implemented, verification pending |
| `POST` | `/bronze/ingest` | `trigger_ingestion` | Trigger ingestion via API | 🔲 Planned |
| `POST` | `/silver/transform` | `transform_silver` | Trigger Silver transformation | 🔲 Planned |
| `POST` | `/gold/transform` | `transform_gold` | Trigger Gold aggregation | 🔲 Planned |
| `GET` | `/users` | `manage_users` | List users | 🔲 Planned |
| `POST` | `/users/assign-role` | `manage_roles` | Assign a role | 🔲 Planned |

### Pagination

The `/bronze`, `/silver` and `/gold` endpoints accept:

| Parameter | Default | Constraint |
| :-- | :-- | :-- |
| `page` | `1` | ≥ 1 |
| `page_size` | `100` | 1 – 500 |

```json
{
  "page": 1,
  "page_size": 100,
  "total_records": 35000,
  "total_pages": 350,
  "records_returned": 100,
  "data": [ ... ]
}
```

### Example requests

```bash
# Register (new users are assigned the UPLOADER role)
curl -X POST http://127.0.0.1:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "password": "a-strong-password"}'

# Log in (OAuth2 form fields: username = email)
curl -X POST http://127.0.0.1:8000/auth/login \
  -d "username=user@example.com&password=a-strong-password"

# Upload a CSV with the returned token
curl -X POST http://127.0.0.1:8000/upload \
  -H "Authorization: Bearer <access_token>" \
  -F "file=@sales.csv"
```

> On Windows PowerShell, call `curl.exe` instead of `curl`.

---

## Getting Started

### Prerequisites

- Windows with Python 3 installed
- Docker Desktop, running
- Cosmos DB Emulator and Azurite container images available
- Git

### 1. Clone the repository

```powershell
git clone https://github.com/sreedevi101010/Simple_Data_Engineering_Pipeline.git
cd Simple_Data_Engineering_Pipeline
```

### 2. Create a virtual environment and install dependencies

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

> If PowerShell blocks activation because of its execution policy, invoke the environment's Python executable directly.

### 3. Configure environment variables

Create a `.env` file in the project root:

```dotenv
COSMOS_ENDPOINT=http://localhost:8081
COSMOS_KEY=<your-cosmos-emulator-key>
COSMOS_DATABASE=ourtask

AZURE_STORAGE_CONNECTION_STRING=<your-azurite-connection-string>

JWT_SECRET_KEY=<a-long-random-secret>
JWT_ALGORITHM=HS256
```

| Variable | Required | Notes |
| :-- | :-- | :-- |
| `COSMOS_ENDPOINT` | No | Defaults to `http://localhost:8081` |
| `COSMOS_KEY` | Yes | Key of the local emulator |
| `COSMOS_DATABASE` | Recommended | Set to `ourtask` explicitly — individual scripts have different built-in defaults |
| `AZURE_STORAGE_CONNECTION_STRING` | Yes | Azurite connection string |
| `JWT_SECRET_KEY` | **Yes** | The application refuses to start without it |
| `JWT_ALGORITHM` | No | Defaults to `HS256` |

> ⚠️ Never commit `.env`. Keep real credentials out of source control.

### 4. Start the infrastructure containers

Start the Cosmos DB Emulator and Azurite containers in Docker Desktop. The application expects:

| Service | Endpoint |
| :-- | :-- |
| Cosmos DB Emulator | `http://localhost:8081` |
| Azurite Blob | `http://127.0.0.1:10000/devstoreaccount1` |

<details>
<summary>Useful Docker commands</summary>

```powershell
docker ps                        # running containers
docker ps -a                     # all containers, including stopped
docker images                    # downloaded images
docker logs <container_name>     # container logs
docker start <container_name>    # start a stopped container
docker stop <container_name>     # stop a running container
```

</details>

### 5. Start the API

```powershell
uvicorn main:app --reload
```

Open **http://127.0.0.1:8000/docs**.

### 6. Run the pipeline

After uploading a CSV through `POST /upload`, run the processing stages in order:

```powershell
python ingestion.py        # Blob Storage  ->  Bronze
python silver.py           # Bronze        ->  Silver
python silver_to_gold.py   # Silver        ->  Gold
```

---

## Project Structure

```text
Simple_Data_Engineering_Pipeline/
│
├── main.py                 # FastAPI app: upload and paginated read endpoints
├── config.py               # Environment configuration loading
├── database.py             # Cosmos DB client and container setup
├── storage.py              # Azurite Blob Storage operations
│
├── ingestion.py            # CSV (Blob)  ->  Bronze
├── silver.py               # Bronze      ->  Silver
├── silver_to_gold.py       # Silver      ->  Gold
│
├── auth.py                 # Registration, login, JWT, current user
├── rbac.py                 # Role hierarchy and permission checks
│
├── requirements.txt        # Python dependencies
└── .gitignore
```

---

## Verification

### Data pipeline

| Stage | Result |
| :-- | :-- |
| Bronze ingestion | **35,000 records** verified |
| Silver transformation | **35,000 records** verified |
| Gold aggregation | Executed successfully |

### Authentication and RBAC

A development test account was registered and assigned the `DATA_ANALYST` role to test authorization:

| Test | Result |
| :-- | :-- |
| Login | ✅ Successful |
| `GET /auth/me` with a valid token | ✅ `200 OK` |
| `POST /upload` as `DATA_ANALYST` | ✅ `403 Forbidden` (correctly denied) |

The user authenticates successfully but is denied an operation outside the role's permissions — exactly the intended behaviour.

> **Swagger tip:** running `/auth/login` with the plain *Try it out* button shows a token but does not apply it to later requests. Use Swagger's **Authorize** button to supply the token before calling protected endpoints.

---

## Implementation Status

| Feature | Status |
| :-- | :-- |
| Docker-based local infrastructure | ✅ In use |
| Cosmos DB Emulator connection | ✅ Implemented |
| Azurite Blob Storage connection | ✅ Implemented |
| CSV upload to Blob Storage | ✅ Implemented & tested |
| CSV ingestion into Bronze | ✅ Implemented & verified |
| Bronze → Silver transformation | ✅ Implemented & verified |
| Silver → Gold aggregation | ✅ Implemented & executed |
| User registration, Argon2 hashing | ✅ Implemented |
| JWT login and validation | ✅ Implemented |
| Current-user profile endpoint | ✅ Implemented & tested |
| Hierarchical RBAC | ✅ Implemented |
| Upload permission enforcement | ✅ Implemented & tested |
| Paginated, protected Bronze / Silver / Gold read APIs | 🟡 Implemented, integration verification pending |
| Transformation-trigger endpoints | 🔲 Planned |
| Admin user and role management endpoints | 🔲 Planned |
| FastAPI Docker image | 🔲 Not yet containerized |

## Roadmap

- [ ] Verify and test the protected Bronze, Silver and Gold read endpoints
- [ ] Implement secured ingestion and transformation-trigger endpoints
- [ ] Move pagination to Cosmos DB continuation tokens for large datasets
- [ ] Implement admin-only user listing and role assignment
- [ ] Establish a secure initial `ADMIN` account
- [ ] Add CSV schema validation, data-quality checks and invalid-record handling
- [ ] Add structured logging, audit trails and automated integration tests
- [ ] Containerize FastAPI with a Dockerfile
- [ ] Move from local emulators to managed Azure services

---

## Security Notes

- Never commit `.env` or real credentials; keep the JWT signing secret private and sufficiently random.
- Passwords are stored only as Argon2 hashes — never in plaintext.
- Public registration always assigns the lowest-privilege role; privileged roles must be granted by an administrator.
- Administrative endpoints must stay behind explicit permissions.
- Validate uploaded files beyond the filename extension before processing in production.
- Treat local emulator credentials as development credentials, not production secrets.

---

<div align="center">

**OURTASK** combines data engineering, backend development, local cloud-service emulation, containerized infrastructure and application security in one project.

</div>
