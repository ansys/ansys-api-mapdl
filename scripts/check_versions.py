"""Check that ``ansys/api/mapdl/VERSION`` follows the versioning rules in README.md.

Usage::

    python scripts/check_versions.py                  # pull requests / pushes
    python scripts/check_versions.py --release v0.7.0  # tag pushes

Rules (see README.md, "Versioning"):

* ``VERSION`` is ``MAJOR.MINOR.PATCH`` or ``MAJOR.MINOR.devN``; ``MAJOR.MINOR``
  is the API version.
* The baseline is the highest final ``vX.Y.Z`` tag lower than ``VERSION``.
* If the proto descriptors (ignoring comments and formatting) differ from the
  baseline, ``MAJOR.MINOR`` must be greater than the baseline's, and a final
  ``VERSION`` must have ``PATCH == 0``.
* If they do not differ, ``MAJOR.MINOR`` must equal the baseline's and
  ``VERSION`` must be final (only ``PATCH`` may change).
* ``buf breaking`` against the baseline must pass (rules in ``buf.yaml``).
* With ``--release TAG``: ``TAG`` must be ``v`` + ``VERSION`` and ``VERSION``
  must be final.

Requires ``git`` and ``buf`` (https://buf.build) on ``PATH``.
"""

import argparse
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
VERSION_FILE = ROOT / "ansys" / "api" / "mapdl" / "VERSION"
PROTO_PATH = "ansys/api/mapdl/v0"

VERSION_RE = re.compile(r"^(\d+)\.(\d+)(?:\.(\d+)|\.dev(\d+))$")
TAG_RE = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")


def parse_version(text):
    """Return ``(major, minor, patch_or_None, is_dev)``."""
    match = VERSION_RE.match(text)
    if not match:
        raise SystemExit(
            "ERROR: VERSION must be 'MAJOR.MINOR.PATCH' or 'MAJOR.MINOR.devN', got %r" % text
        )
    major, minor = int(match.group(1)), int(match.group(2))
    if match.group(3) is not None:
        return major, minor, int(match.group(3)), False
    return major, minor, None, True


def sort_key(major, minor, patch, is_dev):
    # X.Y.devN sorts below X.Y.0
    return (major, minor, -1 if is_dev else patch)


def run(*cmd):
    return subprocess.check_output(cmd, cwd=str(ROOT)).decode()


def final_tags():
    tags = []
    for tag in run("git", "tag", "--list", "v*").split():
        match = TAG_RE.match(tag)
        if match:
            tags.append((tuple(int(g) for g in match.groups()), tag))
    return sorted(tags)


def build_image(buf, source, output):
    subprocess.check_call(
        [buf, "build", source, "--path", PROTO_PATH, "--exclude-source-info", "-o", output],
        cwd=str(ROOT),
    )
    with open(output, "rb") as fid:
        return fid.read()


def protos_changed(buf, tag):
    tmpdir = tempfile.mkdtemp()
    try:
        current = build_image(buf, ".", os.path.join(tmpdir, "current.binpb"))
        baseline = build_image(buf, ".git#tag=%s" % tag, os.path.join(tmpdir, "baseline.binpb"))
    finally:
        shutil.rmtree(tmpdir)
    return current != baseline


def breaking_changes(buf, tag):
    """Run ``buf breaking`` against ``tag``; return its report or ``None`` if compatible."""
    proc = subprocess.run(
        [buf, "breaking", ".", "--against", ".git#tag=%s" % tag],
        cwd=str(ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    if proc.returncode == 0:
        return None
    return proc.stdout.decode().strip()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--release", metavar="TAG", help="Release tag being published")
    parser.add_argument("--buf", default="buf", help="buf executable (default: buf on PATH)")
    args = parser.parse_args(argv)

    version = VERSION_FILE.read_text().strip()
    major, minor, patch, is_dev = parse_version(version)
    print("VERSION      : %s (API %d.%d)" % (version, major, minor))

    errors = []

    if args.release is not None:
        if is_dev:
            errors.append("cannot release a development version (%s)" % version)
        if args.release != "v" + version:
            errors.append("tag %r does not match VERSION %r" % (args.release, version))

    current_key = sort_key(major, minor, patch, is_dev)
    older = [(key, tag) for key, tag in final_tags() if key < current_key]
    if not older:
        print("Baseline     : none (no earlier final vX.Y.Z tag)")
    else:
        (b_major, b_minor, _), baseline = older[-1]
        if shutil.which(args.buf) is None:
            sys.exit("ERROR: 'buf' not found; install it from https://buf.build/docs/installation")
        changed = protos_changed(args.buf, baseline)
        print("Baseline     : %s" % baseline)
        print("Protos changed: %s" % ("yes" if changed else "no"))

        report = breaking_changes(args.buf, baseline)
        if report:
            errors.append(
                "breaking changes against %s are not allowed in v0 (add a new vN package "
                "instead, see README.md):\n%s" % (baseline, report)
            )

        if changed:
            if (major, minor) <= (b_major, b_minor):
                errors.append(
                    "the proto files changed since %s, so the API version must be bumped: "
                    "set VERSION to %d.%d.dev0 (or %d.0.dev0 for a new major), "
                    "matching ansGRPC proto/API_VERSION"
                    % (baseline, b_major, b_minor + 1, b_major + 1)
                )
            elif not is_dev and patch != 0:
                errors.append(
                    "first release of API %d.%d must be %d.%d.0, not %s"
                    % (major, minor, major, minor, version)
                )
        else:
            if (major, minor) != (b_major, b_minor):
                errors.append(
                    "the proto files did not change since %s, so the API version must stay "
                    "%d.%d; only PATCH may change for packaging-only releases"
                    % (baseline, b_major, b_minor)
                )
            elif is_dev:
                errors.append(
                    "development versions (X.Y.devN) are only used while a new API version is "
                    "in progress; use a final %d.%d.PATCH version" % (b_major, b_minor)
                )

    if errors:
        for error in errors:
            print("ERROR: " + error, file=sys.stderr)
        sys.exit(1)
    print("OK")


if __name__ == "__main__":
    main()
