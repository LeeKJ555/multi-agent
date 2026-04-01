import argparse
import asyncio

from multi_agent_app.evals import (
    run_final_response_eval,
    run_single_step_eval,
    run_trajectory_eval,
)


async def main(mode: str):
    if mode == "final":
        result = await run_final_response_eval()
    elif mode == "single":
        result = await run_single_step_eval()
    elif mode == "trajectory":
        result = await run_trajectory_eval()
    else:
        raise ValueError(f"Unsupported mode: {mode}")

    print(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["final", "single", "trajectory"], required=True)
    args = parser.parse_args()

    asyncio.run(main(args.mode))
