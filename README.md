# anvil-llm-lab

Course notebooks from [Alexey Grigorev's AI Engineering Bootcamp](https://maven.com/) (Maven). Hands-on work through LLM APIs, RAG, tool calling, and agent frameworks, kept flat at the repo root so you can open any notebook immediately.

## Prerequisites

- Python 3.10+
- [uv](https://docs.astral.sh/uv/)
- An OpenAI API key

## Setup

```bash
git clone https://github.com/26th247/anvil-llm-lab.git
cd anvil-llm-lab
uv sync
```

Streamlit chat UI for the documentation agent:

```bash
uv run streamlit run app.py
```

Create a `.env` in the repo root (gitignored):

```env
OPENAI_API_KEY=sk-...
LOGFIRE_TOKEN=pylf_v1_...        # optional: sends app traces to Logfire
LOGFIRE_READ_TOKEN=pylf_v1_...   # optional: query traces for the replay lesson
```

Start Jupyter from the project env:

```bash
uv run jupyter notebook
```

Or open notebooks in Cursor/VS Code and pick the `.venv` kernel (`anvil-llm-lab`).

## Layout

```text
foundations-llm-rag-search/   # week 1: OpenAI API, RAG, structured output
agents/
  agentic_rag/                # week 2: tool calling + agentic loops
  agentic_frameworks/         # week 3: ToyAIKit, PydanticAI, homework
testing_agents/               # week 4: pytest for agents + docs agent under test
tests/                        # pytest suite (uv run pytest)
monitoring/                   # week 5: Logfire tracing notes and demo
evaluations/                  # week 6: offline evaluation notes
```

### Foundations (LLM + RAG + search)

| Notebook | Focus |
| --- | --- |
| `01-openai_api.ipynb` | Chat Completions basics |
| `02-retrieval_augmented_generation.ipynb` | Chunking, indexing with minsearch, RAG Q&A |
| `03-structured_output.ipynb` | Structured / typed model outputs |
| `03.1-streaming_structured_output.ipynb` | Streaming structured responses |
| `04-homework.ipynb` | Week 1 homework (PDF → markdown → RAG) |

### Agentic RAG

| Notebook | Focus |
| --- | --- |
| `01-agentic_rag_and_tool_calling.ipynb` | Tools + function calling beyond plain RAG |
| `02-agentic_loop.ipynb` | Manual agent loop (model ↔ tools) |
| `03-q&a_loop_with_agent_library.ipynb` | Same loop with a small agent library |

### Agent frameworks

| Notebook | Focus |
| --- | --- |
| `01-agent_frameworks_and_implementation.ipynb` | ToyAIKit intro |
| `02-organising_tools_in_a_class.ipynb` | Tool classes + auto-registration |
| `03-going-beyond-rag.ipynb` | Search + fetch tools (snippet vs full doc) |
| `04-pydanticai-prod-ready-agents.ipynb` | PydanticAI agents |
| `05-homework.ipynb` | Wikipedia agent homework (search/fetch, Q1–Q6) |
| `search_tools.py` | Shared search helpers used by the frameworks notebooks |

### Testing agents

- `testing_agents/testing_for_agents.ipynb` - pytest basics, tool order, output quality, costs
- `testing_agents/llm_judges.ipynb` - LLM judge tests
- `testing_agents/{models,tools,doc_agent}.py` - documentation agent under test
- `tests/` - pytest suite (`test_agent.py`, `test_judge.py`, `judge.py`, cost tracker)

```bash
uv sync --group dev
uv run pytest
# or: make tests
```

### Monitoring

- `monitoring/01-logfire.ipynb` - setup notes, session context pattern, custom events, dashboard checklist
- `monitoring/02-trace-replay.ipynb` - download traces, rebuild PydanticAI runs, save for evaluation

### Evaluations

- `evaluations/01-offline-evaluation.ipynb` - equivalence partitioning, the 27-question set, labeling, judge alignment, precision and recall, quality loop
- `evaluations/02-synthetic-data.ipynb` - generating questions from report pages, three judges, tuning, limits of synthetic data
- `app.py` - one `streamlit_session` parent span per chat, so all runs land in one Logfire trace
- Needs `LOGFIRE_TOKEN` in `.env`. Without it the app still runs and prints spans to the console.

## Stack

Managed in `pyproject.toml` via uv (lockfile committed):

- **LLM / agents:** `openai`, `pydantic-ai`, `toyaikit`, `logfire`
- **RAG / docs:** `minsearch`, `markitdown`, `gitsource`, `python-frontmatter`
- **Notebooks:** `jupyter`, `nest-asyncio`, `python-dotenv`, `requests`
- **Tests (dev):** `pytest`, `pytest-asyncio`, `pytest-xdist`

## Notes

- This repo is notebooks-only (`package = false`). There is no installable Python package.
- On Windows, top-level `await` with PydanticAI can kill the Jupyter kernel. Prefer `nest_asyncio` + `run_sync` (see `04-pydanticai-prod-ready-agents.ipynb`).
- Large homework data dirs like `books/` are gitignored; regenerate them from the notebooks when needed.
