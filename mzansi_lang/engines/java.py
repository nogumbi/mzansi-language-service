"""Checks that a suitable Java runtime is available for ctextcore."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from ..domain import JavaNotAvailableError

# The ctextcore README asks for OpenJDK 17 or later.
MIN_JAVA_VERSION = 17

_VERSION_RE = re.compile(r'version "(\d+)(?:\.(\d+))?')


@dataclass(frozen=True, slots=True)
class JavaInfo:
    executable: str
    major_version: int


def find_java_executable(java_home: str | None = None) -> str | None:
    """Mirror ctextcore: prefer $JAVA_HOME/bin/java, else ``java`` on the PATH."""
    java_home = java_home if java_home is not None else os.environ.get("JAVA_HOME")
    if java_home:
        candidate = Path(java_home, "bin", "java")
        if candidate.exists():
            return str(candidate)
    return shutil.which("java")


def parse_java_major_version(version_output: str) -> int | None:
    match = _VERSION_RE.search(version_output)
    if not match:
        return None
    major = int(match.group(1))
    # Java 8 and earlier report themselves as "1.8.0_..."
    if major == 1 and match.group(2):
        major = int(match.group(2))
    return major


def check_java(min_version: int = MIN_JAVA_VERSION, java_home: str | None = None) -> JavaInfo:
    """Return Java details, or raise JavaNotAvailableError with a clear fix."""
    how_to_fix = (
        f"ctextcore needs Java (OpenJDK {min_version} or later). Install it (for example "
        f"'brew install openjdk@{min_version}' or 'apt-get install openjdk-{min_version}-jre-headless'), "
        "make sure 'java' is on your PATH or JAVA_HOME is set, "
        "or start the service with MZANSI_ENGINE=fake."
    )
    executable = find_java_executable(java_home)
    if executable is None:
        raise JavaNotAvailableError(f"Java was not found. {how_to_fix}")
    try:
        completed = subprocess.run(
            [executable, "-version"], capture_output=True, text=True, timeout=30, check=False
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise JavaNotAvailableError(f"Could not run '{executable} -version' ({exc}). {how_to_fix}") from exc

    output = (completed.stderr + completed.stdout).strip()
    major = parse_java_major_version(output)
    if major is None:
        # For example the macOS /usr/bin/java stub when no JDK is installed.
        first_line = output.splitlines()[0] if output else "no output"
        raise JavaNotAvailableError(
            f"'{executable}' did not report a Java version ({first_line}). {how_to_fix}"
        )
    if major < min_version:
        raise JavaNotAvailableError(f"Java {major} found at '{executable}'. {how_to_fix}")
    return JavaInfo(executable=executable, major_version=major)
