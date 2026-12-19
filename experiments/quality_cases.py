"""Synthetic but structured Phase 10 lesson fixtures; no external model calls."""
CASES = {
    "short": "A stack removes the most recently added item first.",
    "lesson": """# Stack
A stack stores items in last in, first out order.

# Push
Requires: Stack
Push adds an item to the top of the stack.
Example: pushing A and then B puts B on top.

# Pop
Requires: Push
Pop removes the top item. After popping B, A becomes the top item.""",
    "long": """# Variables
A variable names a value used by a program.

# Counter
Requires: Variables
A counter records how many events have occurred.

# Increment
Requires: Counter
An increment adds one to the counter. For example, two becomes three.

# Python example
Here is a function that increments its argument.

```python
def increment(value):
    return value + 1
```

# Polynomial
Differentiate: x^3 + 2*x

# Interpretation
The derivative describes the local rate of change of the polynomial.

# Limits
The example describes a single increment. It does not establish thread safety.""",
    "hybrid": """# Mutex
A mutex protects a critical section from concurrent access.

# Contention
Requires: Mutex
Contention occurs when multiple workers seek the same mutex.""",
    "contradiction": "Water is liquid.\n\nWater is not liquid.",
    "unsupported": "Simulate: the airflow around an aircraft wing in three dimensions.",
    "bad_gate": "An AND gate has two inputs. For inputs one and zero, the output is one.",
    "missing_dependency": "# Pop\nRequires: Missing stack\nPop removes the top item.",
}
EXPECTED_FAILURES = {"contradiction", "unsupported", "bad_gate", "missing_dependency"}
