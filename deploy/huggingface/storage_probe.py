"""Test the reviewer's actual writes on a mounted volume using disposable data."""

import fcntl
import json
import subprocess
import sys
from pathlib import Path

from data_snapshot.structured_data_extraction.model_review import create_session
from data_snapshot.structured_data_extraction.review_state import (
    Draft,
    load_review_state,
    save_review_state,
)
from data_snapshot.structured_data_extraction.spending import record_spending
from data_snapshot.structured_data_reviewer import web, web_workflow


def check_storage(root: Path) -> None:
    session = root / "session"
    ledger = root / "spend.jsonl"
    review = session / "review_feedback.json"
    complete = root / "complete"
    if complete.is_file():
        state = load_review_state(session)
        if state.version != 2 or state.drafts["initial"].comments != "Storage probe":
            raise RuntimeError("Saved review did not survive restart")
        if web_workflow.request_history(ledger, {}) != ("$0.0100", [], ""):
            raise RuntimeError("Saved journal did not survive restart")
        print("Reviewer storage probe read back the saved review and ledger after restart.")
        return

    root.mkdir(parents=True, exist_ok=True)
    create_session(web.PACKAGE / "web_examples/income.png", None, session)
    web_workflow.initialize_ledger(ledger)
    state = save_review_state(session, load_review_state(session))
    for path in (session / ".session.lock", ledger):
        with path.open("r+") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)
            child = subprocess.run(
                [sys.executable, "-c", """
import fcntl
import sys
with open(sys.argv[1], 'r+') as file:
    try:
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit(2)
""", str(path)],
                timeout=8,
                check=False,
            )
            if child.returncode != 2:
                raise RuntimeError(f"The volume did not enforce the lock on {path.name}")

    with review.open() as original:
        state.drafts["initial"] = Draft(comments="Storage probe")
        save_review_state(session, state)
        if json.load(original)["version"] != 1 or load_review_state(session).version != 2:
            raise RuntimeError("The volume did not atomically replace the saved review")

    record_spending(ledger, "probe", "storage probe", "recorded", "0.10", "reserve")
    record_spending(ledger, "probe", "storage probe", "recorded", "0.01", "settle")
    complete.write_text("ready for restart\n")
    print("Reviewer storage probe checked file locks, atomic replacement, and ledger writes.")
