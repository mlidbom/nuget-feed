"""Apply one release to the latest feed snapshot, preserving concurrent publishers."""
import argparse
from contextlib import contextmanager
from filecmp import cmp
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import time

from packages import read_packages


def git(repo, *args, **kwargs):
    return subprocess.run(["git", "-C", repo, *args], check=True, **kwargs)


def revision(repo, ref):
    return git(repo, "rev-parse", ref, capture_output=True, text=True).stdout.strip()


def update_snapshot(directory, packages, operation):
    pages = directory / "pages"
    host = (pages / "CNAME").read_text().strip()
    config = directory / "sleet.json"
    config.write_text(json.dumps({"sources": [
        {"name": "pages", "type": "local", "path": str(pages), "baseURI": f"https://{host}/"}
    ]}))
    sleet = ["sleet", operation if operation == "delete" else "push",
             "--config", str(config), "--source", "pages"]
    additions = []
    for package in packages:
        existing = pages / "flatcontainer" / package.content_path
        if existing.is_file():
            if not cmp(package.archive, existing, shallow=False):
                raise ValueError(f"Different bytes already published for {package.id} {package.version}")
            if operation == "delete":
                subprocess.run([*sleet, "--id", package.id, "--version", package.version], check=True)
        elif operation == "publish":
            additions.append(package.archive)
    if additions:
        subprocess.run([*sleet, *additions], check=True)


@contextmanager
def latest_pages(repo):
    git(repo, "fetch", "--depth=1", "origin", "refs/heads/gh-pages")
    with TemporaryDirectory() as temp:
        pages = Path(temp) / "pages"
        git(repo, "worktree", "add", "--detach", pages, "FETCH_HEAD")
        try:
            yield pages
        finally:
            git(repo, "worktree", "remove", "--force", pages)


def try_replace_snapshot(repo, pages, operation):
    previous = revision(pages, "HEAD")
    git(pages, "add", "--all")
    tree = git(pages, "write-tree", capture_output=True, text=True).stdout.strip()
    if tree == revision(pages, "HEAD^{tree}"):
        return True
    # A root commit lets Git discard pruned nupkgs. The lease changes only the
    # snapshot we just read, including when another repository publishes meanwhile.
    snapshot = git(pages, "commit-tree", tree, "-m", f"{operation.capitalize()} packages",
                   capture_output=True, text=True).stdout.strip()
    result = subprocess.run(["git", "-C", repo, "push", f"--force-with-lease=refs/heads/gh-pages:{previous}",
                             "origin", f"{snapshot}:refs/heads/gh-pages"])
    if result.returncode == 0:
        return True
    remote = git(repo, "ls-remote", "--exit-code", "origin", "refs/heads/gh-pages",
                 capture_output=True, text=True).stdout.split()[0]
    if remote == previous:
        raise RuntimeError("The feed push failed while the remote revision was unchanged")
    return False


def publish_snapshot(repo, packages, operation):
    for attempt in range(10):
        with latest_pages(repo) as pages:
            update_snapshot(pages.parent, packages, operation)
            if try_replace_snapshot(repo, pages, operation):
                return
        time.sleep(attempt + 1)
    raise RuntimeError("Ten concurrent updates moved gh-pages. Retry this job.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["publish", "delete"])
    parser.add_argument("repo", type=Path)
    parser.add_argument("packages", type=Path)
    args = parser.parse_args()
    publish_snapshot(args.repo.resolve(), read_packages(args.packages), args.operation)
