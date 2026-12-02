"""Helpers for inspecting agent runs in tests."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List

from jaxn import JSONParserHandler

from doc_agent import AgentStreamRunner
from tests.cost_tracker import capture_usage


@dataclass
class ToolCall:
    name: str
    args: Dict[str, Any]


def collect_tools(messages) -> List[ToolCall]:
    """Collect real tool calls from result.new_messages(), skipping final_result."""
    tool_calls: List[ToolCall] = []

    for m in messages:
        for p in m.parts:
            if p.part_kind != "tool-call":
                continue
            if p.tool_name == "final_result":
                continue
            tool_calls.append(ToolCall(p.tool_name, p.args))

    return tool_calls


def get_model_name(agent):
    provider = agent.model.system
    model_name = agent.model.model_name
    return f"{provider}:{model_name}"


async def run_agent_test(agent, user_prompt, message_history=None):
    """Run the agent with a quiet JSON handler and capture usage for cost tracking."""
    runner = AgentStreamRunner(agent, JSONParserHandler())
    result = await runner.run(user_prompt, message_history)

    model = get_model_name(agent)
    capture_usage(model, result)
    return result
