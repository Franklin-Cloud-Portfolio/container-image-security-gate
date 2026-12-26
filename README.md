# Container image security gate

[![Policy tests](https://github.com/Franklin-Cloud-Portfolio/container-image-security-gate/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/Franklin-Cloud-Portfolio/container-image-security-gate/actions/workflows/tests.yml)
[Verified GHCR run](https://github.com/Franklin-Cloud-Portfolio/container-image-security-gate/actions/runs/52022864616) · [Operator guide](GUIDE.md) · [Reusable workflow](.github/workflows/image-gate.yml)

A container tag can move between a security check and a build. This GitHub Actions workflow resolves each supported tag to a SHA-256 digest, checks the publication date for that exact digest and returns pinned references for the build to consume.

**Default policy** — Public organization images on GitHub Container Registry (GHCR) must wait seven complete UTC days after publication. Other registries are denied. If any check fails, the workflow withholds the entire output map.

## Architecture

```mermaid
flowchart TD
    A["Caller Dockerfile"] --> B["Discover external images"]
    P["Checker and policy at reviewed commit"] --> B
    B --> C{"Registry permitted?"}
    C -->|No| X["Stop without digest output"]
    C -->|GHCR| D["Resolve tag and look up digest publication time"]
    D -->|Missing or invalid metadata| X
    D -->|Verified| E{"Seven full days elapsed?"}
    E -->|Yes| G["Collect pinned reference"]
    E -->|No| F{"Valid repository and digest exception?"}
    F -->|No| X
    F -->|Yes| H["Log waiver to stderr"]
    H --> G
    G -->|All images passed| I["Return JSON map"]
    I -.-> J["Caller builds using pinned references"]
    classDef blocked fill:#fee2e2,stroke:#b91c1c,color:#7f1d1d
    classDef approved fill:#dcfce7,stroke:#15803d,color:#14532d
    class X blocked
    class I approved
```

The caller supplies the Dockerfile as data. The workflow checks out the verifier and policy separately at a fixed commit. It requests read access to repository contents and packages. The pinned revision has no active exceptions.

## Try it locally

Python 3.11 or newer is sufficient for these offline examples. Run from the repository root.

| Command | Expected result |
| --- | --- |
| `python -m unittest -v` | Runs the offline test suite |
| `python discover.py examples/Dockerfile` | Lists three external images and skips the internal stage alias |
| `python registry.py examples/Dockerfile` | Exits 2 because the Python base image comes from Docker Hub |

For a live check, follow the [authentication instructions](GUIDE.md#public-ghcr-check) or run the manual workflow with GitHub CLI from this repository.

```powershell
gh workflow run image-gate.yml --ref main -f dockerfile=examples/Dockerfile.ghcr
gh run list --workflow=image-gate.yml --limit 3
```

[Run 52022864616](https://github.com/Franklin-Cloud-Portfolio/container-image-security-gate/actions/runs/52022864616) passed the verification step on commit `1ab9271`. The example uses a moving tag, so a later run can legitimately block a newer release. The manual run ends after verification.

## Policy decisions

| Situation | Result |
| --- | --- |
| Published April 1 at any UTC time | Eligible April 9 at 00:00 UTC |
| Image too new | Block unless an unexpired exception matches both repository and digest |
| Tag moves to another digest | Re-evaluate the new digest without carrying over the old waiver |
| Unknown registry, failed lookup or invalid timestamp | Block even when an exception exists |
| All discovered images qualify | Publish the `images` JSON output keyed by original reference |

## Integration boundaries

- **Build handoff.** The caller must use the returned digests. Building the original file with mutable tags loses that guarantee. See the [minimal downstream build](GUIDE.md#reusable-github-actions-gate).
- **Coverage.** The workflow supports 1–50 discovered references in a limited Dockerfile subset. It cannot establish complete coverage for arbitrary Dockerfiles, custom frontends or named contexts. Review the [parser limits](GUIDE.md#offline-dockerfile-inventory).
- **Trust.** Protect the caller workflow, checker revision and exception approvals. Ticket and approver fields are audit metadata. A waiting period provides time for issues to surface but cannot establish image authenticity or detect vulnerabilities.

## Code map

| Component | Responsibility |
| --- | --- |
| [discover.py](discover.py) | Identify literal external image references |
| [registry.py](registry.py) and [registries.toml](registries.toml) | Apply exact registry rules before network requests |
| [ghcr.py](ghcr.py) | Resolve tags and match package version timestamps |
| [gate.py](gate.py) and [approvals.py](approvals.py) | Calculate eligibility and record exceptions |
| [test_workflow.py](test_workflow.py) | Exercise the workflow script using simulated registry responses |
