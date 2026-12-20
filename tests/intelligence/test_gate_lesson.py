from uuid import uuid4

import pytest

from backend.app.engines.teaching_visuals import panel, validate_visual
from backend.app.intelligence import plan_intelligence
from backend.app.intelligence.gate_lesson import (expected_rows, gate_lesson, instructions_supported,
    markdown_tables, presentation, verify_expression, verify_working)
from backend.app.intelligence.models import IntelligenceInput
from backend.app.intelligence.parsing import blocks
from backend.app.engines.media import subtitle_cues


LESSON = """# XOR Gate

An XOR (Exclusive OR) gate is a two-input logic gate.

## Boolean Expression
Y = A XOR B = A'B + AB'

## Truth Table
| A | B | Y |
|---|---|---|
| 0 | 0 | 0 |
| 0 | 1 | 1 |
| 1 | 0 | 1 |
| 1 | 1 | 0 |

## Working Explanation
When A = 0 and B = 0, the output is 0.
When A = 0 and B = 1, the output is 1.
When A = 1 and B = 0, the output is 1.
When A = 1 and B = 1, the output is 0.

## Example
An inequality detector outputs one when the bits differ.

## Learning Objectives
1. Define the XOR gate.
2. Explain its Boolean expression.
3. Explain every row of the truth table.
4. Demonstrate how input changes affect the output.
5. Explain one practical application."""
INSTRUCTIONS = ("Create a complete educational explanation video. Explain all five learning objectives in order. "
                "Use a truth table and an appropriate visual demonstration of the gate's behavior. "
                "Make the narration clear and avoid unnecessary animation.")


def test_metadata_and_visuals_are_mapped_without_narrating_checklist():
    source = blocks(LESSON, "src_primary", 240)
    lesson = gate_lesson(source)
    assert lesson.gate == "xor" and len(lesson.objectives) == 5
    assert instructions_supported(INSTRUCTIONS, lesson)
    plan = plan_intelligence(IntelligenceInput(job_id=uuid4(), explanation=LESSON, instructions=INSTRUCTIONS),
                             block_chars=240)
    assert plan.review_passed and plan.decision.feasibility == "feasible"
    assert all("Learning Objectives" not in c.description for c in plan.decision.bundle.concepts)
    table = next(b for b in source if b.start == lesson.table_start)
    display, voice, spec = presentation(table, lesson)
    assert "|" not in display + voice and spec == {"mode": "cycle", "gate": "xor"}
    assert "truth table" in voice
    assert all(row in lesson.rows for row in expected_rows("xor"))
    for block in source:
        if block.start != lesson.metadata_start:
            _, narration, _ = presentation(block, lesson)
            assert "|" not in narration and "##" not in narration


@pytest.mark.parametrize("bad", [
    LESSON.replace("| 1 | 1 | 0 |", "| 1 | 1 | 1 |"),
    LESSON.replace("A'B + AB'", "AB + A'B'"),
    LESSON.replace("When A = 1 and B = 1, the output is 0.", "When A = 1 and B = 1, the output is 1."),
    LESSON.replace("When A = 1 and B = 1, the output is 0.", ""),
])
def test_conflicting_gate_evidence_blocks_planning(bad):
    plan = plan_intelligence(IntelligenceInput(job_id=uuid4(), explanation=bad, instructions=INSTRUCTIONS),
                             block_chars=240)
    assert not plan.review_passed and plan.findings


def test_unknown_instructions_and_unmapped_objectives_still_block():
    lesson = gate_lesson(blocks(LESSON, "src_primary", 240))
    assert not instructions_supported(INSTRUCTIONS + " Simulate a physical circuit.", lesson)
    altered = LESSON.replace("5. Explain one practical application.", "5. Design a transistor circuit.")
    plan = plan_intelligence(IntelligenceInput(job_id=uuid4(), explanation=altered), block_chars=240)
    assert not plan.review_passed
    plan = plan_intelligence(IntelligenceInput(job_id=uuid4(), explanation=LESSON,
        instructions=INSTRUCTIONS + " Simulate a physical circuit."), block_chars=240)
    assert not plan.review_passed or plan.decision.feasibility != "feasible"


def test_and_gate_uses_same_mapping_and_visuals():
    lesson_text = """# AND Gate

An AND gate is a two-input logic gate.

## Boolean Expression
Y = AB

## Truth Table
| A | B | Y |
|---|---|---|
| 0 | 0 | 0 |
| 0 | 1 | 0 |
| 1 | 0 | 0 |
| 1 | 1 | 1 |

## Working Explanation
When A = 0 and B = 0, the output is 0.
When A = 0 and B = 1, the output is 0.
When A = 1 and B = 0, the output is 0.
When A = 1 and B = 1, the output is 1.

## Example
An enable signal is high when both conditions hold.

## Learning Objectives
1. Define the AND gate.
2. Explain its Boolean expression.
3. Explain every row of the truth table.
4. Demonstrate how input changes affect the output.
5. Explain one practical application."""
    source = blocks(lesson_text, "src_primary", 240)
    lesson = gate_lesson(source)
    assert lesson.gate == "and" and len(lesson.objectives) == 5
    verify_expression(lesson_text, "and")
    verify_working(lesson_text, "and")
    data = validate_visual({"mode": "cycle", "gate": "and", "rows": [list(r) for r in lesson.rows]})
    assert panel(data, 0).size == (310, 270)
    assert panel(data, 3).tobytes() != panel(data, 0).tobytes()
    with pytest.raises(Exception):
        validate_visual({"mode": "cycle", "gate": "and", "rows": [[0, 0, 1]]})
    working = next(b for b in source if "Working Explanation" in b.text)
    _, spoken, spec = presentation(working, lesson)
    assert spec["mode"] == "sequence" and spec["order"] == [0, 1, 2, 3]
    assert "A is one and B is one, Y is one" in spoken
    sequence = validate_visual({**spec, "rows": [list(r) for r in lesson.rows]})
    assert panel(sequence, 0).tobytes() != panel(sequence, 3).tobytes()


def test_generic_table_and_caption_segmentation():
    text = "## Measurements\n| Item | Value |\n|---|---|\n| A | 2 |\n| B | 3 |"
    table = markdown_tables(text)[0]
    assert table.headers == ("Item", "Value") and len(table.rows) == 2
    display, voice, spec = presentation(blocks(text, "src_primary", 240)[0])
    assert spec["mode"] == "table" and "|" not in display + voice
    cues = subtitle_cues("The inputs differ. The output is one. Both inputs can change.", 5_000_000, 68)
    assert len(cues) >= 2 and all("|" not in c["text"] for c in cues)


def test_gate_expression_alias_must_match_the_table():
    verify_expression("Y = A XOR B = A'B + AB'", "xor")
    verify_expression("Y = A AND B", "and")
    with pytest.raises(ValueError):
        verify_expression("Y = A AND B = A'B + AB'", "xor")


def test_markdown_inside_code_is_not_a_visual_or_checklist():
    fence = chr(96) * 3
    source = fence + "python\n# Learning Objectives\n# | A | B |\n# |---|---|\n" + fence
    block = blocks(source, "src_primary", 240)[0]
    assert gate_lesson([block]) is None
    assert presentation(block)[2] is None


def test_objective_cannot_name_a_different_gate():
    text = LESSON.replace("Define the XOR gate.", "Define the AND gate.")
    plan = plan_intelligence(IntelligenceInput(job_id=uuid4(), explanation=text), block_chars=240)
    assert not plan.review_passed
    assert any("different gate" in f.detail for f in plan.findings)
