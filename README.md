# Container image security gate

This offline prototype checks a SHA-256 image digest and a supplied registry timestamp. An image published April 1 becomes eligible April 9 at midnight UTC, after seven complete days. The CLI prints the digest on success and exits with code 2 on rejection.

Run in PowerShell with Python 3.11 or newer.

    py -3 -m unittest -v
    py -3 gate.py ("sha256:" + ("a" * 64)) "2025-04-01T12:00:00Z"

The workflow runs unit tests only. Before enforcing this in a build, resolve the tag and fetch the timestamp from a trusted registry for that digest, then build using the approved digest. User-supplied dates cannot establish provenance.
