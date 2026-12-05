"""Add a release's packages to the latest feed snapshot, preserving concurrent publishers."""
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


def sleet(pages, command, *args):
    host = (pages / "CNAME").read_text().strip()
    config = pages.parent / "sleet.json"
    config.write_text(json.dumps({"sources": [
        {"name": "pages", "type": "local", "path": str(pages), "baseURI": f"https://{host}/"}
    ]}))
    subprocess.run(["sleet", command, "--config", str(config), "--source", "pages", *args], check=True)


def add_packages(pages, packages):
    additions = []
    for package in packages:
        existing = pages / "flatcontainer" / package.content_path
        if not existing.is_file():
            additions.append(package.archive)
        elif not cmp(package.archive, existing, shallow=False):
            raise ValueError(f"Different bytes already published for {package.id} {package.version}")
    if additions:
        sleet(pages, "push", *additions)


def delete_versions(pages, packages):
    for package in packages:
        if (pages / "flatcontainer" / package.content_path).is_file():
            sleet(pages, "delete", "--id", package.id, "--version", package.version)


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


def try_replace_snapshot(repo, pages, message):
    previous = revision(pages, "HEAD")
    git(pages, "add", "--all")
    tree = git(pages, "write-tree", capture_output=True, text=True).stdout.strip()
    if tree == revision(pages, "HEAD^{tree}"):
        return True
    # A root commit lets Git discard pruned nupkgs. The lease changes only the
    # snapshot we just read, including when another repository publishes meanwhile.
    snapshot = git(pages, "commit-tree", tree, "-m", message, capture_output=True, text=True).stdout.strip()
    result = subprocess.run(["git", "-C", repo, "push", f"--force-with-lease=refs/heads/gh-pages:{previous}",
                             "origin", f"{snapshot}:refs/heads/gh-pages"])
    if result.returncode == 0:
        return True
    remote = git(repo, "ls-remote", "--exit-code", "origin", "refs/heads/gh-pages",
                 capture_output=True, text=True).stdout.split()[0]
    if remote == previous:
        raise RuntimeError("The feed push failed while the remote revision was unchanged")
    return False


def change_snapshot(repo, change, message):
    """Apply change to the latest snapshot and push it, again on a newer snapshot if another update won."""
    for attempt in range(10):
        with latest_pages(repo) as pages:
            change(pages)
            if try_replace_snapshot(repo, pages, message):
                return
        time.sleep(attempt + 1)
    raise RuntimeError("Ten concurrent updates moved gh-pages. Retry this job.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path, help="A checkout of the feed repository with push access")
    parser.add_argument("packages", type=Path, help="The release's nupkgs")
    args = parser.parse_args()
    release = read_packages(args.packages)
    change_snapshot(args.repo.resolve(), lambda pages: add_packages(pages, release), "Publish packages")
