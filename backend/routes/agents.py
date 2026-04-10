"""Agent execution API: trigger agents via plug-and-play registry, view run history."""
from fastapi import APIRouter, Body
from motor.motor_asyncio import AsyncIOMotorDatabase

router = APIRouter(prefix="/api/agents", tags=["agents"])

_db_ref = None

def set_db(db: AsyncIOMotorDatabase):
    global _db_ref
    _db_ref = db


# Import agent implementations to register them
import services.agents.agent_implementations  # noqa: F401
from services.agents.base_agent import get_agent, list_agents


@router.get("/registry")
async def get_registry():
    """List all registered agents with their I/O schemas (plug-and-play discovery)."""
    return list_agents()


@router.post("/run/{agent_name}")
async def run_agent_generic(agent_name: str, inputs: dict = Body(default={})):
    """Generic agent executor — plug-and-play. Call any registered agent by name."""
    agent = get_agent(agent_name)
    return await agent.run(inputs, _db_ref)


@router.post("/triage")
async def run_triage(lead_id: str = Body(..., embed=True)):
    agent = get_agent("sdr_triage")
    return await agent.run({"lead_id": lead_id}, _db_ref)


@router.post("/brief")
async def run_brief(lead_id: str = Body(..., embed=True)):
    agent = get_agent("pre_discovery_brief")
    return await agent.run({"lead_id": lead_id}, _db_ref)


@router.post("/log")
async def run_log(lead_id: str = Body(..., embed=True), notes: str = Body(...)):
    agent = get_agent("post_discovery_log")
    return await agent.run({"lead_id": lead_id, "notes": notes}, _db_ref)


@router.post("/stalled")
async def run_stalled():
    agent = get_agent("stalled_deal")
    return await agent.run({}, _db_ref)


@router.post("/outbound")
async def run_outbound(top_n: int = Body(default=20, embed=True)):
    agent = get_agent("outbound_signal")
    return await agent.run({"top_n": top_n}, _db_ref)


@router.get("/history")
async def get_history(limit: int = 50):
    runs = await _db_ref.agent_runs.find(
        {}, {"_id": 0}
    ).sort("timestamp", -1).limit(limit).to_list(limit)
    return runs


@router.get("/lead-ids")
async def get_available_lead_ids(limit: int = 20):
    """Return sample lead IDs for the UI dropdowns."""
    import pandas as pd
    from pathlib import Path
    feat_path = Path(__file__).parent.parent / "data" / "features" / "model1_mql_to_sal.csv"
    if feat_path.exists():
        df = pd.read_csv(feat_path)
        return {"lead_ids": df["lead_id"].head(limit).tolist()}
    return {"lead_ids": []}


@router.get("/stats")
async def get_agent_stats():
    """Agent routing and tool usage stats for dashboard charts."""
    runs = await _db_ref.agent_runs.find({}, {"_id": 0}).to_list(1000)
    # Routing: count by agent
    routing = {}
    tools = {}
    for run in runs:
        agent = run.get("agent", "unknown")
        routing[agent] = routing.get(agent, 0) + 1
        for call in run.get("result", {}).get("crm_calls", []):
            tool = call.get("tool", "unknown")
            tools[tool] = tools.get(tool, 0) + 1

    return {
        "total_runs": len(runs),
        "routing": [{"agent": k, "count": v} for k, v in sorted(routing.items(), key=lambda x: -x[1])],
        "tools": [{"tool": k, "count": v} for k, v in sorted(tools.items(), key=lambda x: -x[1])],
    }
