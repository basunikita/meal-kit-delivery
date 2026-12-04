"""Reads the team-written sql/queries.sql and splits it into named slots.

A slot starts at a line like ``-- name: q3`` and runs to the next such line.
"""

import re
from pathlib import Path

SLOT_HEADER = re.compile(r"^--\s*name:\s*(\w+)\s*$")
PLACEHOLDER = re.compile(r"%\((\w+)\)s")
# Anything the connector would try to fill in: %( ... ) plus one conversion letter.
ANY_PLACEHOLDER = re.compile(r"%\([^)]*\)[A-Za-z%]?")


class SqlFileError(Exception):
    pass


def _has_statement(block: str) -> bool:
    return any(
        line.strip() and not line.strip().startswith("--")
        for line in block.splitlines()
    )


def parse_slots(text: str) -> dict[str, str]:
    slots: dict[str, list[str]] = {}
    current = None
    for line in text.splitlines():
        header = SLOT_HEADER.match(line.strip())
        if header:
            current = header.group(1)
            if current in slots:
                raise SqlFileError(
                    f"Slot {current} appears more than once in sql/queries.sql"
                )
            slots[current] = []
        elif current is not None:
            slots[current].append(line)

    parsed = {}
    for name, lines in slots.items():
        block = "\n".join(lines).strip()
        parsed[name] = block if _has_statement(block) else ""
    return parsed


def read_slots(path: Path) -> dict[str, str]:
    try:
        # utf-8-sig also accepts the byte-order mark some Windows editors add.
        text = Path(path).read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        raise SqlFileError(f"{path} was not found") from None
    except UnicodeDecodeError:
        raise SqlFileError(
            f"{path} isn't saved as UTF-8. Re-save it with UTF-8 encoding "
            "(smart quotes pasted from a document are a common cause)."
        ) from None
    except OSError as err:
        raise SqlFileError(f"{path} couldn't be read: {err.strerror}") from None
    return parse_slots(text)


def placeholders(sql: str) -> set[str]:
    return set(PLACEHOLDER.findall(sql))


def malformed_placeholders(sql: str) -> list[str]:
    return [
        token for token in ANY_PLACEHOLDER.findall(sql)
        if not PLACEHOLDER.fullmatch(token)
    ]
