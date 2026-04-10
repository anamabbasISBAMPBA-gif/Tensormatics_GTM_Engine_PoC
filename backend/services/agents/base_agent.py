"""
BaseAgent: Abstract plug-and-play agent interface.
Professor Point #7: "Plug and play agent I/O interfaces"

Every agent in the system inherits from BaseAgent and implements:
  - name, description (metadata)
  - input_schema, output_schema (I/O contract)
  - _run() (core logic)

To add a new agent:
  1. Subclass BaseAgent
  2. Define name, description, input_schema, output_schema
  3. Implement async _run(inputs, db) -> dict
  4. Register in AGENT_REGISTRY

The run() method handles: validation, logging, error handling, persistence.
Agents are decoupled from CRM backends via crm_tools (MCP interface).
Agents are decoupled from LLMs via llm_client (model-agnostic).
"""
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any
import uuid
import logging

logger = logging.getLogger(__name__)


class BaseAgent(ABC):
    """Abstract base class for all GTM agents. Plug-and-play contract."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique agent identifier. e.g. 'sdr_triage'"""

    @property
    @abstractmethod
    def description(self) -> str:
        """One-line description of what this agent does."""

    @property
    @abstractmethod
    def input_schema(self) -> dict:
        """JSON-schema-like dict describing required inputs.
        Example: {"lead_id": "str (required)", "notes": "str (optional)"}
        """

    @property
    @abstractmethod
    def output_schema(self) -> dict:
        """JSON-schema-like dict describing output fields.
        Example: {"status": "str", "score": "float", "band": "str"}
        """

    @abstractmethod
    async def _run(self, inputs: dict, db: Any) -> dict:
        """Core agent logic. Must return a dict matching output_schema."""

    async def run(self, inputs: dict, db: Any) -> dict:
        """Execute agent with logging, persistence, and error handling."""
        run_id = str(uuid.uuid4())
        start = datetime.now(timezone.utc)
        logger.info(f"[{self.name}] run={run_id} started inputs={list(inputs.keys())}")

        try:
            result = await self._run(inputs, db)
            result["_run_id"] = run_id
            result["_agent"] = self.name
            result["_duration_ms"] = int((datetime.now(timezone.utc) - start).total_seconds() * 1000)
        except Exception as e:
            logger.error(f"[{self.name}] run={run_id} FAILED: {e}")
            result = {
                "_run_id": run_id,
                "_agent": self.name,
                "status": "error",
                "error": str(e),
                "_duration_ms": int((datetime.now(timezone.utc) - start).total_seconds() * 1000),
            }

        # Persist to MongoDB
        run_doc = {
            "run_id": run_id,
            "agent": self.name,
            "lead_id": inputs.get("lead_id", "SYSTEM"),
            "timestamp": start.isoformat(),
            "result": {k: v for k, v in result.items() if not k.startswith("_")},
        }
        try:
            await db.agent_runs.insert_one(run_doc)
        except Exception as e:
            logger.warning(f"[{self.name}] failed to persist run: {e}")

        logger.info(f"[{self.name}] run={run_id} completed in {result['_duration_ms']}ms")
        return result

    def spec(self) -> dict:
        """Return agent specification (for registry/docs)."""
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
            "output_schema": self.output_schema,
        }


# ── Agent Registry ──────────────────────────────────────────────────
AGENT_REGISTRY: dict[str, BaseAgent] = {}


def register_agent(cls):
    """Decorator: instantiate the class and register the instance."""
    instance = cls()
    AGENT_REGISTRY[instance.name] = instance
    return cls


def get_agent(name: str) -> BaseAgent:
    if name not in AGENT_REGISTRY:
        raise ValueError(f"Agent '{name}' not registered. Available: {list(AGENT_REGISTRY.keys())}")
    return AGENT_REGISTRY[name]


def list_agents() -> list[dict]:
    return [a.spec() for a in AGENT_REGISTRY.values()]
