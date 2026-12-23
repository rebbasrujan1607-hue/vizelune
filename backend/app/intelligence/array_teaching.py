"""Source-bound array lessons using the existing checked trace compiler.

Only explicit integer lists and targets in a named linear search are recognized.
No source code is run. Unrecognized material stays on the ordinary path.
"""
import json
import re

from ..veim.operations import Operation, compile_operation
from ..veim.trace import replay

LIST = re.compile(r"\bitems\s*=\s*(\[[\s,\-\d]+\])")
TARGET = re.compile(r"\btarget\s*=\s*(-?\d{1,3})\b")
WORDS = ("zero", "one", "two", "three", "four", "five", "six", "seven")


def search_directions(blocks):
    if not any(re.search(r"(?i)\b(?:linear|sequential) search\b", b.text) for b in blocks):
        return {}
    lists = [m for b in blocks if b.kind != "code" for m in LIST.finditer(b.text)]
    if len(lists) != 1:
        return {}
    try:
        values = json.loads(lists[0][1])
        if not 1 <= len(values) <= 6 or any(type(v) is not int or abs(v) > 999 for v in values):
            return {}
    except (ValueError, TypeError):
        return {}
    result, current, distance = {}, None, 99
    for b in blocks:
        distance += 1
        if b.kind == "code":
            continue
        matches = list(TARGET.finditer(b.text))
        if len(matches) == 1:
            target = int(matches[0][1])
            trace = compile_operation(Operation(kind="linear_search", values=values, target=target))
            found = replay(trace)[-1]["found"]
            if found is not None and re.search(r"(?i)\b(?:no item matches|target (?:was|is) not found|not in the list)\b", b.text):
                raise ValueError("The stated search result conflicts with the checked list and target.")
            result[b.start] = (trace, "walk")
            current, distance = trace, 0
        elif current and distance <= 2 and re.search(r"(?i)\b(?:loop|pseudocode|code)\b", b.text):
            result[b.start] = (current, "code")
        elif current and distance <= 3 and re.search(r"\bO\(n\)", b.text):
            result[b.start] = (current, "cost")
    return result


def search_narration(text, trace, mode):
    """Retain the source explanation and add only facts from the checked trace."""
    text = re.sub(r"(?m)^\s*#{1,6}\s+", "", text).strip()
    text = re.sub(r"(?i)\bfor\s+(?=(?:items|target)\s*=)", "", text)
    text = LIST.sub(lambda m: "the list contains " + ", ".join(map(str, json.loads(m[1]))), text)
    text = TARGET.sub(lambda m: "the target is " + m[1], text)
    if mode == "walk":
        states = replay(trace)
        phrases = []
        for state in states:
            if state["op"] == "compare":
                i = state["indices"][0]
                a, target = state["values"][i], state["target"]
                phrases.append(f"At index {WORDS[i]}, {a} " +
                               (f"matches {target}." if a == target else f"does not match {target}. Move on."))
            elif state["op"] == "found":
                phrases.append(f"Return index {WORDS[state['found']]}.")
        if states[-1]["found"] is None:
            phrases.append("The list is exhausted. Return no result.")
        text += " " + " ".join(phrases)
    return text
