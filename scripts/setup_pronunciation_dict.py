"""
One-time setup script: creates a Cartesia pronunciation dictionary for the
medication names in the sample visit note, and prints the resulting
CARTESIA_PRONUNCIATION_DICT_ID for your .env file.

This is the coded version of the "custom pronunciation dictionary" step from Part A
section 3 -- the single highest-leverage fix for the clinicians' complaint that
today's playback voice "doesn't handle medication names cleanly."

Usage (reads CARTESIA_API_KEY from your .env file automatically):
    python scripts/setup_pronunciation_dict.py

Or pass it inline instead of using .env:
    CARTESIA_API_KEY=sk_car_... python scripts/setup_pronunciation_dict.py

Built against the documented REST endpoint (docs.cartesia.ai/api-reference/
pronunciation-dicts/create):

    POST https://api.cartesia.ai/pronunciation-dicts/
    headers: Authorization: Bearer <key>, Cartesia-Version: 2026-03-01
    body: {"name": ..., "items": [{"text": ..., "pronunciation": ...}, ...]}

I have not been able to call this endpoint live in this sandbox (no Cartesia API
key here), so treat the header/body shape as documented-but-unverified -- worth a
quick smoke test with `--dry-run` removed before you rely on it.
"""

import argparse
import json
import os
import sys

import requests
from dotenv import load_dotenv

load_dotenv()  # pulls CARTESIA_API_KEY (and friends) from a local .env file, if present

# Respellings here follow the format shown in Cartesia's own API example
# ("Cartesia" -> "kar-TEE-zhuh") rather than IPA -- simple caps-stressed
# syllables. Worth double-checking against the current Sonic docs before use;
# pronunciation syntax is exactly the kind of thing that drifts between versions.
PRONUNCIATION_ITEMS = [
    {"text": "Lisinopril", "pronunciation": "ly-SIN-oh-pril"},
    {"text": "Metformin", "pronunciation": "met-FOR-min"},
    # Add more from Heidi's actual top-medication list before using this for real --
    # this is a demo-sized dictionary of the two drugs in the sample visit note,
    # not the "real pronunciation dictionary built from Heidi's actual medication
    # list" that Part A's weaknesses note calls out as a hardening item.
]

DICT_NAME = "heidi-visit-debrief-medications-demo"
API_BASE = os.getenv("CARTESIA_API_BASE", "https://api.cartesia.ai")
API_VERSION = os.getenv("CARTESIA_API_VERSION", "2026-03-01")


def create_pronunciation_dict(api_key: str, dry_run: bool = False) -> dict:
    payload = {"name": DICT_NAME, "items": PRONUNCIATION_ITEMS}

    if dry_run:
        print("[dry-run] Would POST to", f"{API_BASE}/pronunciation-dicts/")
        print(json.dumps(payload, indent=2))
        return {"id": "dict_DRYRUN000"}

    resp = requests.post(
        f"{API_BASE}/pronunciation-dicts/",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Cartesia-Version": API_VERSION,
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the request instead of calling the API (no key needed).",
    )
    args = parser.parse_args()

    api_key = os.getenv("CARTESIA_API_KEY")
    if not api_key and not args.dry_run:
        print("Set CARTESIA_API_KEY, or pass --dry-run to just preview the request.", file=sys.stderr)
        sys.exit(1)

    result = create_pronunciation_dict(api_key or "dry-run-key", dry_run=args.dry_run)
    dict_id = result.get("id")
    print(f"\nPronunciation dictionary ready: {dict_id}")
    print("Add this to your .env file:")
    print(f"CARTESIA_PRONUNCIATION_DICT_ID={dict_id}")


if __name__ == "__main__":
    main()
