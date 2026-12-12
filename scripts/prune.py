"""Delete each version the feed no longer needs. Keep every version published in the last week, each package's newest
versions however old, and every version a kept version depends on, transitively, so that whatever is kept restores."""
import argparse
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import time

from packages import Package
from update_pages import change_snapshot, delete_versions, sleet
from versions import VersionRange, version_order

RECENT = timedelta(days=7)
NEWEST_KEPT = 3


@dataclass(frozen=True)
class Dependency:
    id: str
    range: VersionRange


@dataclass(frozen=True)
class FeedVersion:
    package: Package
    published: datetime
    dependencies: tuple[Dependency, ...]

    @property
    def name(self):
        return f"{self.package.id} {self.package.version}"


def feed_versions(pages):
    """Each version the feed serves, with the time Sleet added it and the dependencies its nuspec states, for every
    target framework."""
    for versions_file in sorted((pages / "flatcontainer").glob("*/index.json")):
        package_id = versions_file.parent.name
        for version in json.loads(versions_file.read_text())["versions"]:
            registration = json.loads((pages / "registration" / package_id / f"{version}.json").read_text())
            groups = registration["sleet:catalogEntry"].get("dependencyGroups", [])
            dependencies = {Dependency(dependency["id"].lower(), VersionRange.parse(dependency.get("range")))
                            for group in groups for dependency in group.get("dependencies", [])}
            yield FeedVersion(Package(package_id, version), datetime.fromisoformat(registration["published"]),
                              tuple(sorted(dependencies, key=lambda it: it.id)))


class PruningPlan:
    """Which versions of the feed to keep, and why, and which to delete."""

    def __init__(self, versions, now):
        versions_of = defaultdict(list)
        for version in versions:
            versions_of[version.package.id].append(version)
        self.versions_of = dict(versions_of)
        for package_versions in self.versions_of.values():
            package_versions.sort(key=lambda it: version_order(it.package.version), reverse=True)
        self.why_kept = {}
        self.lacking_named_versions = []
        for package_versions in self.versions_of.values():
            for version in package_versions:
                if now - version.published < RECENT:
                    self.why_kept[version] = f"published in the last {RECENT.days} days"
            for version in package_versions[:NEWEST_KEPT]:
                self.why_kept.setdefault(version, f"among its package's newest {NEWEST_KEPT}")
        self._keep_dependencies()

    def _keep_dependencies(self):
        unvisited = list(self.why_kept)
        while unvisited:
            dependent = unvisited.pop()
            for dependency in dependent.dependencies:
                if dependency.id not in self.versions_of:
                    continue
                resolved = self.resolved(dependency, self.versions_of[dependency.id])
                if resolved is None:
                    self.lacking_named_versions.append(
                        f"- {dependent.name} depends on {dependency.id} {dependency.range}, which no version in this"
                        f" feed satisfies")
                    continue
                named = dependency.range.named_version
                if named is not None and version_order(named) != version_order(resolved.package.version):
                    self.lacking_named_versions.append(
                        f"- {dependent.name} names {dependency.id} {named}, which this feed lacks:"
                        f" restore takes {resolved.package.version}, with warning NU1603")
                if resolved not in self.why_kept:
                    self.why_kept[resolved] = f"a dependency of {dependent.name}"
                    unvisited.append(resolved)

    @staticmethod
    def resolved(dependency, candidates):
        """The version of the dependency that restore takes from these candidates, or None when none is in its
        range."""
        by_version = {it.package.version: it for it in candidates}
        version = dependency.range.resolved_from(by_version)
        return by_version.get(version)

    def kept(self, package_id):
        return [it for it in self.versions_of[package_id] if it in self.why_kept]

    def deleted(self, package_id):
        return [it for it in self.versions_of[package_id] if it not in self.why_kept]

    @property
    def all_deleted(self):
        return [version for package_id in sorted(self.versions_of) for version in self.deleted(package_id)]

    def assert_everything_kept_restores_as_before(self):
        """Fail unless each kept version's dependencies resolve, from what is kept, to the same versions as from the
        whole feed, and each package keeps its newest version."""
        for package_versions in self.versions_of.values():
            if package_versions[0] not in self.why_kept:
                raise RuntimeError(f"The plan deletes {package_versions[0].name}, its package's newest version")
        for dependent in self.why_kept:
            for dependency in dependent.dependencies:
                if dependency.id not in self.versions_of:
                    continue
                before = self.resolved(dependency, self.versions_of[dependency.id])
                after = self.resolved(dependency, self.kept(dependency.id))
                if before != after:
                    raise RuntimeError(f"{dependent.name}: {dependency.id} would resolve to"
                                       f" {after and after.package.version} after pruning,"
                                       f" {before and before.package.version} before")

    def report(self, dry_run):
        deleted = self.all_deleted
        total = sum(len(it) for it in self.versions_of.values())
        verb = "Would delete" if dry_run else "Deleting"
        lines = [f"{verb} {len(deleted)} of the feed's {total} version(s), keeping {total - len(deleted)}.", "",
                 "| Package | In the feed | Kept | Deleted | Newest, kept |", "|---|---:|---:|---:|---|"]
        for package_id in sorted(self.versions_of):
            package_versions = self.versions_of[package_id]
            lines.append(f"| {package_id} | {len(package_versions)} | {len(self.kept(package_id))}"
                         f" | {len(self.deleted(package_id))} | {package_versions[0].package.version} |")
        kept_as_dependencies = [f"- {version.name}: {why}" for version, why in sorted(
            self.why_kept.items(), key=lambda it: (it[0].package.id, version_order(it[0].package.version)))
            if why.startswith("a dependency")]
        lines += ["", f"Kept only as a dependency of a kept version: {len(kept_as_dependencies)}",
                  *kept_as_dependencies]
        if self.lacking_named_versions:
            lines += ["", "Kept versions that name a dependency version this feed lacks:",
                      *sorted(set(self.lacking_named_versions))]
        lines += ["", f"{verb}:", *[f"- {version.name}, published {version.published:%Y-%m-%d %H:%M} UTC"
                                     for version in deleted]]
        print("\n".join(lines), flush=True)
        if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
            with Path(summary).open("a") as output:
                print("\n".join(lines), file=output)


