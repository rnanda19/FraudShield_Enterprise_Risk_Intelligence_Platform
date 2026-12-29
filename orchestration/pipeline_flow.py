"""Orchestrate the FraudShield pipeline with Prefect: the 13 notebooks from model build to executive reports.

Each notebook runs as a Prefect task (logs, run history, timings) in dependency order: 01 builds the champion,
02-09 validate, monitor, stress-test, tier and govern it, 10-13 produce the dashboards and reports from those saved
results. Notebooks run one at a time on purpose - each already uses the machine's cores up to its own WARP cap.
Executed copies go to orchestration/runs/<timestamp>/; the notebooks in the repository are never modified.

    pip install prefect nbclient ipykernel
    python orchestration/pipeline_flow.py --plan            # show the order, run nothing
    python orchestration/pipeline_flow.py --from 10         # rebuild only the reports
    python orchestration/pipeline_flow.py --only 03         # one notebook (e.g. the drift monitor)
    python orchestration/pipeline_flow.py --serve-monitoring  # drift monitor (notebook 03) on the 1st of each month
    prefect server start  (optional)                        # dashboard of runs at http://127.0.0.1:4200

Set FRAUDSHIELD_DATA to the path of creditcard.csv if it is not in data/raw/.
"""

from __future__ import annotations

import argparse
import datetime
import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("PREFECT_SERVER_ANALYTICS_ENABLED", "false")  # no usage data leaves the institution
NB_DIR = ROOT / "notebooks"
GROUPS = {
    "01": "build",
    **{f"{i:02d}": "validate" for i in range(2, 10)},
    **{f"{i:02d}": "report" for i in range(10, 14)},
}


def plan() -> list[tuple[str, Path, str]]:
    """(step id, notebook, group) in dependency order: 01 -> 02..09 -> 10..13."""
    steps = []
    for sid in sorted(GROUPS):
        matches = sorted(NB_DIR.glob(f"{sid}_*.ipynb"))
        steps.append((sid, matches[0] if matches else NB_DIR / f"{sid}_missing.ipynb", GROUPS[sid]))
    return steps


def select(steps, start: str | None, only: str | None):
    if only:
        steps = [s for s in steps if s[0] == only or s[2] == only]
    if start:
        ids = [s[0] for s in steps]
        if start not in ids:
            raise SystemExit(f"--from {start}: not a step id ({', '.join(ids)})")
        steps = steps[ids.index(start) :]
    if not steps:
        raise SystemExit("nothing to run")
    return steps


def run_notebook(nb_path: str, out_dir: str, kernel: str, timeout_s: int) -> dict:
    """Execute one notebook with its own folder as the working directory; save the executed copy."""
    import nbformat
    from nbclient import NotebookClient

    p = Path(nb_path)
    os.environ.setdefault("FRAUDSHIELD_ROOT", str(ROOT))  # notebooks write to this repository's reports/
    nb = nbformat.read(p, as_version=4)
    t0 = time.perf_counter()
    client = NotebookClient(
        nb, timeout=timeout_s, kernel_name=kernel, resources={"metadata": {"path": str(p.parent)}}
    )
    try:
        client.execute()
    finally:
        out = Path(out_dir) / p.name
        out.parent.mkdir(parents=True, exist_ok=True)
        nbformat.write(nb, out)
    return {"notebook": p.name, "seconds": round(time.perf_counter() - t0, 1), "executed_copy": str(out)}


MONITORING_CRON = "0 7 1 * *"  # 07:00 on the 1st of every month (machine's local time)


def as_params(steps) -> list[list[str]]:
    """JSON-safe flow parameters (a scheduled run stores them on the Prefect server)."""
    return [[sid, str(nb), group] for sid, nb, group in steps]


def build_flow():
    from prefect import flow, get_run_logger, task

    nb_task = task(run_notebook, name="run-notebook", retries=0, log_prints=True)

    @flow(name="fraudshield-pipeline", log_prints=True)
    def pipeline(steps: list, kernel: str = "python3", timeout_s: int = 7200) -> list:
        log = get_run_logger()
        run_dir = ROOT / "orchestration" / "runs" / datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        results = []
        for sid, nb, group in steps:
            log.info(f"{sid} ({group}) -> {Path(nb).name}")
            res = nb_task.with_options(name=f"{sid}")(str(nb), str(run_dir), kernel, timeout_s)
            results.append(res)
        log.info(f"{len(results)} notebooks run; executed copies in {run_dir}")
        return results

    return pipeline


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--plan", action="store_true", help="print the run order and exit")
    ap.add_argument("--from", dest="start", help="notebook number to resume from, e.g. 10")
    ap.add_argument("--only", help="one notebook (e.g. 03) or one group (build, validate, report)")
    ap.add_argument("--kernel", default=os.environ.get("FRAUDSHIELD_KERNEL", "python3"))
    ap.add_argument("--timeout", type=int, default=7200, help="seconds per notebook")
    ap.add_argument(
        "--serve-monitoring", action="store_true", help="schedule the drift monitor (notebook 03)"
    )
    ap.add_argument(
        "--cron", default=MONITORING_CRON, help=f"schedule for --serve-monitoring (default {MONITORING_CRON})"
    )
    args = ap.parse_args()
    steps = select(plan(), args.start, args.only)
    missing = [str(s[1].relative_to(ROOT)) for s in steps if not s[1].exists()]
    if missing:
        raise SystemExit("missing notebooks: " + ", ".join(missing))
    if args.plan:
        for i, (sid, nb, group) in enumerate(steps, 1):
            print(f"{i:2d}. {sid:<12} {group:<7} {nb.relative_to(ROOT)}")
        return
    if args.serve_monitoring:
        # long-running: keeps this process up and starts notebook 03 on schedule; each run appends one entry to
        # reports/nb3_results/drift_history.jsonl, building the months of monitoring evidence the roadmap needs
        build_flow().serve(
            name="fraudshield-monthly-drift-monitor",
            cron=args.cron,
            parameters={"steps": as_params(select(plan(), None, "03")), "kernel": args.kernel},
            tags=["fraudshield", "monitoring"],
        )
        return
    build_flow()(as_params(steps), kernel=args.kernel, timeout_s=args.timeout)


if __name__ == "__main__":
    main()
