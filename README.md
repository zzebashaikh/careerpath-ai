# CareerPath AI — Coursera Career Transition Planner

Personalized learning-path planner for adult career switchers (academic Project 25: **LLMs, RAG & Agentic AI**).

Given your current skills and a target role, the system:

1. Extracts skills/roles with a **Pydantic AI** agent  
2. Retrieves grounded catalog knowledge with **RAG + ChromaDB**  
3. Loads roles/courses through a real **MCP** client ↔ MCP server (stdio)  
4. Runs a **LangGraph** state machine (gap → search → prereqs → sequence → timeline → validate → human review)  
5. Enforces **guardrails** (no job guarantees, third-party filter, catalog-ID validation)  
6. Lets you review/edit/approve the plan in a polished **Streamlit** product UI

> **Important:** The course catalog is **curated demonstration data**, not a live Coursera API. Catalog IDs like `COURSERA-PY-101` are mock academic identifiers.

**Tagline:** *Your next career starts with a smarter plan.*

---

## Screenshots

Capture screenshots from the running app when preparing a demo submission. The repo does not ship a `docs/screenshots/` folder.

---

## Application features (UI)

- Dark, compact Streamlit product shell (Overview, Setup, Review, Roadmap, Skill Tree, Explore, Progress, Achievements, Challenges, How it works)
- Natural-language skill input with **extract → confirm chips → generate**
- Session-state keyed form fields so starting skills are not lost on Generate
- Target role selector with catalog descriptions and required skills
- Weekly hours slider with live commitment summary
- Human review: drop/reorder courses, adjust hours, approve via LangGraph interrupt/resume
- Gamification (XP, levels, quests, streaks, achievements) — **session-scoped**, same as roadmaps
- My Roadmap page for the approved TransitionPlan (session-scoped)
- How It Works page documenting the real stack (no invented capabilities)

---

## Problem statement

Adult learners changing careers often cannot connect generic recommendations to outcomes: which skills they lack, which courses to take, in what order, and how long it takes. This planner produces an actionable, advisory roadmap — **never** a job guarantee.

---

## Technology stack

| Layer | Technology |
|-------|------------|
| Language | Python 3.12 (3.11+ required) |
| Models | Pydantic + **Pydantic AI** agent |
| Orchestration | **LangChain tools agent** + **LangGraph** planner |
| RAG | ChromaDB + sentence-transformers (hash fallback) |
| MCP | Official MCP SDK `MCPServer` (stdio; formerly FastMCP) |
| LLM | Ollama (`llama3.2`, optional) |
| UI | Streamlit (CareerPath AI product shell) |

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

`src/mcp_server/server.py` exposes catalog tools over **stdio**. `src/mcp_client.py` starts that server as a subprocess and calls tools. At the start of planning, `catalog_cache.warm_from_mcp()` hydrates a session cache via a **single** MCP session (local JSON fallback if MCP fails). After warm-up, LangGraph course/role lookups read the cache rather than spawning a new MCP process per tool call.

### How LangChain tools + agent work (Day 5)

LangChain `@tool` definitions live in `src/tools/`:

| Tool | Module | Purpose |
|------|--------|---------|
| `role_lookup` | `role_lookup.py` | Role / job-market skill requirements |
| `skill_gap_analysis` | `skill_gap.py` | Current skills vs role gap list |
| `course_search` | `course_search.py` | Catalog keyword search |
| `course_sequencer` | `course_sequencer.py` | Gap → sequenced courses + timeline |
| `prerequisite_resolver` | `prereq_resolver.py` | Transitive prereqs + Kahn topo-sort |

`AGENT_TOOLS` exports that list. A genuine tool-calling agent is built in `src/agents/langchain_tools_agent.py` via `langchain.agents.create_agent` + ChatOllama. Run a demo with:

```bash
python scripts/run_tools_agent.py "Look up data_analyst and resolve prereqs for COURSERA-ML-101"
```

The **LangGraph planner** still produces the final `TransitionPlan` deterministically (same underlying functions). The LangChain agent is the Day-5 LLM tool-calling loop over those tools — not a fake wrapper and not a second planner.

### How Pydantic AI is used (Day 6)

Two distinct layers:

1. **Pydantic AI agent** (`src/agents/skill_extraction_agent.py`) — `pydantic_ai.Agent` maps free text → taxonomy skill/role IDs (`SkillExtractionResult`). Invented IDs are rejected. Confidence notes distinguish `pydantic_ai` vs `deterministic_fallback (...)`. Ollama timeouts raise; unreachable Ollama falls back to the keyword mapper (still taxonomy-validated).
2. **Pydantic schemas** (`src/schemas.py`) — `TransitionPlan` is a typed model with nested `Skill`, `GapItem`, `SequencedCourse`, estimated weeks/months/hours, and a required advisory disclaimer. `finalize_plan` builds a `TransitionPlan` and `validate_transition_plan` rejects unknown/empty catalog IDs.

