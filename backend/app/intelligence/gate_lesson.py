"""Deterministic presentation of explicitly structured Boolean gate lessons."""
from dataclasses import dataclass
import re
from itertools import product

GATES = ("and", "or", "nand", "nor", "xor", "xnor", "not")
SPOKEN_NAMES = {"xor": "exclusive OR", "xnor": "exclusive NOR", "and": "AND", "or": "OR",
                "nand": "NAND", "nor": "NOR", "not": "NOT"}
SPOKEN_RULES = {
    "xor": "Think of it as a difference detector. Matching bits give zero; different bits give one.",
    "xnor": "Think of it as a match detector. Matching bits give one; different bits give zero.",
    "and": "The output turns on only when both inputs are one.",
    "or": "The output turns on when at least one input is one.",
    "nand": "The output is zero only when both inputs are one.",
    "nor": "The output is one only when both inputs are zero.",
    "not": "The output is always the opposite of the input.",
}


def normalized(text):
    return " ".join(text.casefold().split()).replace("’", "'")


def gate_value(gate, a, b=0):
    if gate == "not":
        return 1 - a
    return int({"and": a and b, "or": a or b, "nand": not (a and b),
                "nor": not (a or b), "xor": a != b, "xnor": a == b}[gate])


def expected_rows(gate):
    if gate == "not":
        return [(a, gate_value(gate, a)) for a in (0, 1)]
    return [(a, b, gate_value(gate, a, b)) for a, b in product((0, 1), repeat=2)]


@dataclass(frozen=True)
class MarkdownTable:
    headers: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]
    first_line: int
    end_line: int


def markdown_tables(text):
    """Recognize bounded pipe tables with a real Markdown separator."""
    lines = text.splitlines()
    def cells(line):
        return tuple(c.strip() for c in line.strip().strip("|").split("|"))
    found, i = [], 0
    while i + 1 < len(lines):
        header, separator = lines[i].strip(), lines[i+1].strip()
        if not (header.startswith("|") and header.endswith("|") and separator.startswith("|")
                and separator.endswith("|") and all(re.fullmatch(r":?-{3,}:?", c) for c in cells(separator))):
            i += 1
            continue
        heads = cells(header)
        if not 1 <= len(heads) <= 12 or len(cells(separator)) != len(heads):
            raise ValueError("Unsupported Markdown table columns.")
        start, i, rows = i, i+2, []
        while i < len(lines) and lines[i].strip().startswith("|"):
            line = lines[i].strip()
            row = cells(line)
            if not line.endswith("|") or len(row) != len(heads) or len(rows) >= 100:
                raise ValueError("Malformed or oversized Markdown table.")
            rows.append(row)
            i += 1
        if not rows:
            raise ValueError("Markdown table has no data rows.")
        found.append(MarkdownTable(heads, tuple(rows), start, i))
    return found


def objective_checklist(blocks):
    candidates = [b for b in blocks if b.kind != "code"
                  and re.search(r"(?im)^\s*#{1,6}\s+learning objectives\s*$", b.text)]
    if not candidates:
        return None, []
    if len(candidates) != 1:
        raise ValueError("Multiple learning objective checklists need review.")
    block = candidates[0]
    lines = [line.strip() for line in block.text.splitlines() if line.strip()]
    if not lines or not re.fullmatch(r"#{1,6}\s+learning objectives", lines[0], re.I):
        raise ValueError("Unsupported learning objective checklist.")
    items = []
    for line in lines[1:]:
        m = re.fullmatch(r"(?:([0-9]+)[.)]|[-*])\s+(.+)", line)
        if not m or (m[1] and int(m[1]) != len(items) + 1):
            raise ValueError("Learning objectives must be a complete ordered list.")
        items.append(m[2])
    if not 1 <= len(items) <= 20:
        raise ValueError("Unsupported learning objective count.")
    return block, items


@dataclass(frozen=True)
class GateLesson:
    gate: str
    objectives: dict[int, str]
    table_start: int
    metadata_start: int
    rows: tuple[tuple[int, ...], ...]


