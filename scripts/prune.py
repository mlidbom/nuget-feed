"""Delete each version nuget.org has listed for a week. Fail on each version nuget.org doesn't list and serve
a day after it entered this feed, naming it."""
import argparse
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from packages import Package
from update_pages import change_snapshot, delete_versions
from wait_for_listing import get_json, resource

NUGET_ORG = "https://api.nuget.org/v3/index.json"
# nuget.org's CDN edges can serve a stale version list for a while. A week leaves every edge time to refresh.
LISTED_LONG_ENOUGH = timedelta(days=7)
# Releases reach nuget.org within an hour or so. A version still missing a day later needs a person.
TIME_TO_REACH_NUGET_ORG = timedelta(days=1)


def feed_versions(pages):
    """Each version the feed serves, with the time Sleet added it."""
    for versions_file in sorted((pages / "flatcontainer").glob("*/index.json")):
        package_id = versions_file.parent.name
        for version in json.loads(versions_file.read_text())["versions"]:
            registration = json.loads((pages / "registration" / package_id / f"{version}.json").read_text())
            yield Package(package_id, version), datetime.fromisoformat(registration["published"])


def with_retries(fetch):
    for attempt in range(3):
        try:
            return fetch()
        except HTTPError as error:
            if error.code != 429 and error.code < 500 or attempt == 2:
                raise
        except (URLError, TimeoutError):
            if attempt == 2:
                raise
        time.sleep(30)


class NugetOrg:
    def __init__(self):
        index = with_retries(lambda: get_json(NUGET_ORG))
        self.content = resource(index, "PackageBaseAddress/3.0.0")
        self.registrations = resource(index, "RegistrationsBaseUrl/3.6.0")

    def listing(self, package):
        """When nuget.org published the version if it lists it and serves its nupkg, else why not."""
        try:
            registration = with_retries(lambda: get_json(f"{self.registrations}/{package.id}/{package.version}.json"))
            if not registration["listed"]:
                return None, "unlisted on nuget.org"
            versions = with_retries(lambda: get_json(f"{self.content}/{package.id}/index.json"))["versions"]
            if package.version not in [version.lower() for version in versions]:
                return None, "missing from nuget.org's version list"
            with_retries(lambda: urlopen(Request(f"{self.content}/{package.content_path}", method="HEAD"),
                                         timeout=15).close())
        except HTTPError as error:
            if error.code != 404:
                raise
            return None, f"not found on nuget.org: {error.url}"
        return datetime.fromisoformat(registration["published"]), None


def report(lines):
    print("\n".join(lines), flush=True)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(summary).open("a") as output:
            print("\n".join(lines), file=output)


def prune(feed, dry_run):
    now = datetime.now(timezone.utc)
    nuget_org = NugetOrg()
    expired, kept, missing = [], [], []
    for package, added in feed_versions(feed):
        name = f"{package.id} {package.version}"
        published, problem = nuget_org.listing(package)
        if published is None:
            line = f"- {name}, in this feed since {added:%Y-%m-%d %H:%M} UTC: {problem}"
            (missing if now - added >= TIME_TO_REACH_NUGET_ORG else kept).append(line)
        elif now - published >= LISTED_LONG_ENOUGH:
            expired.append(package)
        else:
            kept.append(f"- {name}: listed on nuget.org since {published:%Y-%m-%d %H:%M} UTC")

    verb = "Would delete" if dry_run else "Deleting"
    report([f"{verb} {len(expired)} version(s) nuget.org has listed for {LISTED_LONG_ENOUGH.days} days or more:",
            *[f"- {package.id} {package.version}" for package in expired],
            f"Keeping {len(kept)} version(s):", *kept])
    if expired and not dry_run:
        change_snapshot(feed, lambda pages: delete_versions(pages, expired), "Delete packages")
    if missing:
        report([f"nuget.org doesn't list and serve {len(missing)} version(s) a day after they entered this feed."
                " Find out why, then publish them to nuget.org or delete them from this feed:", *missing])
        sys.exit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("feed", type=Path, help="A checkout of the feed's gh-pages branch with push access")
    parser.add_argument("--dry-run", action="store_true", help="Report without deleting")
    args = parser.parse_args()
    prune(args.feed.resolve(), args.dry_run)
