# Coursera: Career Transition Planner — CareerPath AI

Academic Project 25 (**LLMs, RAG & Agentic AI**). Personalized learning-path planner for adult career switchers.

**Product name:** CareerPath AI  
**Assignment title:** Coursera: Career Transition Planner

Given current skills and a target role, the system extracts taxonomy skills (Pydantic AI + Ollama), retrieves catalog context (RAG / ChromaDB), loads courses via MCP, plans with LangGraph (gaps → courses → prerequisites → timeline → human review), and exposes the same catalog tools through a LangChain tool-calling agent.

> The course catalog is **curated demonstration data** in `data/*.json` — **not** a live Coursera API. IDs such as `COURSERA-PY-101` are mock academic identifiers.

---

## Problem statement

Career switchers need to know which skills they lack, which courses close those gaps, in what prerequisite-safe order, and how long study may take at a realistic weekly pace. CareerPath AI produces an **advisory** roadmap grounded in a fixed demo catalog — never a job or salary guarantee.

## Key features

- Streamlit UI: Setup → generate → human review → roadmap (session-scoped progress / XP)
- Natural-language skill extraction with confirm-and-generate flow
- Target-role selector, weekly hours, drop/reorder courses before approve
- LangGraph interrupt/resume for checkpointed review (sidebar toggle)
- 10 ground-truth evaluation scenarios under `eval/`

## Technology stack

| Layer | Technology |
|-------|------------|
| Language | Python 3.12 (3.11+) |
| LLM | Ollama (`llama3.2`, optional) |
| Extraction | Pydantic AI |
| Tools / agent | LangChain `@tool` + `create_agent` |
| Orchestration | LangGraph |
| Catalog | MCP SDK (`MCPServer`, stdio) |
| RAG | ChromaDB + sentence-transformers |
| Schemas | Pydantic v2 (`TransitionPlan`) |
| UI | Streamlit |

## Architecture

```mermaid
flowchart TB
  UI[Streamlit CareerPath AI] --> PAI[Pydantic AI extraction]
  UI --> LG[LangGraph planner]
  LCA[LangChain tools agent] --> MCP[MCP stdio server]
  LG --> CACHE[catalog_cache]
  LG --> CH[ChromaDB RAG]
  CACHE --> MCP
  MCP --> JSON[data/*.json]
  CH --> JSON
  LG --> UI
```

**End-to-end:** guardrails → skill/role parse → RAG retrieve → skill gaps → course search → Kahn prerequisites → sequence → timeline → validate → human review → `TransitionPlan`.

### Component notes

| Component | Role in this repo |
|-----------|-------------------|
| **MCP** | `src/mcp_server/server.py` + `src/mcp_client.py` — catalog tools over stdio; planner warms `catalog_cache` in one session |
| **LangChain** | `src/tools/` (`AGENT_TOOLS`) + `src/agents/langchain_tools_agent.py` — Day-5 tool-calling agent (does not replace LangGraph planning) |
| **Pydantic AI** | `src/agents/skill_extraction_agent.py` — NL → taxonomy IDs; labeled deterministic fallback if Ollama is down |
| **LangGraph** | `src/graph/workflow.py` — planning state machine + interrupt/resume |
| **RAG** | `src/rag/` + `scripts/ingest_catalog.py` — embed catalog into Chroma; query at plan time |
| **Guardrails** | `src/guardrails/` — third-party/PII filter, no job guarantees, catalog-ID + disclaimer validation |

---

## Installation

```bash
cd llms-rag-aa
python3.12 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

### Ollama (optional for live AI)

```bash
# Install from https://ollama.com — then:
ollama pull llama3.2
```

Defaults in `.env.example`: `OLLAMA_BASE_URL=http://localhost:11434`, `OLLAMA_MODEL=llama3.2`, `EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2`, `CHROMA_DIR=chroma_db`, `DATA_DIR=data`.

### Ingest catalog into ChromaDB

```bash
python scripts/ingest_catalog.py
```

## Run

```bash
# Streamlit UI
streamlit run app/streamlit_app.py
# or: python scripts/run_app.py

# MCP server alone (stdio)
python scripts/run_mcp.py

# Day-5 LangChain tools agent (requires Ollama)
python scripts/run_tools_agent.py \
  "Look up data_analyst and resolve prereqs for COURSERA-ML-101"

# Tests
CAREERPATH_FORCE_DETERMINISTIC=1 pytest -q

# Evaluation (10 scenarios)
CAREERPATH_FORCE_DETERMINISTIC=1 python eval/run_eval.py
```

Open the Local URL Streamlit prints (typically http://localhost:8501).

Recorded eval aggregate (deterministic local catalog): **10/10 passed** · avg precision **0.403** · recall **1.000** · F1 **0.557**. Lower precision usually reflects prerequisite expansion beyond `must_cover_skills`.

---

## Project structure

```
data/                 curated courses, skills, roles
src/agents/           Pydantic AI extraction + LangChain tools agent
src/graph/            LangGraph workflow
src/tools/            LangChain @tool definitions
src/mcp_server/       MCP catalog server
src/mcp_client.py     MCP stdio client
src/catalog_cache.py  MCP-warmed session cache
src/rag/              embeddings, Chroma, retriever
src/guardrails/       input / disclaimer / output validation
src/schemas.py        TransitionPlan and related models
app/                  Streamlit product shell
eval/                 scenarios + runner
tests/                pytest suite
scripts/              run_app, run_mcp, ingest_catalog, run_tools_agent, …
```

## Limitations & disclaimer

- Demo catalog only — not live Coursera or live job-market data.
- Ollama optional; extraction may use a labeled deterministic fallback.
- Streamlit plans and gamification are **session-scoped**.
- Plans are **advisory**. Completing courses does **not** guarantee employment, interviews, or salary outcomes.

This repository is an academic demonstration. Do not commit secrets; none are required for local demos.
