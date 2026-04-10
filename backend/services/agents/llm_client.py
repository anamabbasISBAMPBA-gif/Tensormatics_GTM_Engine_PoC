"""
LLM Client: model-agnostic LLM abstraction using Emergent Integrations.
Two tiers: cheap (GPT-4o-mini) for extraction, reasoning (GPT-4o) for briefs.
Falls back to deterministic stubs when no key is present.
"""
import os
import json
import uuid
import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class LLMResponse:
    text: str
    model: str
    is_stub: bool
    usage_input_tokens: int = 0
    usage_output_tokens: int = 0


MODEL_ROUTES = {
    "cheap": ("openai", "gpt-4o-mini"),
    "reasoning": ("openai", "gpt-4o"),
}


async def llm_complete(system: str, user: str, task: str = "cheap",
                       max_tokens: int = 400, temperature: float = 0.2) -> LLMResponse:
    """Call LLM via Emergent Integrations. Falls back to stub if no key."""
    api_key = os.environ.get("EMERGENT_LLM_KEY", "")
    provider, model_name = MODEL_ROUTES.get(task, MODEL_ROUTES["cheap"])

    if not api_key:
        return _stub_response(system, user, model_name)

    try:
        from emergentintegrations.llm.chat import LlmChat, UserMessage
        chat = LlmChat(
            api_key=api_key,
            session_id=f"agent-{uuid.uuid4().hex[:8]}",
            system_message=system,
        )
        chat.with_model(provider, model_name)
        response = await chat.send_message(UserMessage(text=user))
        return LLMResponse(
            text=response,
            model=f"{provider}/{model_name}",
            is_stub=False,
        )
    except Exception as e:
        logger.warning(f"LLM call failed ({e}), using stub")
        return _stub_response(system, user, model_name)


def _stub_response(system: str, user: str, model: str) -> LLMResponse:
    if "pre_discovery" in system.lower() or "brief" in system.lower():
        text = _stub_brief()
    elif "extract" in system.lower() or "qualification" in system.lower():
        text = _stub_extraction(user)
    else:
        text = f"[stub LLM response] {user[:120]}"
    return LLMResponse(text=text, model=f"stub:{model}", is_stub=True)


def _stub_brief() -> str:
    return (
        "## Account snapshot\n"
        "- Mid-market computer-vision team, US-based, ICP fit confirmed\n"
        "- Recent buying signals: ML hiring surge in the past 60 days\n"
        "- Estimated annotation volume: 50K-250K items / year\n\n"
        "## Likely use case\n"
        "- Image annotation for production CV models, tight QA loop required\n\n"
        "## Talking points\n"
        "1. Lead with throughput SLAs and inter-annotator agreement metrics\n"
        "2. Reference rapid-onboarding playbook for first 10K items\n"
        "3. Ask about current vendor failure mode\n\n"
        "## Recent signals\n"
        "- ML hiring surge detected, suggesting scaling data operations\n\n"
        "## Risks\n"
        "- Budget signal is weak -- confirm on call\n"
        "- DM identity unclear, multi-thread early"
    )


def _stub_extraction(user: str) -> str:
    notes = user.lower()
    if any(k in notes for k in ["$300k", "$500k", "$1m", "250k+"]):
        budget = "$250,000+"
    elif any(k in notes for k in ["$50k", "$100k", "$25k", "$40k"]):
        budget = "$10,000 - $50,000"
    else:
        budget = "Not decided"

    if any(k in notes for k in ["immediately", "asap", "6 weeks", "4 weeks"]):
        timeline = "1-3 months"
    else:
        timeline = "Unknown"

    if any(k in notes for k in ["cto", "head of", "vp ", "director", "decision maker"]):
        dm = "Decision Maker"
    elif any(k in notes for k in ["intern", "junior", "student"]):
        dm = "Evaluator"
    else:
        dm = "Unknown"

    qualified = budget not in ["Not decided", "< $2,500"] and dm != "Evaluator"
    return json.dumps({
        "budget_band": budget,
        "timeline": timeline,
        "decision_maker_status": dm,
        "use_case_category": "Image annotation",
        "estimated_annual_volume": "Unknown",
        "qualified": qualified,
        "disqualification_reason": None if qualified else "Budget too low",
        "sales_fit_score": 3.5,
        "key_concerns": [],
        "next_step": "Send pricing proposal" if qualified else "Long-term nurture",
    })
