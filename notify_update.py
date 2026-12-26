#!/usr/bin/env python3
"""Send a phone push via ntfy when a payload version or checksum changes."""
import json
import os
import subprocess
import sys
import urllib.request


def signature(p):
    return (
        p.get("id"),
        p.get("version"),
        (p.get("checksum") or "").lower(),
    )


def main():
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if not topic:
        print("NTFY_TOPIC secret is not set; skipping push notification")
        return 0
    try:
        old_raw = subprocess.check_output(["git", "show", "HEAD:payloads.json"])
        old = json.loads(old_raw.decode("utf-8"))
    except Exception:
        old = {"payloads": []}
    with open("payloads.json", encoding="utf-8") as f:
        new = json.load(f)
    old_by_id = {p.get("id"): p for p in old.get("payloads", [])}
    changed = [
        p for p in new.get("payloads", [])
        if signature(p) != signature(old_by_id.get(p.get("id"), {}))
    ]
    if not changed:
        print("No payload changes to notify")
        return 0
    names = ["%s %s" % (p.get("name") or p.get("id"), p.get("version")) for p in changed]
    message = "Available now: " + ", ".join(names) + ". Open Payload Manager and refresh to update."
    request = urllib.request.Request(
        "https://ntfy.sh/" + topic,
        data=message.encode("utf-8"),
        headers={
            "Title": "PS5 payload update",
            "Priority": "default",
            "Tags": "video_game",
            "Click": "https://github.com/funniman23/ps5-payload-auto/blob/main/payloads.json",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=25) as response:
        print("ntfy notification sent (HTTP %s): %s" % (response.status, ", ".join(names)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