def role_for(text):
    s = normalized(text).rstrip(".!")
    patterns = {
        "definition": r"(?:define|describe the definition of) (?:the )?(?:(?:and|or|nand|nor|xor|xnor|not) )?gate",
        "expression": r"(?:explain|describe) (?:its|the) boolean (?:expression|equation|formula)",
        "table": r"(?:explain|describe) (?:every|each) row of (?:the|its) truth table",
        "behavior": r"(?:demonstrate|explain|describe) how (?:input changes|changing inputs|inputs) affect(?:s)? (?:the|its) output",
        "application": r"(?:explain|describe) (?:one|a|an) (?:practical )?(?:application|example|use case)",
    }
    for role, pattern in patterns.items():
        if re.fullmatch(pattern, s):
            return role
    return None


def gate_lesson(blocks):
    """Return a fully mapped lesson, or None for layouts outside this subset."""
    metadata, items = objective_checklist(blocks)
    if metadata is None:
        return None
    names = {m.group(1).lower() for b in blocks if b != metadata and b.kind != "code" for m in re.finditer(
        r"(?i)\b(AND|OR|NAND|NOR|XOR|XNOR|NOT)\s*(?:\(Exclusive OR\)\s*)?gate\b", b.text)}
    if len(names) != 1:
        return None
    gate = names.pop()
    for block in blocks:
        if block != metadata and block.kind != "code":
            relation_rule(block.text, gate)
    tables = [(b, t) for b in blocks if b != metadata and b.kind != "code" for t in markdown_tables(b.text)
              if tuple(x.upper() for x in t.headers) in (("A", "B", "Y"), ("A", "Y"))]
    if len(tables) != 1:
        return None
    table_block, table = tables[0]
    headers = tuple(x.upper() for x in table.headers)
    if headers != (("A", "Y") if gate == "not" else ("A", "B", "Y")):
        raise ValueError("Gate table inputs do not match the gate.")
    try:
        rows = tuple(tuple(int(x) for x in row) for row in table.rows)
    except ValueError:
        raise ValueError("Gate table must contain binary values.") from None
    if any(x not in (0, 1) for row in rows for x in row) or sorted(rows) != expected_rows(gate):
        raise ValueError("The gate truth table conflicts with its Boolean behavior.")
    def unique(pattern):
        matches = [b for b in blocks if b != metadata and b.kind != "code" and re.search(pattern, b.text, re.I | re.M)]
        return matches[0] if len(matches) == 1 else None
    sections = {
        "definition": unique(r"\b(?:AND|OR|NAND|NOR|XOR|XNOR|NOT)\s*(?:\(Exclusive OR\)\s*)?gate\s+(?:is|outputs|produces|returns|has|takes)\b"),
        "expression": unique(r"^\s*Y\s*="),
        "table": table_block,
        "behavior": unique(r"^\s*#{1,6}\s+(?:Working Explanation|Input Changes|Gate Behavior)\b"),
        "application": unique(r"^\s*#{1,6}\s+(?:Example|Application|Practical Application)\b"),
    }
    mapping = {}
    for item in items:
        role = role_for(item)
        named = re.search(r"(?i)\b(AND|OR|NAND|NOR|XOR|XNOR|NOT)\s+gate\b", item)
        if named and named[1].lower() != gate:
            raise ValueError("A learning objective names a different gate.")
        target = sections.get(role)
        if not target or target.start in mapping:
            return None
        mapping[target.start] = item
    if len(mapping) != len(items):
        return None
    # Source order must agree with the explicitly requested teaching order.
    if list(mapping) != sorted(mapping):
        return None
    return GateLesson(gate, mapping, table_block.start, metadata.start, tuple(sorted(rows)))


