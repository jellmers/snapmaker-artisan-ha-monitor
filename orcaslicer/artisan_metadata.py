"""Read Orca G-code and submit job metadata to the local Home Assistant webhook.
Never modifies the G-code. Failure to send metadata must not abort the upload.
"""
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time
import urllib.request
import uuid

CONFIG_PATH = Path(__file__).resolve().with_name("orca_config.json")
LOG = Path(__file__).resolve().with_name("orca_metadata.log")
TIME_COMMENT = re.compile(rb"^;\s*estimated printing time \(normal mode\)\s*=\s*(.+)$", re.I)
HEADER_TIME = re.compile(rb"^;\s*Estimated Print Time\s*:\s*(\d+)\s*$", re.I)
HEADER_LINES = re.compile(rb"^;\s*Lines\s*:\s*(\d+)\s*$", re.I)


def duration_seconds(value):
    value = value.strip().decode("ascii")
    units = {"d": 86400, "h": 3600, "m": 60, "s": 1}
    matches = re.findall(r"(\d+(?:\.\d+)?)\s*([dhms])", value.lower())
    if not matches or re.sub(r"\d+(?:\.\d+)?\s*[dhms]", "", value.lower()).strip():
        raise ValueError("Unrecognised estimated duration")
    return round(sum(float(n) * units[u] for n, u in matches))


def analyze(path, output_name):
    count = 0
    estimate = None
    declared_lines = None
    declared_time = None
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for line in stream:
            count += 1
            digest.update(line)
            stripped = line.strip()
            match = TIME_COMMENT.match(stripped)
            if match:
                estimate = duration_seconds(match.group(1))
            match = HEADER_TIME.match(stripped)
            if match:
                declared_time = int(match.group(1))
            match = HEADER_LINES.match(stripped)
            if match:
                declared_lines = int(match.group(1))
    # Native Snapmaker header, when present, takes precedence over the physical count.
    total = declared_lines if declared_lines and declared_lines > 0 else count
    if declared_time and declared_time > 0:
        estimate = declared_time
    if not 0 < total < 1000000000 or not estimate or not 0 < estimate <= 31 * 86400:
        raise ValueError("Missing or invalid total line count / estimated duration")
    filename = Path(output_name).name
    if not filename or any(ord(c) < 32 for c in filename):
        raise ValueError("Invalid output filename")
    return {"source": "orca_artisan", "schema": 1, "job_id": uuid.uuid4().hex,
            "captured_epoch": int(time.time()), "filename": filename[:255],
            "total_lines": total, "physical_lines": count,
            "estimated_seconds": estimate, "sha256": digest.hexdigest()}


def log(message):
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as stream:
            stream.write(datetime.datetime.now().isoformat(timespec="seconds") + " | " + message + "\n")
    except Exception:
        pass


def main():
    try:
        # Verified by the diagnostic script on this user's Orca installation.
        # Skip file exports and other host types; configure only in the Artisan preset.
        if os.environ.get("SLIC3R_PP_HOST") != "OctoPrint":
            log("Skipped: not an OctoPrint network upload")
            return 0
        output_name = os.environ.get("SLIC3R_PP_OUTPUT_NAME")
        if not output_name or len(sys.argv) < 2:
            raise ValueError("Orca did not supply an output filename / G-code path")
        info = analyze(Path(sys.argv[-1]), output_name)
        webhook_url = json.loads(CONFIG_PATH.read_text(encoding="utf-8-sig"))["webhook_url"]
        request = urllib.request.Request(webhook_url, data=json.dumps(info).encode("utf-8"),
                                         headers={"Content-Type": "application/json"}, method="POST")
        # Keep LAN requests local even if the Mac has an HTTP proxy configured.
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(request, timeout=3) as response:
            status = response.status
        log(f"Webhook HTTP {status}: {info['filename']} | {info['total_lines']} lines | {info['estimated_seconds']}s | {info['job_id']}")
    except Exception as error:
        # Do not log a webhook URL (it is an authentication secret).
        log(f"Metadata not sent: {type(error).__name__}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
