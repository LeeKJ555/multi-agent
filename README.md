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

## Notes

- This code keeps behavior close to the notebook while using module boundaries.
- `InMemoryStore` and `MemorySaver` are in-memory stores for local testing.
- For production, replace with persistent storage backends.