def verify_expression(text, gate):
    """Evaluate a bounded sum of products with A/B and postfix complement."""
    matches = re.findall(r"(?im)^\s*Y\s*=\s*([^\r\n]+)", text)
    if not matches:
        return
    for expression in matches:
        parts = expression.upper().split("=")
        if len(parts) > 2:
            raise ValueError("Unsupported Boolean expression.")
        if len(parts) == 2 and re.sub(r"\s+", "", parts[0]) != (
            "NOTA" if gate == "not" else "A" + gate.upper() + "B"
        ):
            raise ValueError("Boolean expression names a different gate.")
        rhs = parts[-1].strip()
        compact_rhs = re.sub(r"\s+", "", rhs)
        if compact_rhs == ("NOTA" if gate == "not" else "A" + gate.upper() + "B"):
            continue
        rhs = re.sub(r"[\s·*]", "", rhs)
        terms = rhs.split("+")
        if not 1 <= len(terms) <= 4:
            raise ValueError("Unsupported Boolean expression.")
        parsed = []
        for term in terms:
            literals = re.findall(r"[AB]'?", term)
            if not literals or "".join(literals) != term or len(literals) > 2:
                raise ValueError("Unsupported Boolean expression.")
            parsed.append(literals)
        for row in expected_rows(gate):
            values = {"A": row[0], "B": row[1] if gate != "not" else 0}
            actual = int(any(all((1-values[x[0]]) if x.endswith("'") else values[x] for x in term)
                             for term in parsed))
            if actual != row[-1]:
                raise ValueError("Boolean expression conflicts with the gate.")


def verify_working(text, gate, require_all=False):
    pattern = r"(?im)^\s*when\s+A\b[^\r\n]*"
    rows = []
    for line in re.findall(pattern, text):
        m = re.fullmatch(r"(?i)\s*when\s+A\s*=\s*([01])(?:\s+and\s+B\s*=\s*([01]))?,\s*(?:the\s+)?output\s+is\s+([01])[.!]?\s*", line)
        if not m:
            raise ValueError("Unsupported gate working example.")
        a, b, y = m.groups()
        if (gate == "not") != (b is None) or gate_value(gate, int(a), int(b or 0)) != int(y):
            raise ValueError("Working example conflicts with the gate.")
        rows.append((int(a), int(y)) if b is None else (int(a), int(b), int(y)))
    if require_all and sorted(rows) != expected_rows(gate):
        raise ValueError("The working explanation must cover every gate input combination.")


def instructions_supported(text, lesson):
    if not text.strip():
        return True
    if not lesson:
        return False
    count = len(lesson.objectives)
    number = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}.get(count, str(count))
    allowed = {
        "create a complete educational explanation video.",
        f"explain all {number} learning objectives in order.",
        "use a truth table and an appropriate visual demonstration of the gate's behavior.",
        "make the narration clear and avoid unnecessary animation.",
        "use a truth table.",
    }
    clauses = re.findall(r"[^.!?]+[.!?]", normalized(text))
    return bool(clauses) and "".join(clauses).replace(" ", "") == normalized(text).replace(" ", "") and all(
        clause.strip() in allowed for clause in clauses)


def present_table(table):
    return " ".join(f"{', '.join(f'{h}: {v}' for h, v in zip(table.headers, row))}." for row in table.rows)


def clean_heading(text):
    return re.sub(r"(?m)^\s{0,3}#{1,6}\s+", "", text).strip()


def teaching_body(text):
    generic = {"concept", "boolean expression", "truth table", "working explanation",
               "input changes", "gate behavior", "example", "application", "practical application"}
    lines = []
    for line in text.splitlines():
        heading = re.fullmatch(r"\s*#{1,6}\s+(.+?)\s*", line)
        if heading and heading[1].casefold() in generic:
            continue
        if line.strip():
            lines.append(clean_heading(line))
    return " ".join(lines)


def spoken_expression(text, gate):
    expression = re.search(r"(?im)^\s*Y\s*=\s*([^\r\n]+)", text)
    if not expression:
        return text
    parts = expression[1].split("=")
    rhs = re.sub(r"[\s·*]", "", parts[-1]).upper()
    if rhs == ("NOTA" if gate == "not" else "A" + gate.upper() + "B"):
        return "Y is the inverse of A." if gate == "not" else f"Y equals A {SPOKEN_NAMES[gate]} B."
    words = []
    for term in rhs.split("+"):
        literals = re.findall(r"[AB]'?", term)
        if not literals or "".join(literals) != term:
            return f"The expression describes the {gate.upper()} output."
        words.append(" and ".join(f"{x[0]} is {'zero' if x.endswith(chr(39)) else 'one'}" for x in literals))
    prefix = f"Y equals A {SPOKEN_NAMES[gate]} B. " if len(parts) > 1 and gate != "not" else ""
    if "'" in rhs:
        prefix += "An apostrophe means NOT. "
    if "+" in rhs:
        prefix += "The plus sign means OR. "
    return prefix + "Y is one when " + ", or when ".join(words) + "."


