"""Start the reviewer with the Space's private volume and public-facing hostname."""

import os
from pathlib import Path

import uvicorn

from data_snapshot.structured_data_reviewer.web import create_app


def main() -> None:
    data = Path("/data")
    mountinfo = Path("/proc/self/mountinfo").read_text().splitlines()
    if not any(line.split()[4] == str(data) for line in mountinfo):
        raise RuntimeError(
            "Attach the private reviewer volume at /data before starting."
        )

    if os.getenv("REVIEWER_STORAGE_PROBE") == "1":
        from storage_probe import check_storage

        check_storage(data / "storage-probe")

    hosts = ["127.0.0.1", "localhost"]
    if host := os.getenv("HF_SPACE_HOST"):
        hosts.append(host)
    uvicorn.run(
        create_app(
            data / "sessions",
            data / "openrouter_spend.jsonl",
            allowed_hosts=tuple(hosts),
            embedded_https=bool(host),
        ),
        host="0.0.0.0",
        port=7860,
    )


if __name__ == "__main__":
    main()
