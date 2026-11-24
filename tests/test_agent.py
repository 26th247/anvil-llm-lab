"""First agent test — smoke-check that a real run returns a structured answer."""

import pytest
from dotenv import load_dotenv

from doc_agent import (
    DEFAULT_INSTRUCTIONS,
    DocumentationAgentConfig,
    create_agent,
    run_agent_stream,
)
from tools import create_documentation_tools_cached

# Load OPENAI_API_KEY (and any other secrets) before the agent talks to the API.
load_dotenv()


def create_test_agent():
    """Build the same agent shape we use in notebooks / main — cached tools + config."""
    tools = create_documentation_tools_cached()
    agent_config = DocumentationAgentConfig(instructions=DEFAULT_INSTRUCTIONS)
    return create_agent(agent_config, tools)


@pytest.mark.asyncio
async def test_agent_runs():
    """
    End-to-end smoke test (real LLM + real docs index).

    Checks that the structured RAGResponse has the fields we care about:
    - answer is present
    - confidence is a non-negative score
    - found_answer is True for an on-topic query
    - at least one follow-up question was generated
    """
    agent = create_test_agent()

    user_prompt = "llm as a judge"
    result = await run_agent_stream(agent, user_prompt)

    search_result = result.output
    assert search_result.answer is not None
    assert search_result.confidence >= 0.0
    assert search_result.found_answer is True
    assert len(search_result.followup_questions) > 0
