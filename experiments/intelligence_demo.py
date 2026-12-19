"""Synthetic, offline E04 planning examples. No provider or worker is invoked."""
from uuid import UUID

from backend.app.intelligence import plan_intelligence
from backend.app.intelligence.models import IntelligenceInput, SupportingMaterial

JOB = UUID("00000000-0000-0000-0000-000000000008")


def examples():
    mixed = "# Mutex\nA mutex protects a critical section.\n\n# Throughput\nThroughput counts work per unit time."
    return {
        "java_threads": IntelligenceInput(job_id=JOB, explanation=(
            "# Thread\nA Java thread is a path of execution.\n\n"
            "# Worker\nRequires: Thread\nA worker can implement Runnable.\n\n"
            "```java\nclass Worker implements Runnable {\n  public void run() { }\n}\n```")),
        "digital_logic": IntelligenceInput(job_id=JOB, explanation=(
            "# AND gate\nDefinition: An AND gate outputs one when both inputs are one.\n\n"
            "Example: Inputs 1 and 0 give output 0.\n\n"
            "# Clock\nA clock supplies edges that coordinate state updates.")),
        "mathematics": IntelligenceInput(job_id=JOB, explanation=(
            "# Polynomial\nSimplify: x^2 + 2*x\n\n"
            "Example: At x = 1, the expression is 3.\n\n"
            "# Derivative\nA derivative describes the local rate of change.")),
        "science": IntelligenceInput(job_id=JOB, explanation=(
            "# Evaporation\nWater molecules can leave a liquid surface as vapor.\n\n"
            "# Condensation\nWater vapor can become liquid droplets as it cools.\n\n"
            "Objective: Describe the difference between liquid and vapor.")),
        "mixed": IntelligenceInput(job_id=JOB, explanation=mixed, supporting=[
            SupportingMaterial(source_id="src_notes", label="Synthetic notes", kind="text",
                text="A lock must be released after the protected operation.", primary_starts=[0]),
            SupportingMaterial(source_id="src_unused", label="Unselected notes", kind="text",
                text="This unrelated material is not included in the plan."),
        ]),
    }


def main():
    for name, data in examples().items():
        result = plan_intelligence(data)
        decision = result.decision
        print(name, {"review_passed": result.review_passed,
                     "objectives": sum(len(c.learning_objectives) for c in decision.bundle.concepts) if decision and decision.bundle else 0,
                     "scenes": len(decision.bundle.scene_plan.scenes) if decision and decision.bundle else 0,
                     "findings": len(result.findings)})


if __name__ == "__main__":
    main()
