from dataclasses import dataclass
from pathlib import Path
import re
from xml.etree import ElementTree
from zipfile import ZipFile


@dataclass(frozen=True)
class Package:
    id: str
    version: str
    archive: Path | None = None

    @property
    def content_path(self):
        return f"{self.id}/{self.version}/{self.id}.{self.version}.nupkg"

    @classmethod
    def read(cls, archive):
        with ZipFile(archive) as package:
            nuspec, = [name for name in package.namelist()
                       if "/" not in name and name.endswith(".nuspec")]
            metadata = ElementTree.fromstring(package.read(nuspec)).find("{*}metadata")
        package_id = metadata.findtext("{*}id").lower()
        version = metadata.findtext("{*}version").lower().split("+")[0]
        if not re.fullmatch(r"[a-z0-9_.-]+", package_id):
            raise ValueError(f"Invalid NuGet package ID in {archive}")
        numbers, separator, prerelease = version.partition("-")
        if not re.fullmatch(r"\d+(\.\d+){0,3}", numbers) or (
                separator and not re.fullmatch(r"[a-z0-9.-]+", prerelease)):
            raise ValueError(f"Invalid NuGet version in {archive}")
        parts = [int(n) for n in numbers.split(".")]
        parts.extend([0] * (3 - len(parts)))
        if len(parts) == 4 and parts[-1] == 0:
            parts.pop()
        normalized = ".".join(map(str, parts)) + separator + prerelease
        return cls(package_id, normalized, archive.resolve())


def read_packages(directory):
    packages = [Package.read(path) for path in sorted(Path(directory).glob("*.nupkg"))
                if not path.name.endswith(".symbols.nupkg")]
    if not packages:
        raise ValueError(f"No .nupkg files at the root of {directory}")
    return packages
