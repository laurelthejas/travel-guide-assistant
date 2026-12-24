"""
run_browser_agent.py - runs the ReAct browser agent from the command line. See BROWSER_AGENT.md.

The model server and the app must be running (start_demo.bat). Then:
  .venv\\Scripts\\python.exe run_browser_agent.py --list               the practice tasks
  .venv\\Scripts\\python.exe run_browser_agent.py --task 1 --show      do task 1 in a visible browser window
  .venv\\Scripts\\python.exe run_browser_agent.py --tab RAG --question "..."   ask any other question
  .venv\\Scripts\\python.exe run_browser_agent.py --evaluate           every task, 3 times, in every mode (takes long)

The app's Browser Agent tab starts this script with --json and reads one JSON line per turn.
"""
import argparse
import csv
import json
import sys

import config
from browser_agent import agent
from rag import llm

SEEDS = (0, 1, 2)      # each seed shuffles the list of actions in a different way
COLUMNS = ["mode", "task", "seed", "completed", "correct", "end", "tab", "asked", "answer", "turns", "seconds", "blocked"]


def load_tasks():
    return json.loads(config.BROWSER_TASKS.read_text(encoding="utf-8"))


def run_one(task, mode, seed, show, as_json):
    """Do one task and print every turn."""
    folder = config.AGENT_RUNS_DIR / "latest"
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("turn_*.png"):            # screenshots of the run before
        old.unlink()
    for event in agent.run(task, mode, seed, show=show, shots=folder):
        if as_json:
            print(json.dumps(event, ensure_ascii=False), flush=True)
        elif "end" in event:
            print(f"\n{'Task completed' if event['completed'] else 'Task not completed'} "
                  f"after {event['turns']} turns and {event['seconds']} s.\nAnswer on the page: {event['answer']}")
        else:
            print(f"\nTurn {event['turn']}\n  Observation: {event['page']}")
            if event["thought"]:
                print(f"  Thought:     {event['thought']}")
            print(f"  Action:      {event['action']}   (chosen from {len(event['options'])})")
            if event["note"]:
                print(f"  Note:        {event['note']}")


def evaluate(modes):
    """Every task with every seed. One results file per mode, written as the runs finish."""
    config.AGENT_RUNS_DIR.mkdir(parents=True, exist_ok=True)
    for mode in modes:
        rows = []
        with open(config.AGENT_RUNS_DIR / f"evaluation_{mode}.csv", "w", newline="", encoding="utf-8") as f:
            table = csv.DictWriter(f, COLUMNS, extrasaction="ignore")
            table.writeheader()
            for seed in SEEDS:
                for task in load_tasks():
                    try:
                        *_, end = agent.run(task, mode, seed)
                    except Exception as err:         # a crash counts as a failed run, and the evaluation goes on
                        end = {"end": f"error: {err}"[:200], "completed": False, "correct": False}
                    rows.append({**end, "mode": mode, "task": task["id"], "seed": seed})
                    table.writerow(rows[-1])
                    f.flush()
                    print(f"{mode}: task {task['id']}, seed {seed}: "
                          f"{'completed' if end['completed'] else 'not completed'} ({end['end']})", flush=True)
        done = [r for r in rows if r["completed"]]
        print(f"== {mode}: {len(done)} of {len(rows)} tasks completed, "
              f"{sum(r['correct'] for r in rows)} with the right answer", flush=True)


def main():
    parser = argparse.ArgumentParser(description="The ReAct browser agent of the Travel Guide Assistant")
    parser.add_argument("--list", action="store_true", help="show the tasks")
    parser.add_argument("--task", type=int, default=1, help="task number (see --list)")
    parser.add_argument("--question", help="ask this question instead of doing a task from the list")
    parser.add_argument("--tab", choices=["RAG", "Agentic RAG"], default="RAG", help="the tab for --question")
    parser.add_argument("--mode", choices=list(agent.MODES), help="react (default), act or random")
    parser.add_argument("--seed", type=int, default=0, help="shuffles the list of actions")
    parser.add_argument("--show", action="store_true", help="open a visible browser window")
    parser.add_argument("--json", action="store_true", help="print one JSON line per turn")
    parser.add_argument("--evaluate", action="store_true", help="run every task in every mode, or in the one given by --mode")
    args = parser.parse_args()

    tasks = {t["id"]: t for t in load_tasks()}
    if args.list:
        for t in tasks.values():
            print(f"{t['id']:>2}  On the {t['tab']} tab, ask: {t['question']}")
        return
    try:
        if not llm.server_is_up():
            raise RuntimeError("The model server is not running. Start it with start_llm_server.bat.")
        if args.question is None and args.task not in tasks:
            raise RuntimeError(f"There is no task {args.task}. See --list.")
        if args.evaluate:
            evaluate([args.mode] if args.mode else list(agent.MODES))
        else:
            own = {"tab": args.tab, "question": " ".join((args.question or "").split())}
            if args.question is not None and not own["question"]:
                raise RuntimeError("The question is empty.")
            run_one(own if args.question else tasks[args.task], args.mode or "react", args.seed, args.show, args.json)
    except RuntimeError as err:                      # expected problems: a short message, not a traceback
        print(json.dumps({"error": str(err)}) if args.json else f"Error: {err}", flush=True)
        sys.exit(1)
    except Exception as err:                         # anything else: in --json runs the app's tab still shows why
        if not args.json:
            raise
        print(json.dumps({"error": f"{type(err).__name__}: {err}"}), flush=True)
        sys.exit(1)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")         # answers can contain characters the Windows console page lacks
    main()
