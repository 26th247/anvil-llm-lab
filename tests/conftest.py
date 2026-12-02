"""Shared fixtures for the documentation agent tests."""

from time import time

import pytest
from dotenv import load_dotenv

from doc_agent import DocumentationAgentConfig, create_agent
from tests.cost_tracker import display_total_usage, reset_cost_file
from tools import create_documentation_tools_cached

load_dotenv()


def pytest_sessionstart(session):
    reset_cost_file()


def pytest_sessionfinish(session, exitstatus):
    display_total_usage()


@pytest.fixture(scope="module")
def agent():
    """Create the agent once per test module."""
    t0 = time()

    tools = create_documentation_tools_cached()
    agent_config = DocumentationAgentConfig()
    built = create_agent(agent_config, tools)

    t1 = time()
    print(f"loading agent took {t1 - t0}")

    return built
