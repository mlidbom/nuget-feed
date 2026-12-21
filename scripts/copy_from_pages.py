"""Add to the feed what GitHub Pages' copy of it gained in the last days. Temporary: for the publishing repositories whose
release job still calls the publish.yml that writes to gh-pages. Delete it, copy-from-pages.yml and the branch gh-pages once
every one of them calls the one that writes to Cloudflare R2."""
import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

# Shorter than the time the pruning keeps every version, so that no version it deleted comes back.
RECENT = timedelta(days=2)


def recently_published(pages):
    now = datetime.now(timezone.utc)
    for registration in (pages / "registration").glob("*/*.json"):
        if registration.name == "index.json":
            continue
        if now - datetime.fromisoformat(json.loads(registration.read_text())["published"]) < RECENT:
            package_id, version = registration.parent.name, registration.stem
            yield pages / "flatcontainer" / package_id / version / f"{package_id}.{version}.nupkg"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pages", type=Path, help="A checkout of gh-pages")
    recent = list(recently_published(parser.parse_args().pages))
    with TemporaryDirectory() as packages:
        for nupkg in recent:
            shutil.copy(nupkg, packages)
        if recent:
            subprocess.run(["sleet", "push", packages, "--source", "feed", "--skip-existing"], check=True)