def spoken_rows(lesson):
    """Narrate verified rows using the same input phrases as the visual scheduler."""
    bits = ("zero", "one")
    lines = ["Read this truth table from inputs to output."]
    for row in lesson.rows:
        inputs = f"A is {bits[row[0]]}"
        if len(row) == 3:
            inputs += f" and B is {bits[row[1]]}"
        lines.append(f"When {inputs}, Y is {bits[row[-1]]}.")
    return " ".join(lines)


def relation_rule(text, gate):
    """Recognize explicit equal/different output pairs for comparator gates."""
    if gate not in ("xor", "xnor"):
        return False
    pattern = (r"(?i)(?:the\s+)?output\s+is\s+(high|low)(?:\s*\(([01])\))?\s+when\s+"
               r"(?:the\s+two|the|both)\s+inputs\s+are\s+(equal|different)\s*[.!]")
    matches = list(re.finditer(pattern, text))
    if not matches:
        return False
    for match in matches:
        level, bit, relation = match.groups()
        value = int(level.casefold() == "high")
        if bit is not None and int(bit) != value:
            raise ValueError("Gate output level conflicts with its bit value.")
        if any(row[-1] != value for row in expected_rows(gate)
               if (row[0] == row[1]) == (relation.casefold() == "equal")):
            raise ValueError("Gate input relationship conflicts with its Boolean behavior.")
    return True


def inferred_gate(blocks):
    """Recognize a single named gate without requiring an objective checklist."""
    names = {m[1].lower() for block in blocks if block.kind != "code"
             for m in re.finditer(r"(?i)\b(AND|OR|NAND|NOR|XOR|XNOR|NOT)\s+gate\b", block.text)}
    return next(iter(names)) if len(names) == 1 else None


def gate_expression_lines(text):
    """Do not reinterpret unrelated equations in mixed lessons as Boolean rules."""
    return [m[0] for m in re.finditer(r"(?im)^[ \t]*Y[ \t]*=[^\r\n]+", text)
            if re.search(r"(?i)[AB]", m[0].split("=", 1)[1])
            and not re.search(r"(?i)\b[xyz]\b|\d", m[0].split("=", 1)[1])]


def gate_table_order(table, gate):
    headers = tuple(h.strip().upper() for h in table.headers)
    if headers != (("A", "Y") if gate == "not" else ("A", "B", "Y")):
        return None
    canonical = expected_rows(gate)
    try:
        rows = [tuple(int(v) for v in row) for row in table.rows]
        order = [canonical.index(row) for row in rows]
    except (ValueError, TypeError):
        raise ValueError("Truth table conflicts with the gate.") from None
    if len(set(order)) != len(order):
        raise ValueError("Truth table repeats an input combination.")
    return order


def verify_gate_tables(blocks, gate):
    for block in blocks:
        if block.kind != "code":
            for table in markdown_tables(block.text):
                gate_table_order(table, gate)


