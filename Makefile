.PHONY: tests tests-agent tests-judge

tests:
	uv run pytest

tests-agent:
	uv run pytest tests/test_agent.py -s

tests-judge:
	uv run pytest tests/test_judge.py -n 4 -s