### How LangGraph works

See `src/graph/workflow.py`. Shared `PlannerState` TypedDict. Supports checkpointed `interrupt()` + `Command(resume=...)` human review, plus a re-invoke fallback.

### How sequencing & timeline work

Gap skills → greedy course selection (direct-skill preference) → expand transitive prerequisites → Kahn sort (cycle detection) → hours ÷ weekly hours = weeks.

### How guardrails work

| Guardrail | Module |
|-----------|--------|
| Third-party / PII filter | `src/guardrails/input_filter.py` |
| No job-outcome guarantees | `src/guardrails/disclaimers.py` |
| Catalog-ID enforcement | `src/guardrails/output_validator.py` |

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
# Streamlit UI (redesigned product experience)
streamlit run app/streamlit_app.py
# or: python scripts/run_app.py

# MCP server alone (stdio — for MCP clients / Inspector)
python scripts/run_mcp.py

# Tests
pytest -q

# Evaluation (10 scenarios)
python eval/run_eval.py

# Day-5 LangChain tools agent demo (requires Ollama)
python scripts/run_tools_agent.py
```

Open [http://localhost:8501](http://localhost:8501).

---

## Project layout

```
data/                 curated courses, skills, roles (demo catalog)
src/schemas.py        Pydantic models
src/agents/           Pydantic AI extraction + LangChain tools agent
src/rag/              ingestion, embeddings, Chroma, retriever
src/mcp_server/       MCP server + JSON resources
src/mcp_client.py     real MCP stdio client
src/catalog_cache.py  MCP-warmed session cache
src/tools/            LangChain @tool definitions (AGENT_TOOLS)
src/guardrails/       input / disclaimer / output validation
src/graph/            LangGraph state + workflow
app/
  streamlit_app.py    CareerPath AI UI shell
  styles/theme.css    product theme
  components/         sidebar, chrome
  views/              overview/setup/review/roadmap/explore/…
  game/               XP, streaks, quests, achievements (session-scoped)
  form_payload.py     Streamlit→LangGraph payload helpers
  ui_state.py         session state
eval/                 10 scenarios + runner
tests/                pytest suite
scripts/              run_mcp, ingest_catalog, run_app, enrich_catalog, bench_generation
```

---

## Testing

```bash
source .venv/bin/activate
CAREERPATH_FORCE_DETERMINISTIC=1 pytest -q
python eval/run_eval.py
```

Form payload / starting-skills sync regressions live in `tests/test_form_payload.py`. Day-5 agent loop coverage: `tests/test_langchain_tools_agent.py`.

---

## Evaluation methodology

`eval/scenarios.json` defines **10 ground-truth career transitions**. Each scenario includes:

- Learner profile text + `current_skill_ids`
- `target_role_id`
- `must_cover_skills` — skills the recommended courses must collectively teach
- `optimal_course_ids` — preferred catalog sequence
- `acceptable_extra_courses` — allowed prereq/expansion courses (does not inflate pass by rewriting targets)
- `week_range` — expected timeline band at the stated hours/week

`eval/run_eval.py` runs `run_planner(..., auto_approve=True)` and reports **skill precision / recall / F1**, optimal-course recall, adjacent-pair order agreement, prerequisite validity, and timeline band checks. Scores are not improved by editing ground truth after the fact; low precision usually means prereq expansion taught extra skills beyond `must_cover_skills`.

Example (deterministic local catalog):

```bash
CAREERPATH_FORCE_DETERMINISTIC=1 python eval/run_eval.py
# typical: 10/10 passed | avg precision≈0.40 | avg recall=1.00 | avg F1≈0.56
```

---

## Skill taxonomy (summary)

Canonical skill IDs live in `data/skills.json` (never invent IDs). Domains: programming, data_science, ml_ai, ux_design, product, marketing, cloud_eng, soft_skills, finance, business.

Examples: `python`, `sql`, `pandas`, `statistics`, `ml_fundamentals`, `deep_learning`, `figma`, `user_research`, `excel`, `excel_finance`, `docker`, `kubernetes`, `product_strategy`, `communication`.

Levels: `none` < `beginner` < `intermediate` < `advanced`.

Roles in `data/roles.json` (IDs): `data_scientist`, `data_analyst`, `ux_designer`, `ml_engineer`, `product_manager`, `financial_analyst`, `business_analyst`, `software_engineer`, `digital_marketing_analyst`, `cloud_engineer`.

---

## Limitations & future work

- Catalog is mock data (not live Coursera).  
- Ollama quality varies; deterministic path always available.  
- Streamlit roadmaps are **session-scoped** (not durable cross-session history).  
- Eval precision can be lower than recall because prerequisite courses expand the plan.  
- Future: richer preference modeling, multi-language skills, live job-market APIs.

---

## Disclaimer

Plans are **advisory**. Completing recommended courses does **not** guarantee employment, interviews, salary changes, or job readiness.
