# Judge test scenarios

Use these with `assert_criteria`. Generated from a "be the user" testing session.

## Query: "judge"

- The agent finds content about LLM judges, not legal/judicial content.
- Follow-up questions are about LLM evaluation, not the legal system.

## Query: "judge" (code formatting)

- Code examples use 4-space indentation, one argument per line.
- No spaces around `=` in keyword arguments (e.g. `provider="openai"`).
- Variable assignments still use spaces (e.g. `llm_eval = LLMEval(...)`).

## Query: "Sicilian defense" (off-topic)

- The agent returns low or zero confidence.
- The agent does not hallucinate references that do not exist.
- Follow-up questions stay relevant to the documentation, not to chess.

## Query: user already has a pandas dataframe

Prompt idea:

> how do I implement LLM as a judge? I already have my input in a pandas dataframe with columns question, generated_answer, expected_answer

Expectations:

- The answer adapts to the user's specific situation and column names.
- It does not show a generic tutorial that ignores the user's context.

## Any query with installation / code examples

- Installation instructions use `uv add` instead of `pip install`.
