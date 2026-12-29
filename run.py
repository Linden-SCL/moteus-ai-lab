"""Start the local lab or run a single offline experiment from the CLI."""
import argparse
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parent
if (root / ".libs").is_dir() and sys.version_info[:2] == (3, 12) and sys.prefix == sys.base_prefix:
    sys.path.insert(0, str(root / ".libs"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--step", action="store_true", help="Run a demo and print JSON only")
    parser.add_argument("--target-deg", type=float, default=10)
    parser.add_argument("--natural-hz", type=float, default=5)
    parser.add_argument("--damping", type=float, default=0.5)
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if args.step:
        from backend.experiments.position_step import StepPlan, run_step
        from backend.storage import RunStore
        try:
            plan = StepPlan(args.target_deg, args.natural_hz, args.damping)
        except ValueError as exc:
            parser.error(str(exc))
        run = run_step(plan)
        RunStore(root / "data" / "lab.sqlite3").save(run)
        print(json.dumps({k: v for k, v in run.items() if k not in ("time_ms", "position_deg")}))
        return

    import uvicorn
    from backend.main import create_app
    uvicorn.run(create_app(), host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