def explicit_relation(text, gate):
    """Check a narrow natural language relation; other wording remains unverified."""
    both = re.compile(r"(?i)\b(?:is|outputs?|returns?|produces?|gives?)\s+(?:a\s+)?"
                      r"(0|1|zero|one|high|low)\s+(?:only\s+)?(?:when|if)\s+"
                      r"(both\s+inputs?\s+are|at\s+least\s+one\s+input\s+is)\s+"
                      r"(0|1|zero|one|high|low)\b")
    if gate != "not":
        matches = list(both.finditer(text))
        for m in matches:
            bit = int(m[1].lower() in ("1", "one", "high"))
            state = int(m[3].lower() in ("1", "one", "high"))
            condition = (lambda row: row[0] == row[1] == state) if m[2].lower().startswith("both") else (
                lambda row: state in row[:2])
            if any(row[-1] != bit for row in expected_rows(gate) if condition(row)):
                raise ValueError("Gate input relationship conflicts with its Boolean behavior.")
        if matches:
            return True
    pattern = (r"(?i)\b(?:outputs?|returns?|produces?|gives?)\s+(?:a\s+)?"
               r"(0|1|zero|one|high|low)\s+(?:only\s+)?(?:when|if)\s+"
               r"(?:the\s+)?(?:two\s+)?inputs?\s+(?:are\s+)?"
               r"(equal|same|different|match|differ)\b")
    found = list(re.finditer(pattern, text))
    if gate not in ("xor", "xnor"):
        return False
    for m in found:
        bit = int(m[1].lower() in ("1", "one", "high"))
        equal = m[2].lower() in ("equal", "same", "match")
        if any(row[-1] != bit for row in expected_rows(gate) if (row[0] == row[1]) == equal):
            raise ValueError("Gate input relationship conflicts with its Boolean behavior.")
    return bool(found)


def inferred_presentation(block, gate):
    """Use checked gate visuals only for explicitly recognizable source structures."""
    if block.kind == "code" or not gate:
        return None
    text = clean_heading(block.text)
    rows = expected_rows(gate)
    if relation_rule(text, gate) or explicit_relation(text, gate):
        return text, text, {"mode": "cycle", "gate": gate}
    if lines := gate_expression_lines(text):
        verify_expression("\n".join(lines), gate)
        spoken = text
        for line in lines:
            spoken = spoken.replace(line, spoken_expression(line, gate))
        return text, spoken, {"mode": "cycle", "gate": gate}
    matches = list(re.finditer(r"(?i)when\s+A\s*=\s*([01])(?:\s+and\s+B\s*=\s*([01]))?,\s*(?:the\s+)?output\s+is\s+([01])[.!]?", text))
    if matches:
        verify_working(block.text, gate)
        indices, script = [], text
        for m in matches:
            a, b, y = m.groups()
            row = (int(a), int(b), int(y)) if b is not None else (int(a), int(y))
            indices.append(rows.index(row))
            bits = ("zero", "one")
            spoken = f"When A is {bits[int(a)]}"
            if b is not None:
                spoken += f" and B is {bits[int(b)]}"
            script = script.replace(m[0], spoken + f", Y is {bits[int(y)]}.")
        return text, script, ({"mode": "row", "gate": gate, "row": indices[0]} if len(indices) == 1
                              else {"mode": "sequence", "gate": gate, "order": indices})
    if re.fullmatch(rf"(?i)\s*#{{1,6}}\s+{gate}\s+gate(?:\s*[—–:-].*)?\s*", block.text):
        row = next(i for i, r in enumerate(rows) if r[-1] == 1)
        return text, f"Let's look at the {gate.upper()} gate.", {"mode": "row", "gate": gate, "row": row}
    return None


