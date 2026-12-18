#!/usr/bin/env python3
"""Pull challenges from an rCTF instance into ./challenges/<slug>/ for ctf-agent."""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from urllib.parse import urljoin

import httpx
import yaml


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", name.strip().lower()).strip("-")
    return slug or "challenge"


def main() -> None:
    parser = argparse.ArgumentParser(description="Pull challenges from rCTF.")
    parser.add_argument("--url", required=True, help="Base rCTF URL, e.g. http://34.14.161.157")
    parser.add_argument("--token", required=True, help="rCTF team login token")
    parser.add_argument("--output", default="challenges", help="Output directory")
    args = parser.parse_args()

    base = args.url.rstrip("/")
    out_root = Path(args.output)
    out_root.mkdir(parents=True, exist_ok=True)

    with httpx.Client(timeout=30.0, follow_redirects=True) as client:
        login_resp = client.post(f"{base}/api/v1/auth/login", json={"teamToken": args.token})
        login_resp.raise_for_status()
        login_data = login_resp.json()
        auth_token = login_data.get("data", {}).get("authToken")
        if not auth_token:
            raise SystemExit(f"Login failed: {login_data}")

        headers = {"Authorization": f"Bearer {auth_token}"}
        challs_resp = client.get(f"{base}/api/v1/challs", headers=headers)
        challs_resp.raise_for_status()
        challs_data = challs_resp.json()
        if challs_data.get("kind") != "goodChallenges":
            raise SystemExit(f"Challenges not available: {challs_data}")

        for ch in challs_data.get("data", []):
            slug = slugify(ch.get("name", ch.get("id", "challenge")))
            ch_dir = out_root / slug
            dist_dir = ch_dir / "distfiles"
            dist_dir.mkdir(parents=True, exist_ok=True)

            meta = {
                "name": ch.get("name", slug),
                "category": ch.get("category", ""),
                "value": ch.get("points", 0),
                "description": ch.get("description", ""),
                "tags": [],
                "connection_info": "",
                "hints": [],
                "solves": ch.get("solves", 0),
            }
            (ch_dir / "metadata.yml").write_text(
                yaml.safe_dump(meta, sort_keys=False, allow_unicode=True),
                encoding="utf-8",
            )

            for f in ch.get("files", []):
                file_url = urljoin(f"{base}/", f["url"])
                dest = dist_dir / f["name"]
                if not dest.exists():
                    r = client.get(file_url, headers=headers)
                    r.raise_for_status()
                    dest.write_bytes(r.content)

            print(f"[{meta['category']}] {meta['name']} -> {ch_dir} ({len(ch.get('files', []))} files)")


if __name__ == "__main__":
    main()
