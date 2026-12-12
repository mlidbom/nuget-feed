"""NuGet's version order, and the version restore resolves a dependency's range to."""
from dataclasses import dataclass
import re


def version_order(version):
    """A sort key that orders versions as NuGet does: by number, a prerelease before its release, and prerelease
    labels by their dot-separated parts, numbers numerically and before text. Build metadata doesn't count."""
    numbers, _, prerelease = version.lower().split("+")[0].partition("-")
    parts = [int(number) for number in numbers.split(".")]
    parts.extend([0] * (4 - len(parts)))
    if not prerelease:
        return tuple(parts), 1, ()
    labels = tuple((0, int(label), "") if label.isdigit() else (1, 0, label) for label in prerelease.split("."))
    return tuple(parts), 0, labels


@dataclass(frozen=True)
class VersionRange:
    """A dependency's range of versions, as a package's nuspec or the feed's catalog states it."""
    minimum: str | None
    includes_minimum: bool
    maximum: str | None
    includes_maximum: bool

    @classmethod
    def parse(cls, text):
        """Read NuGet's range notation: `1.0` (at least 1.0), `[1.0]`, `[1.0, )`, `(1.0, 2.0]`, `(, 2.0)` and the
        like. No range at all means any version."""
        text = (text or "").strip()
        if not text:
            return cls(None, False, None, False)
        if text[0] not in "[(":
            return cls(text, True, None, False)
        match = re.fullmatch(r"([\[(])\s*([^,\s\])]*)\s*(?:(,)\s*([^\s\])]*)\s*)?([\])])", text)
        if not match:
            raise ValueError(f"Not a NuGet version range: {text}")
        opening, minimum, comma, maximum, closing = match.groups()
        if not comma:
            return cls(minimum, True, minimum, True)
        return cls(minimum or None, opening == "[", maximum or None, closing == "]")

    def __str__(self):
        if self.minimum is not None and self.minimum == self.maximum:
            return f"[{self.minimum}]"
        return (f"{'[' if self.includes_minimum else '('}{self.minimum or ''},"
                f" {self.maximum or ''}{']' if self.includes_maximum else ')'}")

    def includes(self, version):
        order = version_order(version)
        if self.minimum is not None:
            minimum = version_order(self.minimum)
            if order < minimum or order == minimum and not self.includes_minimum:
                return False
        if self.maximum is not None:
            maximum = version_order(self.maximum)
            if order > maximum or order == maximum and not self.includes_maximum:
                return False
        return True

    def resolved_from(self, versions):
        """The version restore takes from these: the lowest one in the range, as NuGet resolves a dependency.
        None when none is."""
        return min((version for version in versions if self.includes(version)), key=version_order, default=None)

    @property
    def named_version(self):
        """The version the range names for restore to take: its minimum, when the range includes it."""
        return self.minimum if self.includes_minimum else None
