"""Wait for every version to become restorable. On nuget.org also require a listed registration."""
import argparse
from datetime import datetime, timezone
import gzip
import json
import os
from pathlib import Path
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from packages import read_packages


def get_json(url):
    with urlopen(url, timeout=15) as response:
        if response.headers.get("Content-Encoding") == "gzip":
            return json.loads(gzip.decompress(response.read()))
        return json.load(response)


def resource(index, kind):
    return next(item["@id"].rstrip("/") for item in index["resources"] if item["@type"] == kind)


def all_listed(index_url, packages, require_registration):
    index = get_json(index_url)
    content = resource(index, "PackageBaseAddress/3.0.0")
    for package in packages:
        versions = get_json(f"{content}/{package.id}/index.json")["versions"]
        if package.version not in [version.lower() for version in versions]:
            return False
        with urlopen(Request(f"{content}/{package.content_path}", method="HEAD"), timeout=15):
            pass
        if require_registration:
            registrations = resource(index, "RegistrationsBaseUrl/3.6.0")
            if not get_json(f"{registrations}/{package.id}/{package.version}.json")["listed"]:
                return False
    return True


def wait_for_listing(index_url, packages, require_registration):
    deadline = time.monotonic() + 3600
    while time.monotonic() < deadline:
        try:
            if all_listed(index_url, packages, require_registration):
                observed = datetime.now(timezone.utc).isoformat(timespec="seconds")
                message = f"All {len(packages)} package version(s) available from {index_url} at {observed}"
                print(message)
                if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
                    with Path(summary).open("a") as output:
                        print(message, file=output)
                return
        except HTTPError as error:
            if error.code not in (404, 408, 429) and error.code < 500:
                raise
            print(error, flush=True)
        except (URLError, TimeoutError) as error:
            print(error, flush=True)
        time.sleep(15)
    raise TimeoutError(f"Versions still missing at {index_url}. Retry after the service recovers.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index")
    parser.add_argument("packages")
    parser.add_argument("--require-registration", action="store_true")
    args = parser.parse_args()
    wait_for_listing(args.index, read_packages(args.packages), args.require_registration)
