"""
CRM Tool Stubs (MCP-compatible interface).
Each function matches the signature from agent_interface_contract.py.
In production, replace bodies with real Apollo MCP server calls.
The function signatures never change -- agents are decoupled from the CRM backend.
"""
from datetime import datetime, timezone


def _mcp_log(call_log: list, tool: str, args: dict, result: dict) -> None:
    call_log.append({
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "tool": tool,
        "args": args,
        "result": result,
    })


def update_crm_stage(call_log: list, lead_id: str, new_stage: str,
                     reason: str, owner_rep_id: str) -> dict:
    """MCP server: apollo-crm/update_stage"""
    args = {"lead_id": lead_id, "new_stage": new_stage,
            "reason": reason, "owner_rep_id": owner_rep_id}
    result = {"status": "ok", "lead_id": lead_id, "stage": new_stage}
    _mcp_log(call_log, "apollo-crm/update_stage", args, result)
    return result


def create_sdr_task(call_log: list, rep_id: str, lead_id: str,
                    task_type: str, due_at: str, context: dict) -> dict:
    """MCP server: apollo-crm/create_task"""
    args = {"rep_id": rep_id, "lead_id": lead_id, "task_type": task_type,
            "due_at": due_at, "context": context}
    result = {"status": "ok", "task_id": f"TASK-{lead_id[-6:]}"}
    _mcp_log(call_log, "apollo-crm/create_task", args, result)
    return result


def create_ae_task(call_log: list, rep_id: str, lead_id: str,
                   task_type: str, due_at: str, context: dict) -> dict:
    """MCP server: apollo-crm/create_task (AE variant)"""
    args = {"rep_id": rep_id, "lead_id": lead_id, "task_type": task_type,
            "due_at": due_at, "context": context}
    result = {"status": "ok", "task_id": f"AE-TASK-{lead_id[-6:]}"}
    _mcp_log(call_log, "apollo-crm/create_task", args, result)
    return result


def trigger_sequence(call_log: list, lead_id: str, sequence_id: str) -> dict:
    """MCP server: apollo-crm/enroll_sequence"""
    args = {"lead_id": lead_id, "sequence_id": sequence_id}
    result = {"status": "ok", "enrolled": True}
    _mcp_log(call_log, "apollo-crm/enroll_sequence", args, result)
    return result


def attach_brief_to_lead(call_log: list, lead_id: str, brief_text: str,
                         brief_kind: str = "pre_discovery") -> dict:
    """MCP server: apollo-crm/attach_note"""
    args = {"lead_id": lead_id, "kind": brief_kind, "text_length": len(brief_text)}
    result = {"status": "ok", "note_id": f"NOTE-{lead_id[-6:]}"}
    _mcp_log(call_log, "apollo-crm/attach_note", args, result)
    return result
