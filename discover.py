"""Offline inventory of literal Dockerfile image references."""
import argparse
from pathlib import Path
import re


def instructions(text):
    pending = ""
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            if re.match(r"#\s*(escape|syntax)\s*=", line, re.I):
                raise ValueError(f"Line {number}: unsupported parser directive")
            continue
        if line.endswith("\\"):
            pending += raw.rstrip()[:-1]
            continue
        line = (pending + raw).strip()
        pending = ""
        if "<<" in line:
            raise ValueError(f"Line {number}: heredocs are unsupported")
        yield number, line.split()
    if pending:
        raise ValueError("Incomplete line continuation")


def discover(text):
    images = {}
    aliases = set()
    count = 0
    for number, words in instructions(text):
        op = words.pop(0).upper()
        error = ValueError(f"Line {number}: unsupported or ambiguous {op}")
        if op == "FROM":
            if words and words[0].lower().startswith("--platform="):
                words.pop(0)
            if len(words) == 3 and words[1].upper() == "AS":
                alias = words[2].lower()
                if not re.fullmatch(r"[a-z][a-z0-9_.-]*", alias) or alias in aliases:
                    raise error
            elif len(words) == 1:
                alias = None
            else:
                raise error
            ref = words[0]
            if ref != "scratch" and ref.lower() not in aliases:
                images[ref] = None
            if alias:
                aliases.add(alias)
            count += 1
        elif op == "COPY":
            ref = None
            for word in words:
                if not word.startswith("--"):
                    break
                if word.lower().startswith("--from"):
                    if ref is not None or not word.startswith("--from="):
                        raise error
                    ref = word[7:]
            if ref is not None:
                if ref.isdecimal():
                    if int(ref) >= count - 1:
                        raise error
                elif ref.lower() not in aliases:
                    images[ref] = None
        elif op == "ONBUILD" or (op == "RUN" and any(
                w.lower().startswith("--mount") for w in words)):
            raise error
    if not count:
        raise ValueError("Missing FROM")
    for image in images:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_./:@-]*", image):
            raise ValueError("Expected literal image names without variables or quotes")
    return list(images)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, nargs="?", default=Path("Dockerfile"))
    args = parser.parse_args()
    try:
        for image in discover(args.file.read_text(encoding="utf-8-sig")):
            print(image)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
