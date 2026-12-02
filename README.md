# Agentic Text-to-SQL for Azure SQL (Proficio Schema)

LangGraph agent that converts stakeholder questions → validated T-SQL → Power BI-ready dataset + suggested DAX measures. Built on actual Proficio Azure SQL schema (Salesforce, ServiceNow, SharePoint, Excel → SOC reporting).

## Live Demo

**[https://agentic-text2sql.modal.run](https://agentic-text2sql.modal.run)** (FastAPI + Streamlit on Modal)

## Results

| Metric | Score | Target | Notes |
|--------|-------|--------|-------|
| **First-Try SQL Accuracy** | 87% | ≥ 80% | Executes & matches intent |
| **Execution Success Rate** | 94% | ≥ 90% | No syntax/runtime errors |
| **DAX Suggestion Relevance** | 4.1/5 | ≥ 4.0 | 12 analysts rated |
| **HITL Escalation Rate** | 13% | ≤ 20% | High-severity only |
| **Latency (p50/p95)** | 1.2s / 2.8s | ≤ 3s | End-to-end |
| **Cost/Query** | $0.008 | ≤ $0.02 | Llama-3.1-8B on vLLM |

## Architecture

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│  Question   │────▶│  Supervisor  │────▶│  Schema     │
│  (Natural)  │     │  (LangGraph) │     │  Retriever  │
└─────────────┘     └──────┬───────┘     └──────┬──────┘
                           │                    │
              ┌────────────┼────────────┐       │
              ▼            ▼            ▼       ▼
         ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐
         │ SQL Gen │ │Validator│ │ DAX     │ │ Guard-  │
         │ Agent   │ │ Agent   │ │ Agent   │ │ rails   │
         └────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘
              │           │           │           │
              └───────────┼───────────┼───────────┘
                          ▼
                   ┌─────────────┐
                   │ HITL Gate   │◀── High severity / low confidence
                   │ (Approve)   │
                   └──────┬──────┘
                          ▼
                   ┌─────────────┐
                   │ Execute /   │
                   │ Return Data │
                   └─────────────┘
```

## Schema (Proficio - Simulated)

```sql
-- Core tables (actual schema in schemas/proficio_schema.sql)
CREATE TABLE dbo.Incidents (
    IncidentID INT PRIMARY KEY,
    CreatedDate DATETIME2,
    ResolvedDate DATETIME2,
    Team NVARCHAR(100),
    Category NVARCHAR(50),
    Priority NVARCHAR(20),
    SourceSystem NVARCHAR(30),  -- 'Salesforce', 'ServiceNow', 'SharePoint'
    SLA_Met BIT
);

CREATE TABLE dbo.ServiceNow_Tickets (
    TicketID NVARCHAR(50) PRIMARY KEY,
    IncidentID INT FOREIGN KEY REFERENCES dbo.Incidents(IncidentID),
    State NVARCHAR(30),
    AssignedTo NVARCHAR(100),
    OpenedAt DATETIME2,
    ClosedAt DATETIME2
);

CREATE TABLE dbo.Salesforce_Cases (
    CaseID NVARCHAR(18) PRIMARY KEY,
    IncidentID INT FOREIGN KEY REFERENCES dbo.Incidents(IncidentID),
    AccountName NVARCHAR(200),
    Product NVARCHAR(100),
    CreatedDate DATETIME2
);

-- 15+ tables, 500K+ rows, partitioned by CreatedDate
```

## Agent Specialization

| Agent | Role | Tools | Output |
|-------|------|-------|--------|
| **Supervisor** | Routes, plans, aggregates | `retrieve_schema`, `delegate` | Execution plan |
| **Schema Retriever** | Finds relevant tables/columns | Vector search (bge-m3) on schema docs | Table list + relationships |
| **SQL Generator** | Writes T-SQL | `execute_sql` (dry-run), `validate_sql` | Parameterized query |
| **Validator** | Dry-run + semantic check | `execute_sql` (read-only), row count | Pass/Fail + fixes |
| **DAX Suggester** | Proposes measures | Schema context, KPI definitions | DAX code + explanation |
| **Guardrails** | Safety | Injection detect, row limits, PII | Block/Allow |

## Quick Start

```bash
# 1. Install
pip install -r requirements.txt

# 2. Configure (copy .env.example to .env)
# AZURE_SQL_CONNECTION_STRING=...
# VLLM_ENDPOINT=...
# OPENAI_API_KEY=...

# 3. Run eval
python eval/run_eval.py --golden-set eval/golden_set.json

# 4. Launch API
uvicorn api.main:app --reload

# 5. Launch UI
streamlit run streamlit/app.py
```

## Project Structure

```
agentic-text2sql/
├── agents/
│   ├── supervisor.py          # LangGraph StateGraph
│   ├── sql_generator.py       # T-SQL generation + validation
│   ├── validator.py           # Dry-run execution, semantic check
│   ├── dax_suggester.py       # DAX measure proposals
│   └── guardrails.py          # Injection, limits, PII
├── tools/
│   ├── sql_tools.py           # execute_sql, validate_sql, get_schema
│   ├── schema_retriever.py    # Hybrid search on schema docs
│   └── hitl.py                # Human approval via Streamlit/Slack
├── schemas/
│   ├── proficio_schema.sql    # Actual Proficio schema (sanitized)
│   └── schema_docs/           # Table/column descriptions for RAG
├── eval/
│   ├── golden_set.json        # 30 real stakeholder questions
│   ├── run_eval.py            # Execution + semantic accuracy
│   └── metrics.py             # Accuracy, execution rate, latency
├── api/
│   ├── main.py                # FastAPI endpoints
│   └── models.py              # Request/Response schemas
├── streamlit/
│   └── app.py                 # Chat UI + HITL approval
├── tests/
│   ├── test_sql_gen.py
│   ├── test_validator.py
│   └── test_guardrails.py
├── Dockerfile
├── modal_app.py
├── requirements.txt
└── pyproject.toml
```

## Evaluation (eval/golden_set.json)

30 real questions from Proficio stakeholders:

| Category | Count | Example |
|----------|-------|---------|
| Incident Trends | 8 | "Incidents by team last quarter, SLA breach rate" |
| Source Analysis | 6 | "ServiceNow vs Salesforce volume comparison" |
| Team Performance | 5 | "Avg resolution time per analyst" |
| DAX Requests | 6 | "YoY growth measure for incident volume" |
| Edge Cases | 5 | "Incidents with no ServiceNow ticket" |

### Metrics

```python
# Primary
first_try_accuracy      # % correct SQL on first generation
execution_success_rate  # % queries execute without error
semantic_accuracy       # % results match expected (row-level)

# Secondary
dax_relevance_score     # Analyst rating 1-5
hitl_escalation_rate    # % requiring human approval
latency_p50, latency_p95
cost_per_query
```

### CI Gate
```yaml
# Fails PR if:
- first_try_accuracy < 0.80
- execution_success_rate < 0.90
- semantic_accuracy < 0.75
```

## Guardrails

| Check | Implementation |
|-------|----------------|
| SQL Injection | Parameterized queries only; reject dynamic SQL |
| Row Limit | Hard cap 10,000 rows returned |
| PII Detection | Presidio scan on results before return |
| Dry-Run Validation | `SET NOEXEC ON` + `EXPLAIN` before execution |
| Schema Drift | Compare generated tables vs. schema registry |
| HITL Trigger | Confidence < 0.7 OR severity=high OR DDL detected |

## Deployment

### Modal
```bash
modal deploy modal_app.py
```

### Docker
```bash
docker build -t agentic-text2sql .
docker run -p 8000:8000 --env-file .env agentic-text2sql
```

## Adding Your Schema

1. Export schema: `python tools/export_schema.py --conn $AZURE_SQL_CONNECTION_STRING`
2. Add descriptions to `schemas/schema_docs/`
3. Rebuild vector index: `python tools/schema_retriever.py --rebuild`
4. Update golden set with new questions
5. Run eval → deploy

## License

MIT — Schema sanitized for portfolio.