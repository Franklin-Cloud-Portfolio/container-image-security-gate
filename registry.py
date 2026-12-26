"""Apply registry rules to supported Dockerfile references."""
import argparse
import os
import re
import tomllib
from pathlib import Path

from discover import discover
from ghcr import verify
import approvals


def hostname(value):
    host, sep, port = value.partition(":")
    if sep and (not re.fullmatch("[1-9][0-9]{0,4}", port) or int(port) > 65535):
        raise ValueError("Invalid registry port")
    if not (sep or "." in host or host == "localhost"):
        raise ValueError("Use an explicit registry hostname")
    if not all(re.fullmatch("[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", part)
               for part in host.split(".")):
        raise ValueError("Invalid registry hostname")
    return value


def rules(text):
    config = tomllib.loads(text)
    table = config.get("registries")
    if len(config) != 1 or not isinstance(table, dict) or not table:
        raise ValueError("Expected a nonempty [registries] table")
    for name, action in table.items():
        hostname(name)
        if action == "quarantine" and name == "ghcr.io":
            continue
        if action not in ("allow", "deny"):
            raise ValueError(f"Unsupported action for {name}")
    return table


def registry(image):
    first, slash, rest = image.partition("/")
    if slash and (first == "localhost" or "." in first or ":" in first):
        host, path = hostname(first), rest
    else:
        host, path = "docker.io", image
    component = r"[a-z0-9]+(?:[._-][a-z0-9]+)*"
    if not re.fullmatch(rf"{component}(?:/{component})*(?::[\w][\w.-]{{0,127}})?"
                        r"(?:@sha256:[a-f0-9]{64})?", path, re.ASCII):
        raise ValueError(f"Unsupported image reference: {image}")
    return host


def inspect(text, policy, token=None, exceptions=None):
    plan = []
    for image in discover(text):
        host = registry(image)
        action = policy.get(host, "deny")
        if action not in ("allow", "quarantine"):
            raise ValueError(f"Blocked {image} (registry {host})")
        plan.append((action, image))
    # Validate all sources before contacting a registry.
    return [verify(image, token, exceptions) if action == "quarantine" else image
            for action, image in plan]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--policy", type=Path,
                        default=Path(__file__).with_name("registries.toml"))
    parser.add_argument("--exceptions", type=Path, help="Trusted TOML age exceptions")
    args = parser.parse_args()
    try:
        policy = rules(args.policy.read_text(encoding="utf-8-sig"))
        entries = approvals.parse(args.exceptions.read_text(encoding="utf-8-sig")) if args.exceptions else {}
        for result in inspect(args.file.read_text(encoding="utf-8-sig"),
                              policy, os.getenv("GH_TOKEN"), entries):
            print(result)
    except (ValueError, OSError, TypeError, KeyError, OverflowError) as exc:
        parser.error(str(exc))