def plan_for(pages, now=None):
    plan = PruningPlan(list(feed_versions(pages)), now or datetime.now(timezone.utc))
    plan.assert_everything_kept_restores_as_before()
    return plan


def delete_what_is_not_kept(pages, plan):
    """Delete the versions the plan doesn't keep from this checkout of the feed, and fail unless Sleet finds the feed
    valid afterwards."""
    started = time.monotonic()
    delete_versions(pages, [version.package for version in plan.all_deleted])
    sleet(pages, "validate")
    print(f"Deleted {len(plan.all_deleted)} version(s) in {time.monotonic() - started:.0f} s. Sleet finds the feed valid.",
          flush=True)


def prune(feed, dry_run, trial, as_of):
    if dry_run:
        plan = plan_for(feed, as_of)
        plan.report(dry_run=True)
        if trial:
            delete_what_is_not_kept(feed, plan)
        return

    def delete_from_latest(pages):
        plan = plan_for(pages)
        plan.report(dry_run=False)
        delete_what_is_not_kept(pages, plan)

    change_snapshot(feed, delete_from_latest, "Delete packages")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("feed", type=Path, help="A checkout of the feed's gh-pages branch with push access")
    parser.add_argument("--dry-run", action="store_true", help="Report without changing the published feed")
    parser.add_argument("--trial", action="store_true",
                        help="With --dry-run: delete from this checkout too, never pushing it, to time the deletions"
                             " and validate what remains")
    parser.add_argument("--as-of", type=datetime.fromisoformat,
                        help="With --dry-run: plan as a run at this UTC time would, such as 2026-12-20")
    args = parser.parse_args()
    if (args.as_of or args.trial) and not args.dry_run:
        parser.error("--as-of and --trial are for dry runs: give --dry-run too")
    prune(args.feed.resolve(), args.dry_run, args.trial, args.as_of and args.as_of.replace(tzinfo=timezone.utc))
