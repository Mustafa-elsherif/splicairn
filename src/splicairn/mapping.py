"""Read an explicitly typed integer contract. No expression or command evaluation."""

import re


def parameters(rows, topic, fields):
    """Require one whole matching decision with all fields in declared order."""
    matches = [r for r in rows if r["topic"] == topic and r["kind"] == "decision"]
    if len(matches) != 1 or matches[0]["status"] != "current" or not fields:
        return None
    pieces = matches[0]["body"].split("; ")
    if not pieces or pieces[0] != topic or len(pieces) != len(fields) + 1:
        return None
    result = {}
    for piece, (key, (lo, hi)) in zip(pieces[1:], fields.items(), strict=True):
        name, sep, value = piece.partition("=")
        if (
            not sep
            or name != key
            or not re.fullmatch(r"0|[1-9][0-9]{0,8}", value)
            or not lo <= int(value) <= hi
        ):
            return None
        result[name] = int(value)
    return result


def validate_action(proposal, contract):
    """Fail closed. A verifier never supplies a missing action."""
    return (
        bool(contract)
        and isinstance(proposal, dict)
        and all(type(x) is int for x in proposal.values())
        and proposal == contract
    )
