"""Check a public, organization-owned GHCR image before use."""
import argparse
import json
import os
import re
from datetime import datetime, timezone
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from gate import check, Quarantined
from approvals import waived


def fetch(url, token=None, manifest=False):
    headers = {"User-Agent": "portfolio-image-gate"}
    if manifest:
        headers["Accept"] = ", ".join([
            "application/vnd.oci.image.index.v1+json",
            "application/vnd.oci.image.manifest.v1+json",
            "application/vnd.docker.distribution.manifest.list.v2+json",
            "application/vnd.docker.distribution.manifest.v2+json",
        ])
    request = Request(url, headers=headers)
    if token:
        request.add_unredirected_header("Authorization", f"Bearer {token}")
    try:
        response = urlopen(request, timeout=15)
    except HTTPError as exc:
        packages = url.startswith("https://api.github.com/")
        stage = "GitHub Packages versions" if packages else (
            "GHCR manifest" if manifest else "GHCR anonymous pull token")
        detail = ""
        if exc.headers.get("X-RateLimit-Remaining") == "0" or exc.code == 429:
            detail = " (rate limit reached, retry later)"
        elif packages and exc.code == 403:
            scopes = exc.headers.get("X-OAuth-Scopes")
            if scopes is not None and not {"read:packages", "write:packages"}.intersection(
                    part.strip() for part in scopes.split(",")):
                detail = " (token lacks read:packages)"
            else:
                detail = " (check package access and token permissions)"
        elif packages and exc.code == 401:
            detail = " (check GitHub authentication)"
        exc.close()
        raise ValueError(f"{stage}: HTTP {exc.code}{detail}") from None
    with response:
        if manifest:
            return response.headers.get("Docker-Content-Digest", "")
        return json.load(response)


def resolve(image):
    match = re.fullmatch(
        r"ghcr\.io/([a-z0-9][a-z0-9-]*)/([a-z0-9][a-z0-9._-]*):([\w][\w.-]{0,127})",
        image, re.ASCII)
    if not match:
        raise ValueError("Expected ghcr.io/organization/package:tag")
    owner, package, tag = match.groups()
    repo = owner + "/" + package
    access = fetch(f"https://ghcr.io/token?service=ghcr.io&scope=repository:{repo}:pull")
    digest = fetch(f"https://ghcr.io/v2/{repo}/manifests/{tag}", access["token"], True)
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
        raise ValueError("Missing or invalid digest")
    return owner, package, digest


def published_at(owner, package, digest, token):
    if not token:
        raise ValueError("Set GH_TOKEN with read:packages permission")
    base = f"https://api.github.com/orgs/{owner}/packages/container/{package}/versions"
    for page in range(1, 51):
        versions = fetch(f"{base}?per_page=100&page={page}", token)
        if not isinstance(versions, list):
            raise ValueError("Unexpected package response")
        for version in versions:
            if version["name"] == digest:
                return datetime.fromisoformat(version["created_at"])
        if len(versions) < 100:
            break
    raise ValueError("Digest publication date unavailable")


def verify(image, token, approvals=None):
    owner, package, digest = resolve(image)
    published = published_at(owner, package, digest, token)
    now = datetime.now(timezone.utc)
    try:
        check(digest, published, now)
    except Quarantined:
        if published > now or not waived(approvals or {}, f"ghcr.io/{owner}/{package}", digest, now):
            raise
    return f"ghcr.io/{owner}/{package}@{digest}"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image")
    args = parser.parse_args()
    try:
        print(verify(args.image, os.getenv("GH_TOKEN")))
    except (ValueError, OSError, KeyError, TypeError, OverflowError) as exc:
        parser.error(str(exc))
