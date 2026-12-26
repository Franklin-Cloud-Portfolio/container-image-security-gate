# Container image security gate

This offline prototype checks a SHA-256 image digest and a supplied registry timestamp. An image published April 1 becomes eligible April 9 at midnight UTC, after seven complete days. The CLI prints the digest on success and exits with code 2 on rejection.

Run in PowerShell with Python 3.11 or newer.

    py -3 -m unittest -v
    py -3 gate.py ("sha256:" + ("a" * 64)) "2025-04-01T12:00:00Z"

## Public GHCR check

Use Python 3.11+ and a GitHub CLI login with package read access. In PowerShell, from the repository root, run the tests and then check a public organization-owned image.

    python -m unittest -v
    $previous = $env:GH_TOKEN
    try {
        $env:GH_TOKEN = gh auth token
        if ($LASTEXITCODE -ne 0) { throw "Check gh auth status" }
        python ghcr.py ghcr.io/astral-sh/uv:latest
        if ($LASTEXITCODE -ne 0) { throw "Image not approved" }
    } finally {
        $env:GH_TOKEN = $previous
    }

If authentication lacks package access, check gh auth status and request read:packages via gh auth refresh -h github.com -s read:packages if appropriate. Never paste tokens into chat or commit them.

The CLI resolves the public tag via GHCR and matches the digest against up to 5,000 GitHub package versions. The seven-day rule uses the matching version's created_at. Missing metadata or an ineligible image stops the check. Use only the printed digest reference for downstream builds. Age alone does not guarantee image safety.

This version supports ghcr.io/organization/package:tag only. GitHub Actions runs offline tests. Build enforcement and Dockerfile parsing are separate steps.

## Offline Dockerfile inventory

    python discover.py examples/Dockerfile

Prints literal FROM and external COPY --from= references once, in first-use order.
Prior stage aliases, numeric COPY stage references and FROM scratch are skipped.
The sample is for parsing only. No registry requests or Docker daemon are needed.

This is a limited inventory helper, not a build authorization check. It assumes
standard Dockerfile syntax and no named build contexts. Variables in image names,
parser directives, heredocs, ONBUILD and RUN mounts are unsupported. It does
not validate Dockerfile syntax, inspect inherited instructions, verify image age
or rewrite tags. Do not use its exit status alone to approve a build.

## Registry checks (Python 3.11+)

    python registry.py examples/Dockerfile
    python registry.py examples/Dockerfile.ghcr

The first demo intentionally exits 2 because python:3.12-slim uses Docker Hub.
The second needs GH_TOKEN as described above. It prints a pinned reference
only if the GHCR age check passes. A recent release may be blocked.

Edit registries.toml or pass --policy PATH. Quote exact lowercase hosts,
including any port. Unknown hosts default to deny. Docker Hub shorthand
uses docker.io. The sample blocks Docker Hub because its age lookup is
not implemented. The quarantine action supports only ghcr.io with an
explicit organization, package and tag. The allow action trusts every
repository on the host and skips age checks, leaving tags mutable.
Use only a reviewed policy from a trusted source.

This command checks references found by the limited inventory helper above.
It does not rewrite Dockerfiles or enforce which digest a subsequent build
pulls. Scratch-only files produce no output. A zero exit code alone is
insufficient to authorize arbitrary Dockerfiles.