def presentation(block, lesson=None, gate=None):
    """Return display text, narration and an optional validated visual instruction."""
    if block.kind == "code":
        return block.text, block.text, None
    text = clean_heading(block.text)
    tables = markdown_tables(block.text)
    if len(tables) > 1:
        raise ValueError("Only one table per scene is supported.")
    if tables:
        table = tables[0]
        if lesson and block.start == lesson.table_start:
            script = spoken_rows(lesson)
            lines = block.text.splitlines()
            before = teaching_body("\n".join(lines[:table.first_line]))
            after = teaching_body("\n".join(lines[table.end_line:]))
            return " ".join(x for x in (before, "Truth table", after) if x), " ".join(
                x for x in (before, script, after) if x), {"mode": "cycle", "gate": lesson.gate}
        if gate and (order := gate_table_order(table, gate)) is not None:
            from types import SimpleNamespace
            lines = block.text.splitlines()
            before = teaching_body("\n".join(lines[:table.first_line]))
            after = teaching_body("\n".join(lines[table.end_line:]))
            rows = expected_rows(gate)
            script = spoken_rows(SimpleNamespace(rows=[rows[i] for i in order]))
            return " ".join(x for x in (before, "Truth table", after) if x), " ".join(
                x for x in (before, script, after) if x), {"mode": "sequence", "gate": gate, "order": order}
        lines = block.text.splitlines()
        before = clean_heading("\n".join(lines[:table.first_line]))
        after = clean_heading("\n".join(lines[table.end_line:]))
        script = " ".join(x for x in (before, present_table(table), after) if x)
        return " ".join(x for x in (before, "Data table", after) if x), script, {
            "mode": "table", "headers": list(table.headers), "rows": [list(r) for r in table.rows]}
    if not lesson and gate:
        inferred = inferred_presentation(block, gate)
        if inferred:
            return inferred
    if lesson:
        text = teaching_body(block.text) or text
        if re.fullmatch(rf"(?i)\s*#{{1,6}}\s+{lesson.gate}\s+gate(?:\s*[—–:-].*)?\s*", block.text):
            row = next(i for i, values in enumerate(lesson.rows) if values[-1] == 1)
            return text, f"Let's look at the {lesson.gate.upper()} gate.", {
                "mode": "row", "gate": lesson.gate, "row": row}
        if relation_rule(text, lesson.gate):
            return text, text, {"mode": "cycle", "gate": lesson.gate}
        if re.search(r"(?im)^\s*Y\s*=", text):
            spoken = re.sub(r"(?im)^[ \t]*Y[ \t]*=[^\r\n]+",
                            lambda m: spoken_expression(m[0], lesson.gate), block.text)
            return text, teaching_body(spoken), {"mode": "cycle", "gate": lesson.gate}
        matches = list(re.finditer(r"(?i)when\s+A\s*=\s*([01])(?:\s+and\s+B\s*=\s*([01]))?,\s*(?:the\s+)?output\s+is\s+([01])[.!]?", text))
        if matches:
            names = ("zero", "one")
            script, indices = teaching_body(block.text), []
            for m in matches:
                a, b, y = m.groups()
                row = (int(a), int(b), int(y)) if b is not None else (int(a), int(y))
                indices.append(lesson.rows.index(row))
                sentence = f"When A is {names[int(a)]}"
                if b is not None:
                    sentence += f" and B is {names[int(b)]}"
                sentence += f", Y is {names[int(y)]}."
                script = script.replace(m[0], sentence)
            spec = ({"mode": "row", "gate": lesson.gate, "row": indices[0]} if len(indices) == 1 else
                    {"mode": "sequence", "gate": lesson.gate, "order": indices})
            return text, script, spec
        if lesson.gate in ("xor", "xnor") and re.search(r"(?i)\b(?:inequality|equality) detector\b", text):
            different = "inequality detector" in text.casefold()
            if (different and lesson.gate != "xor") or (not different and lesson.gate != "xnor"):
                raise ValueError("The detector example conflicts with the gate.")
            equal_output = 0 if different else 1
            different_output = 1 - equal_output
            example = (f"Compare zero with zero. The bits are equal, so Y is {('zero', 'one')[equal_output]}. "
                       f"Compare zero with one. The bits differ, so Y is {('zero', 'one')[different_output]}.")
            return (text + "\nCompare 0 with 0; then 0 with 1.",
                    teaching_body(block.text) + " " + example, {"mode": "compare", "gate": lesson.gate})
        if role_for(lesson.objectives.get(block.start, "")) == "application":
            index, row = next((i, r) for i, r in enumerate(lesson.rows) if r[-1] == 1)
            inputs = " and ".join(f"{name} is {('zero', 'one')[bit]}" for name, bit in zip(("A", "B"), row[:-1]))
            return text, teaching_body(block.text) + f" For example, {inputs}, so Y is one.", {
                "mode": "row", "gate": lesson.gate, "row": index}
        if role_for(lesson.objectives.get(block.start, "")) == "definition":
            return text, teaching_body(block.text) + " " + SPOKEN_RULES[lesson.gate], {
                "mode": "cycle", "gate": lesson.gate}
        return text, teaching_body(block.text), None
    return text, text, None
