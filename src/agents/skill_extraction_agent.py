"""Genuine Pydantic AI agent for structured skill/role extraction.

Uses the pydantic-ai Agent framework (not just Pydantic BaseModel).
Falls back to deterministic taxonomy matching when Ollama is unavailable.
"""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout
from typing import Optional

from pydantic import BaseModel, Field

from src.mcp_server import resources as R
from src.schemas import Skill, SkillExtractionResult, SkillLevel
from src.timing import timed_stage

# Bound Ollama structured-output so generation cannot hang indefinitely.
OLLAMA_TIMEOUT_S = float(os.getenv("CAREERPATH_OLLAMA_TIMEOUT", "90"))



class _FlatExtraction(BaseModel):
    """Flatter schema for small local models (llama3.2) via Pydantic AI."""

    skill_ids: list[str] = Field(default_factory=list, description="Taxonomy skill IDs only")
    unmatched_mentions: list[str] = Field(default_factory=list)
    role_id: str | None = None


def _taxonomy_prompt_block() -> str:
    skills = R.all_skills_flat()
    roles = R.list_roles()
    skill_lines = ", ".join(f"{s['id']} ({s['name']})" for s in skills)
    role_lines = ", ".join(f"{r['id']} ({r['title']})" for r in roles)
    return (
        f"Known skill IDs: {skill_lines}\n"
        f"Known role IDs: {role_lines}\n"
        "Only use skill IDs and role IDs from these lists. "
        "Put unrecognized skill phrases into unmatched_mentions. "
        "Do not invent taxonomy IDs."
    )


def _deterministic_extract(
    text: str,
    *,
    target_role_hint: str = "",
    default_level: SkillLevel = SkillLevel.INTERMEDIATE,
) -> SkillExtractionResult:
    ids = R.resolve_skill_ids_from_text(text)
    skills = []
    for sid in ids:
        meta = R.skill_by_id(sid)
        if meta:
            skills.append(
                Skill(
                    id=meta["id"],
                    name=meta["name"],
                    domain=meta.get("domain", ""),
                    level=default_level,
                )
            )
    role_id = R.match_role_from_text(target_role_hint or text)
    role_title = None
    if role_id:
        role = R.get_role(role_id)
        role_title = role["title"] if role else role_id

    # Crude unmatched: tokens that look like skills but weren't mapped
    unmatched: list[str] = []
    known_names = {s["name"].lower() for s in R.all_skills_flat()}
    for chunk in text.replace(",", " ").split():
        cleaned = chunk.strip().lower()
        if len(cleaned) > 4 and cleaned.isalpha() and cleaned not in known_names:
            # skip common words
            if cleaned not in {"manager", "teacher", "student", "years", "experience", "background"}:
                continue

    return SkillExtractionResult(
        matched_skills=skills,
        unmatched_mentions=unmatched,
        inferred_role_id=role_id,
        inferred_role_title=role_title,
        confidence_notes="deterministic_fallback",
    )


