#!/usr/bin/env python3
"""Checks that a pull request has a type:, an area: and a phase: label and a milestone.

Input (stdin): JSON like {"labels": ["type: bug", "area: infra"], "milestone": "Phase 1"}.
The Policy workflow builds it from the GitHub API at run time, because the event
payload of `opened` can still be empty when `gh pr create` adds the labels a second later.
Exit code: 0 when all is present, 1 when something is missing, 2 when the input is invalid.
"""
import json
import sys

PREFIXES = ("type: ", "area: ", "phase: ")


def missing(labels, milestone) -> list[str]:
    """Return one message per missing item. An empty list means the PR passes."""
    names = [name for name in (labels or []) if isinstance(name, str)]
    errors = [
        f"Missing a label that starts with: {prefix}"
        for prefix in PREFIXES
        if not any(name.startswith(prefix) for name in names)
    ]
    if not isinstance(milestone, str) or not milestone.strip():
        errors.append("Missing milestone")
    return errors


def main() -> int:
    try:
        data = json.load(sys.stdin)
        labels, milestone = data["labels"], data.get("milestone")
    except (ValueError, KeyError, TypeError) as error:
        print("Could not read the GitHub API response, expected JSON with 'labels' and 'milestone'.")
        print(f"Detail: {error!r}")
        return 2
    errors = missing(labels, milestone)
    for error in errors:
        print(error)
    if errors:
        print("Copy the labels and the milestone from the issue the PR closes.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
