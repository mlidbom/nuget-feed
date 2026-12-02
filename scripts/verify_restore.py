"""Verify that a NuGet consumer can download every published nupkg byte for byte."""
import argparse
from datetime import datetime, timezone
from filecmp import cmp
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as xml

from packages import read_packages


def verify_restore(index, packages):
    with TemporaryDirectory() as temp:
        directory = Path(temp)
        project = xml.Element("Project", Sdk="Microsoft.NET.Sdk")
        properties = xml.SubElement(project, "PropertyGroup")
        xml.SubElement(properties, "TargetFramework").text = "net10.0"
        xml.SubElement(properties, "NuGetAudit").text = "false"
        items = xml.SubElement(project, "ItemGroup")
        for package in packages:
            xml.SubElement(items, "PackageDownload", Include=package.id, Version=f"[{package.version}]")
        xml.ElementTree(project).write(directory / "Consumer.csproj", encoding="utf-8")

        config = xml.Element("configuration")
        sources = xml.SubElement(config, "packageSources")
        xml.SubElement(sources, "clear")
        xml.SubElement(sources, "add", key="shared", value=index)
        xml.ElementTree(config).write(directory / "NuGet.Config", encoding="utf-8")

        subprocess.run(["dotnet", "restore", "Consumer.csproj", "--configfile", "NuGet.Config",
                        "--packages", "packages", "--no-http-cache"], cwd=directory, check=True)
        for package in packages:
            if not cmp(package.archive, directory / "packages" / package.content_path, shallow=False):
                raise ValueError(f"Restored bytes differ for {package.id} {package.version}")

    observed = datetime.now(timezone.utc).isoformat(timespec="seconds")
    message = f"Restored and verified {len(packages)} package(s) from {index} with an empty cache at {observed}."
    print(message)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(summary).open("a") as output:
            print(message, file=output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index")
    parser.add_argument("packages")
    args = parser.parse_args()
    verify_restore(args.index, read_packages(args.packages))
