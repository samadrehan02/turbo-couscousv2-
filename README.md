# Natural Language to SQL System
**Enterprise-Grade RAG Pipeline for Business Intelligence**

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-green.svg)](https://fastapi.tiangolo.com/)
[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

> A production-oriented natural language to SQL system combining vector search, semantic routing, and LLM-powered query generation for financial analytics and portfolio management.

---

## 🎯 Overview

This system transforms natural language questions into validated SQL queries against enterprise databases, specifically designed for insurance and financial sector analytics. It implements a multi-stage routing pipeline with ChromaDB-based semantic search, template-driven SQL execution, and LLM fallback generation with comprehensive security guards.

### Key Capabilities

- **🎯 Semantic Intent Classification**: ChromaDB vector search with Ollama embeddings (nomic-embed-text)
- **🔀 Multi-Stage Query Routing**: Portfolio guidelines → Stored procedures → Template SQL → LLM generation
- **🔒 Enterprise Security**: SQL injection prevention, table/procedure allowlisting, parameterized queries
- **🌍 Multilingual Support**: English and German with automatic translation
- **💬 Natural Language Responses**: LLM-generated explanations of query results
- **⚡ Connection Pooling**: Thread-safe database connection management with graceful shutdown
- **📊 Flexible Schema**: Supports both SQL Server and SQLite backends

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                          User Query (NL)                            │
└─────────────────────────────┬───────────────────────────────────────┘
                              ↓
                    ┌─────────────────────┐
                    │  Language Detection │
                    │  & Translation      │ ← Ollama (llama3.1)
                    └──────────┬──────────┘
                              ↓
                    ┌─────────────────────┐
                    │ Intent Classification│ ← ChromaDB Vector Search
                    │ (semantic routing)   │   (intent_collection)
                    └──────────┬──────────┘
                              ↓
              ┌───────────────┴───────────────┐
              │                               │
       [Hardcoded                    [Portfolio Guideline
        Comparison]                   Matching] ← ChromaDB
              │                               │
              ↓                               ↓
    ┌─────────────────┐           ┌──────────────────┐
    │ Stored Procedure│           │ Template SQL     │
    │ Execution       │           │ (parameterized)  │
    └────────┬────────┘           └────────┬─────────┘
             │                             │
             └──────────┬──────────────────┘
                        ↓
              [Chat Fallback Check]
                        │
                  ┌─────┴─────┐
                  │     │     │
             [needs_sql?]    [Chat]
                  │           ↓
                  ↓      Ollama (dolphin3:8b)
         ┌────────────────────┐
         │ LLM SQL Generator  │ ← Ollama (llama3.1)
         │ with RAG context   │   + Schema + Rules
         └──────────┬─────────┘
                    ↓
         ┌──────────────────────┐
         │  SQL Security Guard  │
         │  • Table allowlist   │
         │  • Procedure allowlist│
         │  • Pattern detection │
         │  • sqlparse validation│
         └──────────┬───────────┘
                    ↓
         ┌──────────────────────┐
         │  Database Execution  │
         │  (Connection Pool)   │ → SQL Server / SQLite
         └──────────┬───────────┘
                    ↓
         ┌──────────────────────┐
         │  Result Explainer    │ ← Ollama (llama3.1)
         │  (NL summarization)  │
         └──────────┬───────────┘
                    ↓
         ┌──────────────────────┐
         │  Structured Response │
         │  • Intent            │
         │  • SQL               │
         │  • Rows              │
         │  • Explanation       │
         └──────────────────────┘
```

### Supported Query Categories

| Intent | Description | Example |
|--------|-------------|---------|
| **sector_comparison** | Compare user score against sector averages | "How do I compare to my industry?" |
| **size_comparison** | Compare against similar-sized companies | "How do companies with 100-500 employees perform?" |
| **score_trend** | Historical score analysis | "How has my score changed over the last 6 months?" |
| **score_reasons** | Factor analysis for low scores | "Why is my score low?" |
| **business_impact** | Insurance/financial implications | "What are the business risks of my score?" |
| **portfolio_guidelines** | Domain-specific template queries | "Show companies with RDP port open" |
| **chat** | General conversation | "Hello, how can you help me?" |

---

## 🚀 Quick Start

### Prerequisites

| Requirement | Version | Purpose |
|------------|---------|---------|
| Python | 3.10+ | Application runtime |
| Ollama | Latest | Local LLM inference |
| SQL Server | 2016+ | Production database (or SQLite for testing) |
| RAM | 8GB minimum | Model loading (16GB recommended) |
| Disk Space | 20GB | Ollama models + ChromaDB |

### Installation

#### 1. Install Ollama & Pull Models

**macOS/Linux:**
```bash
# Install Ollama
curl -fsSL https://ollama.ai/install.sh | sh

# Start Ollama service
ollama serve &

# Pull required models (one-time, ~11GB total)
ollama pull nomic-embed-text    # 1.3GB - Embeddings
ollama pull llama3.1            # 5.2GB - SQL generation
ollama pull dolphin3:8b         # 4.5GB - Chat responses
```

**Windows:**
Download installer from https://ollama.ai/download

**Verify Installation:**
```bash
curl http://localhost:11434/api/tags
# Should return JSON with installed models
```

#### 2. Clone Repository & Install Dependencies

```bash
# Clone repository
git clone <your-repo-url>
cd nl-to-sql-system

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install Python dependencies
pip install -r requirements.txt
```

#### 3. Configure Environment Variables

Create `.env` file in project root:

```bash
# Database Configuration
DB_DRIVER=ODBC Driver 18 for SQL Server
DB_SERVER=localhost,1433              # Your SQL Server instance
DB_NAME=AdminCompany                  # Database name
DB_USER=your_db_username             # Database user
DB_PASSWORD=your_secure_password     # Database password
DB_TRUST_CERTIFICATE=yes             # For self-signed certs
MAX_QUERY_TIMEOUT_SECONDS=30         # Query timeout

# Ollama Configuration (defaults)
OLLAMA_HOST=http://localhost:11434

# Application Settings
LOG_LEVEL=INFO
CHROMA_PATH=./chroma_db              # ChromaDB persistence path
```

**Security Note:** Never commit `.env` to version control. Add to `.gitignore`.

#### 4. Database Setup

**Option A: SQL Server (Production)**

Ensure your SQL Server instance has the required schema:

```sql
-- Connect to SQL Server
USE AdminCompany;

-- Verify required tables exist
SELECT TABLE_NAME 
FROM INFORMATION_SCHEMA.TABLES 
WHERE TABLE_NAME IN (
    'tblExternalScanResult',
    'tblFM_UserDetails',
    'tblFM_Sector',
    'tblCustomerProfile'
);

-- Example: Insert test data
INSERT INTO tblFM_Sector (Sector) VALUES ('Technology');
INSERT INTO tblFM_UserDetails (Id, CompanyName, SectorId, TotalEmployees) 
VALUES (1, 'Acme Corp', 1, 250);
INSERT INTO tblExternalScanResult (UserId, FinalScore, ScanExecutionDate)
VALUES (1, 82.5, GETDATE());
```

**Verify Database Connection:**
```bash
python -c "from app.client import _pool; print('✅ Database connection successful')"
```

#### 5. Initialize Vector Store (ChromaDB)

**Seed Intent Rules:**
```bash
python -m app.seed_rules
# Output: "Seeded 8 intents, 4 rules, 6 comparison types"
```

**Ingest Portfolio Guidelines (Optional):**

> ⚠️ **Important:** First update the hardcoded path in `app/ingest_portfolio.py` (line 6):

```python
# Change this:
with open(Path(r"D:\DeutschProject\PortfolioGuidelines.json"), encoding="utf-8") as f:

# To this:
with open(Path("./PortfolioGuidelines.json"), encoding="utf-8") as f:
```

Then run:
```bash
python -m app.ingest_portfolio
# Output: "Ingested 50+ portfolio guidelines"
```

**Verify ChromaDB Initialization:**
```bash
python -c "from app.chroma_store import debug_counts; print(debug_counts())"
# Expected: {'intents': 8, 'rules': 4, 'comparisons': 6, 'guidelines': 50+}
```

#### 6. Start the Server

**Development Mode (with auto-reload):**
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**Production Mode (multiple workers):**
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

Server will start at: `http://localhost:8000`

---

## 📡 API Reference

### Endpoints

#### **Health Check**
```http
GET /health
```

**Response:**
```json
{
  "status": "ok"
}
```

#### **Natural Language Query**
```http
POST /query
Content-Type: application/json
```

**Request Schema:**
```json
{
  "question": "string (1-2000 chars)",
  "user_id": "integer (1-2147483647)"
}
```

**Response Schema:**
```json
{
  "intent": "string",
  "sql": "string | null",
  "rows": "array | null",
  "explanation": "string | null",
  "message": "string | null"
}
```

### Example Requests

**Sector Comparison:**
```bash
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{
    "question": "How does my cybersecurity score compare to my sector?",
    "user_id": 1
  }'
```

**Response:**
```json
{
  "intent": "sector_comparison",
  "sql": "WITH LatestScores AS (SELECT UserId, FinalScore...) SELECT...",
  "rows": [
    {
      "UserId": 1,
      "SectorName": "Technology",
      "UserScore": 82.5,
      "SectorAverageScore": 78.3
    }
  ],
  "explanation": "Your cybersecurity score of 82.5 is 4.2 points above the Technology sector average of 78.3."
}
```

**Multilingual Query (German):**
```bash
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{
    "question": "Wie schneide ich im Vergleich zu meiner Branche ab?",
    "user_id": 1
  }'
```

**Chat Fallback:**
```bash
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{
    "question": "Hello, how can you help me?",
    "user_id": 1
  }'
```

**Response:**
```json
{
  "intent": "chat",
  "sql": null,
  "rows": null,
  "explanation": null,
  "message": "Hello! I can help you analyze your cybersecurity scores and compare them against industry benchmarks."
}
```

---

## 📁 Project Structure

```
nl-to-sql-system/
├── app/
│   ├── __init__.py
│   ├── main.py                    # FastAPI application & routing orchestration
│   ├── schemas.py                 # Pydantic request/response models with validation
│   ├── db.py                      # Database schema definitions
│   ├── client.py                  # SQL Server connection pool manager
│   ├── embeddings.py              # Ollama embedding utilities
│   │
│   ├── intent.py                  # Intent classification & greeting detection
│   ├── guideline_router.py        # Portfolio guideline semantic matching
│   ├── sql_router.py              # Hardcoded SQL route dispatcher
│   │
│   ├── sql_generator.py           # LLM-based SQL generation with RAG
│   ├── sql_guard.py               # SQL validation, injection prevention, allowlisting
│   ├── sql_template_resolver.py   # Template placeholder resolution & parameterization
│   ├── sql_builders.py            # Hardcoded SQL templates for common queries
│   │
│   ├── chat.py                    # Chat fallback handler (dolphin3:8b)
│   ├── explainer.py               # Natural language result summarization
│   ├── translate.py               # Multilingual query translation
│   │
│   ├── entity_extractor.py        # Company/sector name extraction
│   ├── sector_extractor.py        # Sector-specific entity extraction
│   │
│   ├── chroma_store.py            # ChromaDB collections & semantic search
│   ├── seed_rules.py              # Intent & rule seeding script
│   ├── ingest_portfolio.py        # Portfolio guideline ingestion script
│   │
│   └── prompts/
│       ├── sql.txt                # SQL generation system prompt template
│       ├── explain.txt            # Result explanation system prompt
│       └── intent.txt             # Intent classification guidelines
│
├── allowed_tables.json            # SQL table allowlist (security)
├── allowed_procedures.json        # Stored procedure allowlist (security)
├── PortfolioGuidelines.json       # Domain-specific query templates
│
├── requirements.txt               # Python dependencies
├── .env.example                   # Environment variable template
├── .gitignore                     # Git exclusions
│
├── chroma_db/                     # ChromaDB persistent storage (auto-generated)
│
└── README.md                      # This file
```

---

## 🔧 Configuration

### Security Configuration

**Table Allowlist** (`allowed_tables.json`):
```json
{
  "external_scan": [
    "tblExternalScanResult",
    "OutsideScanResultResponse"
  ],
  "company_core": [
    "tblCustomerProfile",
    "tblFM_Sector",
    "tblFM_UserDetails"
  ]
}
```

**Procedure Allowlist** (`allowed_procedures.json`):
```json
{
  "procedures": [
    "GetComparisonDataForPortfolioDashboard",
    "GetPortfolioCriticalFindings",
    "GetTrendAnalysisDataforPortfolioDashboard"
  ]
}
```

### Tunable Parameters

| Parameter | File | Default | Description |
|-----------|------|---------|-------------|
| Intent similarity threshold | `chroma_store.py` | 0.4 | Minimum cosine similarity for intent match |
| Guideline match threshold | `chroma_store.py` | 300.0 | Max embedding distance for guideline retrieval |
| Connection pool size | `client.py` | 5 | Database connection pool size |
| Query timeout | `.env` | 30s | Max SQL execution time |
| Max result rows | `client.py` | 1000 | Result set size limit |

### Model Configuration

| Component | Model | Size | Purpose |
|-----------|-------|------|---------|
| Embeddings | `nomic-embed-text` | 1.3GB | Semantic search (768-dim vectors) |
| SQL Generation | `llama3.1` | 5.2GB | Natural language → SQL translation |
| Chat | `dolphin3:8b` | 4.5GB | Conversational fallback responses |
| Translation | `llama3.1` | 5.2GB | Multilingual query normalization |
| Explanation | `llama3.1` | 5.2GB | Result summarization |

---

## 🛡️ Security Features

### SQL Injection Prevention

**Multi-Layer Defense:**
1. **Input Validation** (`schemas.py`):
   - Blocks direct SQL commands (SELECT, DROP, etc.)
   - Regex pattern detection for injection attempts
   - Character limit enforcement (2000 chars)
   - Special character thresholding

2. **SQL Guard** (`sql_guard.py`):
   - sqlparse-based syntax validation
   - Table/procedure allowlisting
   - Dangerous keyword detection (DROP, TRUNCATE, xp_cmdshell)
   - Pattern matching for UNION attacks, boolean injection, time-based attacks

3. **Parameterized Queries**:
   - All user inputs passed as parameters (`?` placeholders)
   - No string interpolation in SQL generation
   - Template resolution with type validation

4. **Execution Restrictions**:
   - Only SELECT and approved EXEC statements allowed
   - No DDL (CREATE, ALTER, DROP) operations
   - No DML (INSERT, UPDATE, DELETE) operations

---

## 🧪 Testing

### Manual Testing

**Test Health Endpoint:**
```bash
curl http://localhost:8000/health
# Expected: {"status":"ok"}
```

**Test Intent Classification:**
```bash
python -c "
from app.intent import classify_intent
result = classify_intent('How do I compare to my sector?')
print(f'Intent: {result["intent"]}, Needs SQL: {result["needs_sql"]}')
"
```

**Test ChromaDB Collections:**
```bash
python -c "from app.chroma_store import debug_counts; print(debug_counts())"
```

---

## 📊 Performance Benchmarks

### Expected Latencies (Local Ollama)

| Query Type | Avg Latency | Breakdown |
|------------|-------------|-----------|
| Health check | <5ms | Direct response |
| Chat (no SQL) | 1-2s | Translation (300ms) + Intent (200ms) + LLM (1s) |
| Sector comparison | 2-4s | Intent (200ms) + SQL exec (500ms) + Explain (2s) |
| Full NL→SQL pipeline | 5-10s | Translation + Intent + SQL gen + Exec + Explain |

---

## 🐛 Troubleshooting

### Common Issues

#### "Failed to connect to Ollama"
```bash
# Check if Ollama is running
curl http://localhost:11434/api/tags

# Start Ollama if not running
ollama serve
```

#### "Model not found: nomic-embed-text"
```bash
ollama pull nomic-embed-text
ollama pull llama3.1
ollama pull dolphin3:8b
```

#### "DB_USER and DB_PASSWORD must be set"
```bash
# Verify .env file exists and has correct values
cat .env | grep DB_
```

#### "Unauthorized table access"
Add the table to `allowed_tables.json` and restart the server.

#### "ChromaDB initialization failed"
```bash
# Delete and reinitialize
rm -rf ./chroma_db
python -m app.seed_rules
python -m app.ingest_portfolio
```

---

## 📈 Roadmap

### ✅ Completed
- [x] Multi-stage query routing
- [x] ChromaDB semantic search
- [x] SQL injection prevention
- [x] Connection pooling
- [x] Multilingual support
- [x] Natural language explanations

### 🚧 Planned
- [ ] Comprehensive unit test suite
- [ ] Async operations
- [ ] Redis caching layer
- [ ] API authentication
- [ ] Observability & monitoring
- [ ] Improved entity extraction (NER)

---

## 🤝 Contributing

Contributions are welcome! Areas for improvement:
- Test coverage
- Performance optimizations
- Documentation improvements
- Bug fixes

---

## 📄 License

This project is licensed under the MIT License.

---

## 🙏 Acknowledgments

- **[Ollama](https://ollama.ai/)** - Local LLM inference
- **[ChromaDB](https://www.trychroma.com/)** - Vector database
- **[FastAPI](https://fastapi.tiangolo.com/)** - Web framework
- **[sqlparse](https://github.com/andialbrecht/sqlparse)** - SQL parsing
- **[Pydantic](https://pydantic-docs.helpmanual.io/)** - Data validation

---

**Built with ❤️ for the data analytics community**
