"""Original synthetic inputs. Operation data is explicit, not inferred from prose."""
from .operations import Operation
import json

INSTRUCTIONS = ("Use the sequence teaching method and sequence visualization to teach the changing state. "
                "Explain why each transition occurs and use the supplied values in the demonstration. "
                "Name the specific concept and observable action in every learning outcome; avoid generic placeholders. "
                "If the source does not support a state sequence, report that requirement as unresolved.")


def lesson_instructions(lesson):
    return INSTRUCTIONS + " Synthetic demonstration parameters: " + json.dumps(lesson["operation"].model_dump())


def introduction(plan):
    # Use model-selected methods and exact source concepts, never unverified outcome claims.
    emphasis = {"definition": "First, identify the meaning", "sequence": "Follow the sequence of changes",
        "comparison": "Compare the values at each step", "worked_example": "Work through the example",
        "formula": "Inspect the relationship", "code": "Follow the displayed source",
        "diagram": "Inspect the relationships", "graph": "Inspect the values"}
    used, parts = set(), []
    for d in plan.pedagogy:
        if d.concept in used:
            continue
        used.add(d.concept)
        parts.append(emphasis[d.method] + ". " + plan.understanding.concepts[d.concept])
    return " ".join(parts)

LESSONS = [
    {"id": "search", "source": "Sequential search checks each item against a target until it finds a match or reaches the end without a result.",
     "operation": Operation(kind="linear_search", values=[8, 2, 6, 4], target=11)},
    {"id": "ordering", "source": "In each selection sort pass, the smallest remaining item is swapped into the next sorted position, growing the sorted prefix.",
     "operation": Operation(kind="selection_order", values=[6, 2, 7, 3])},
    {"id": "queue", "source": "A queue removes items in the order they were added, advancing the front after each removal.",
     "operation": Operation(kind="consume_queue", values=[5, 1, 8, 3])},
    {"id": "arithmetic", "source": "An arithmetic sequence adds a constant difference to the previous term, so starting at 3 with difference 4 gives 7 next.",
     "operation": Operation(kind="additive_sequence", values=[3], operand=4, terms=5)},
    {"id": "doubling", "source": "In an idealized doubling model each step multiplies the previous quantity by two, so starting with 2 gives 4 next.",
     "operation": Operation(kind="multiplicative_sequence", values=[2], operand=2, terms=5)},
]
