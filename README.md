# multi-agent

## What is included

- Multi-agent customer support workflow built with LangGraph
- Music and invoice sub-agents
- Supervisor routing
- Human-in-the-loop verification
- Long-term memory load/save nodes
- Evaluation scripts for:
  - final response
  - single-step routing
  - trajectory

## Project structure

- `src/multi_agent_app/`: app package
- `scripts/run_demo.py`: run a local demo conversation
- `scripts/run_evals.py`: run evaluations in LangSmith

## Setup

```bash
cd /data/lkj/code/multi-agent
python -m venv .venv
source .venv/bin/activate
pip install -e .
cp .env.example .env
# fill your keys in .env
```

## Run demo

```bash
python scripts/run_demo.py
```

## Run evaluations

```bash
python scripts/run_evals.py --mode final
python scripts/run_evals.py --mode single
python scripts/run_evals.py --mode trajectory
```

## Memory backends

This project supports configurable memory backends:

- Short-term memory (checkpoints): `memory` or `redis`
- Long-term memory (user profile): `memory` or `postgres`

Default setup keeps both in-memory for local quickstart.
Switch backends via `.env`:

```bash
SHORT_TERM_MEMORY_BACKEND=redis
SHORT_TERM_REDIS_URL=redis://localhost:6379/0
LONG_TERM_MEMORY_BACKEND=postgres
LONG_TERM_POSTGRES_DSN=postgresql+psycopg://postgres:postgres@localhost:5432/multi_agent
LONG_TERM_AUTO_CREATE_TABLE=true
```

If `MEMORY_FALLBACK_TO_INMEMORY=true`, backend initialization failures will safely fall back to in-memory mode.
For production, set `LONG_TERM_AUTO_CREATE_TABLE=false` and manage schema changes via migrations.

## Notes

- This code keeps behavior close to the notebook while using module boundaries.
- `InMemoryStore` and `MemorySaver` are still available for local testing and fallback behavior.
- For production-like local testing, use Redis checkpoints and PostgreSQL profile storage.
