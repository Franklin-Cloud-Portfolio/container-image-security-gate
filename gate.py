"""Offline policy check for a trusted registry publication timestamp."""
import argparse
import re
from datetime import datetime, timedelta, timezone


class Quarantined(ValueError):
    """Only the minimum age requirement failed."""


def check(digest, published, now):
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
        raise ValueError("Expected a SHA-256 image digest")
    if published.utcoffset() is None or now.utcoffset() is None:
        raise ValueError("Timestamp must include a UTC offset")
    day = published.astimezone(timezone.utc).date()
    # Exclude the publication day, then wait seven complete UTC days.
    eligible = day + timedelta(days=8)
    if now.astimezone(timezone.utc).date() < eligible:
        raise Quarantined(f"Blocked until {eligible} 00:00 UTC")
    return digest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("digest")
    parser.add_argument("published", help="ISO 8601 with timezone")
    args = parser.parse_args()
    try:
        print(check(args.digest, datetime.fromisoformat(args.published),
                    datetime.now(timezone.utc)))
    except (ValueError, OverflowError) as exc:
        parser.error(str(exc))
