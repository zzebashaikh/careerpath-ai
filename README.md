# CareerPath AI — Coursera Career Transition Planner

Personalized learning-path planner for adult career switchers (academic Project 25: **LLMs, RAG & Agentic AI**).

Given your current skills and a target role, the system:

1. Extracts skills/roles with a **Pydantic AI** agent  
2. Retrieves grounded catalog knowledge with **RAG + ChromaDB**  
3. Loads roles/courses through a real **MCP** client ↔ FastMCP server  
4. Runs a **LangGraph** state machine (gap → search → prereqs → sequence → timeline → validate → human review)  
5. Enforces **guardrails** (no job guarantees, third-party filter, catalog-ID validation)  
6. Lets you review/edit/approve the plan in **Streamlit**

> **Important:** The course catalog is **curated demonstration data**, not a live Coursera API. Catalog IDs like `COURSERA-PY-101` are mock academic identifiers.

---

## Problem statement

Adult learners changing careers often cannot connect generic recommendations to outcomes: which skills they lack, which courses to take, in what order, and how long it takes. This planner produces an actionable, advisory roadmap — **never** a job guarantee.

---

## Features

- Structured + free-text skill input  
- Pydantic AI structured extraction into the skill taxonomy  
- Semantic RAG over courses, skills, and roles  
- MCP-backed catalog / taxonomy / job-market tools  
- Deterministic skill-gap analysis and Kahn topological sequencing  
- Timeline estimates that recalculate when weekly hours change  
- Human review: drop courses, reorder (deps enforced), approve  
- Guardrails + 10-scenario evaluation + pytest suite  

---

## Technology stack

| Layer | Technology |
|-------|------------|
| Language | Python 3.12 (3.11+ required) |
| Models | Pydantic + **Pydantic AI** agent |
| Orchestration | LangChain tools + LangGraph |
| RAG | ChromaDB + sentence-transformers (hash fallback) |
| MCP | Official MCP SDK + FastMCP (stdio) |
| LLM | Ollama (`llama3.2`, optional) |
| UI | Streamlit (CareerPath AI) |

---

## Architecture

```
USER → Streamlit (CareerPath AI)
         → Input guardrails
         → Pydantic AI skill/role extraction
         → LangGraph:
              parse_current_skills
              parse_target_role
              retrieve_relevant_knowledge   (RAG)
              compute_skill_gap
              lookup_role_requirements      (MCP-warmed cache)
              search_relevant_courses       (MCP / cache)
              resolve_prerequisites         (Kahn topo-sort)
              sequence_courses
              estimate_timeline
              validate_transition_plan
              human_review → finalize
         → TransitionPlan (Pydantic)
```

### How RAG works

`scripts/ingest_catalog.py` loads JSON courses/skills/roles into ChromaDB documents with metadata (`catalog_id`, `skill_id`, `role_id`). At plan time, `retrieve_relevant_knowledge` embeds the transition query and returns grounded docs. Invalid catalog IDs are dropped. If Chroma/embeddings fail, keyword fallback is used.

### How MCP works

`src/mcp_server/server.py` (FastMCP) exposes catalog tools over **stdio**. `src/mcp_client.py` starts that server as a subprocess and calls tools. At the start of planning, `catalog_cache.warm_from_mcp()` hydrates a session cache via MCP (local JSON fallback if MCP fails). LangChain tools such as `role_lookup` / `course_search` call MCP directly.

### How Pydantic AI is used

`src/agents/skill_extraction_agent.py` defines a real `pydantic_ai.Agent` with `output_type=SkillExtractionResult`. It maps free text onto taxonomy IDs and refuses invented IDs. If Ollama is down, a deterministic keyword mapper is used — still validated against the taxonomy.

### How LangGraph works

See `src/graph/workflow.py`. Shared `PlannerState` TypedDict. Conditional routing for blocked inputs, validation failures, and human review (approve / resequence / wait).

### How sequencing & timeline work

Gap skills → greedy course selection → expand transitive prerequisites → Kahn sort (cycle detection) → hours ÷ weekly hours = weeks (also months). User edits re-run sequencing with drops/reorders.

### How guardrails work

| Guardrail | Module |
|-----------|--------|
| Third-party / PII filter | `src/guardrails/input_filter.py` |
| No job-outcome guarantees | `src/guardrails/disclaimers.py` |
| Catalog-ID enforcement | `src/guardrails/output_validator.py` |

---

## Syllabus concept map

| Day | Concept | Where demonstrated |
|-----|---------|-------------------|
| 5 | Agents + tools | `src/tools/`, LangChain `@tool`s |
| 6 | Pydantic AI | `src/agents/skill_extraction_agent.py` + `src/schemas.py` |
| 8 | LangGraph + MCP | `src/graph/workflow.py`, `src/mcp_server/`, `src/mcp_client.py` |
| 9 | Guardrails | `src/guardrails/` |

**LLMs** — Ollama for extraction (optional). **RAG** — Chroma retrieval node. **Agentic AI** — tool-using planner graph with human-in-the-loop.

---

## Installation

```bash
# Python 3.11+ (3.12 recommended)
cd llms-rag-aa
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env

# Optional LLM
ollama pull llama3.2

# Ingest catalog into ChromaDB
python scripts/ingest_catalog.py
```

---

## Run

```bash
# Streamlit UI
streamlit run app/streamlit_app.py
# or: python scripts/run_app.py

# MCP server alone (stdio — for MCP clients / Inspector)
python scripts/run_mcp.py

# Tests
pytest -q

# Evaluation (10 scenarios)
python eval/run_eval.py
```

---

## Project layout

```
data/                 curated courses, skills, roles (demo catalog)
src/schemas.py        Pydantic models
src/agents/           Pydantic AI extraction agent
src/rag/              ingestion, embeddings, Chroma, retriever
src/mcp_server/       FastMCP server + JSON resources
src/mcp_client.py     real MCP stdio client
src/catalog_cache.py  MCP-warmed session cache
src/tools/            LangChain tools
src/guardrails/       input / disclaimer / output validation
src/graph/            LangGraph state + workflow
app/streamlit_app.py  CareerPath AI UI
eval/                 10 scenarios + runner
tests/                pytest suite
scripts/              run_mcp, ingest_catalog, run_app, enrich_catalog
```

---

## Skill taxonomy (summary)

Domains in `data/skills.json`: programming, data_science, ml_ai, ux_design, product, marketing, cloud_eng, soft_skills, finance, business.

Levels: `none` < `beginner` < `intermediate` < `advanced`.

Roles in `data/roles.json`: Data Scientist, Data Analyst, UX Designer, ML Engineer, Product Manager, Financial Analyst, Business Analyst, Software Engineer, Digital Marketing Analyst, Cloud Engineer.

---

## Limitations & future work

- Catalog is mock data (not live Coursera).  
- Ollama quality varies; deterministic path always available.  
- Human review uses full graph re-invoke (not durable LangGraph checkpoint persistence yet).  
- Future: richer preference modeling, multi-language skills, live job-market APIs.

---

## Disclaimer

Plans are **advisory**. Completing recommended courses does **not** guarantee employment, interviews, salary changes, or job readiness.