def extract_skills_and_role(
    user_text: str,
    *,
    target_role_hint: str = "",
    default_level: SkillLevel = SkillLevel.INTERMEDIATE,
) -> SkillExtractionResult:
    """
    Run Pydantic AI agent when available; otherwise deterministic fallback.
    Always validates that skill IDs exist in the taxonomy.
    """
    text = (user_text or "").strip()
    if not text and not target_role_hint:
        return SkillExtractionResult(confidence_notes="empty_input")

    result: Optional[SkillExtractionResult] = None
    with timed_stage("pydantic_ai.skill_extraction") as stage:
        try:
            if os.getenv("CAREERPATH_FORCE_DETERMINISTIC", "").lower() in {"1", "true", "yes"}:
                raise RuntimeError("CAREERPATH_FORCE_DETERMINISTIC enabled")

            from pydantic_ai import Agent
            from pydantic_ai.models.ollama import OllamaModel
            from pydantic_ai.providers.ollama import OllamaProvider

            # Pydantic AI v2 + local Ollama
            base = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
            model_name = os.getenv("OLLAMA_MODEL", "llama3.2")
            # Quick reachability check — avoid long hangs when Ollama is down
            try:
                import httpx

                ping = httpx.get(f"{base}/api/tags", timeout=2.0)
                if ping.status_code != 200:
                    raise RuntimeError(f"Ollama /api/tags returned {ping.status_code}")
            except Exception as ping_exc:
                raise RuntimeError(
                    f"Ollama not reachable at {base} within 2s ({ping_exc}). "
                    "Start Ollama or set CAREERPATH_FORCE_DETERMINISTIC=1."
                ) from ping_exc

            model = OllamaModel(
                model_name,
                provider=OllamaProvider(base_url=f"{base}/v1"),
            )
            # Flat schema is more reliable with llama3.2 than nested Skill enums
            agent: Agent[None, _FlatExtraction] = Agent(
                model,
                output_type=_FlatExtraction,
                retries={"output": 5, "tools": 2},
                system_prompt=(
                    "Extract ONLY current skills the learner already has. "
                    "Return skill_ids using taxonomy IDs only. "
                    "Generic Excel → skill id 'excel' (never excel_finance unless finance is explicit). "
                    "Never map the letter R inside other words to r_lang. "
                    "Set role_id to a known role id. "
                    + _taxonomy_prompt_block()
                ),
            )
            prompt = (
                f"Learner description:\n{text}\n"
                f"Target role hint: {target_role_hint or 'unknown'}\n"
                "Return skill_ids, unmatched_mentions, and role_id."
            )

            def _run_agent():
                return agent.run_sync(
                    prompt,
                    model_settings={"temperature": 0.0, "timeout": OLLAMA_TIMEOUT_S},
                )

            with ThreadPoolExecutor(max_workers=1) as pool:
                fut = pool.submit(_run_agent)
                try:
                    run = fut.result(timeout=OLLAMA_TIMEOUT_S)
                except FuturesTimeout as te:
                    raise TimeoutError(
                        f"Pydantic AI / Ollama skill extraction exceeded "
                        f"{OLLAMA_TIMEOUT_S:.0f}s (model={model_name}). "
                        "Check `ollama ps` / GPU load; retries amplify latency."
                    ) from te

            flat = run.output
            matched = []
            for sid in flat.skill_ids or []:
                meta = R.skill_by_id(sid)
                if meta:
                    matched.append(
                        Skill(
                            id=meta["id"],
                            name=meta["name"],
                            domain=meta.get("domain", ""),
                            level=default_level,
                        )
                    )
            role_meta = R.get_role(flat.role_id) if flat.role_id else None
            result = SkillExtractionResult(
                matched_skills=matched,
                unmatched_mentions=list(flat.unmatched_mentions or []),
                inferred_role_id=flat.role_id if role_meta else None,
                inferred_role_title=role_meta["title"] if role_meta else None,
                confidence_notes="pydantic_ai",
            )
            stage.detail = f"skills={len(matched)} model={model_name}"
        except TimeoutError:
            # Do not silently substitute a "successful" extraction after a hung Ollama call.
            raise
        except Exception as exc:
            result = _deterministic_extract(
                text, target_role_hint=target_role_hint, default_level=default_level
            )
            result.confidence_notes = (
                f"deterministic_fallback ({type(exc).__name__}: {exc})"
            )
            stage.detail = f"fallback ({type(exc).__name__}: {exc})"
            stage.success = True  # intentional offline path when Ollama is unreachable


    # Enforce taxonomy grounding + text evidence (reject invented current skills)
    import re

    text_evidenced = set(R.resolve_skill_ids_from_text(text))
    lower = text.lower()
    if re.search(r"\bpython\b", lower):
        text_evidenced.add("python")
    # Generic Excel → excel (not excel_finance unless finance context is explicit)
    if re.search(r"\bexcel\b", lower):
        if re.search(r"\b(finance|financial|accounting|corporate finance)\b", lower):
            text_evidenced.add("excel_finance")
        else:
            text_evidenced.add("excel")

    def _evidenced_in_text(skill_id: str, skill_name: str) -> bool:
        if skill_id in text_evidenced:
            return True
        # Word-boundary checks — avoid "R" matching inside "marketing"
        patterns = [
            rf"\b{re.escape(skill_name.lower())}\b",
            rf"\b{re.escape(skill_id.lower())}\b",
            rf"\b{re.escape(skill_id.lower().replace('_', ' '))}\b",
        ]
        return any(re.search(p, lower) for p in patterns)

    grounded: list[Skill] = []
    unmatched = list(result.unmatched_mentions or [])
    for s in result.matched_skills or []:
        meta = R.skill_by_id(s.id)
        if not meta:
            unmatched.append(s.name or s.id)
            continue
        if not _evidenced_in_text(s.id, meta["name"]):
            unmatched.append(f"{meta['name']} (not evidenced in input)")
            continue
        grounded.append(
            Skill(
                id=meta["id"],
                name=meta["name"],
                domain=meta.get("domain", ""),
                level=s.level if isinstance(s.level, SkillLevel) else default_level,
            )
        )

    role_id = result.inferred_role_id
    if role_id and not R.get_role(role_id):
        role_id = R.match_role_from_text(role_id) or R.match_role_from_text(target_role_hint)
    if not role_id:
        role_id = R.match_role_from_text(target_role_hint or text)
    role_title = None
    if role_id:
        role = R.get_role(role_id)
        role_title = role["title"] if role else None

    # Merge deterministic keyword hits (union) so Excel/SEO/SQL are not missed
    det = _deterministic_extract(text, target_role_hint=target_role_hint, default_level=default_level)
    have = {s.id for s in grounded}
    for s in det.matched_skills:
        if s.id not in have:
            grounded.append(s)
            have.add(s.id)
    role_id = role_id or det.inferred_role_id
    role_title = role_title or det.inferred_role_title

    # Drop unmatched entries that duplicate grounded skill names
    grounded_names = {s.name.lower() for s in grounded}
    cleaned_unmatched = [
        u for u in unmatched
        if u.lower() not in grounded_names and "not evidenced" not in u.lower()
    ]

    return SkillExtractionResult(
        matched_skills=grounded,
        unmatched_mentions=sorted(set(cleaned_unmatched)),
        inferred_role_id=role_id,
        inferred_role_title=role_title,
        confidence_notes=result.confidence_notes or "pydantic_ai",
    )
