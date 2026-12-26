"""Parse a trusted exception file and record each age waiver."""
from datetime import date
import json
import re
import sys
import tomllib


def parse(text):
    data = tomllib.loads(text)
    if set(data) != {"exceptions"} or not isinstance(data["exceptions"], list):
        raise ValueError("Expected an array of exceptions")
    result = {}
    fields = {"image", "digest", "reason", "approved_by", "ticket", "expires"}
    for row in data["exceptions"]:
        if not isinstance(row, dict) or set(row) != fields:
            raise ValueError("Invalid exception fields")
        if any(not isinstance(v, str) or not v.strip() or not v.isprintable()
               for v in row.values()):
            raise ValueError("Exception fields require nonempty printable strings")
        if not re.fullmatch(r"ghcr\.io/[a-z0-9][a-z0-9-]*/[a-z0-9][a-z0-9._-]*", row["image"]):
            raise ValueError("Expected an untagged GHCR repository")
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", row["digest"]):
            raise ValueError("Expected a SHA-256 digest")
        expiry = date.fromisoformat(row["expires"])
        if expiry.isoformat() != row["expires"]:
            raise ValueError("Use quoted YYYY-MM-DD dates")
        key = (row["image"], row["digest"])
        if key in result:
            raise ValueError("Duplicate image and digest")
        result[key] = (expiry, row)
    return result


def waived(approvals, image, digest, now):
    entry = approvals.get((image, digest))
    if not entry or now.date() >= entry[0]:
        return False
    print(json.dumps(dict(entry[1], event="quarantine_waived",
                          timestamp=now.isoformat())), file=sys.stderr)
    return True
