"""Build the original synthetic expansion. Nothing here is independently reviewed.

Each family has two independently phrased content examples and one request.
Splits are assigned by family, never by row. No private inputs are used.
"""
import json
from pathlib import Path

# family, subject, category, method, split, two source passages, request
FAMILIES = [
    ("ratio_unit", "mathematics", "relation", "definition", "train", "A unit rate compares a quantity with one unit of another quantity.", "A price of six dollars for three apples is two dollars per apple.", "Explain unit rates using a price example."),
    ("integer_order", "mathematics", "relation", "comparison", "train", "On a number line, negative three lies to the left of negative one.", "A smaller integer lies to the left of a larger integer on a number line.", "Compare negative integers on a number line."),
    ("triangle_area", "mathematics", "relation", "formula", "train", "A triangle with base b and perpendicular height h has area A = b*h/2.", "For a base of four and a height of three, the triangle area is six square units.", "Calculate the area of a triangle."),
    ("fraction_reciprocal", "mathematics", "procedure", "sequence", "validation", "First invert the nonzero divisor fraction, then multiply by the dividend.", "To divide by two thirds, multiply by three halves.", "Show the steps for dividing fractions."),
    ("circle_radius", "mathematics", "relation", "formula", "test", "The circumference of a circle is C = 2*pi*r, where r is its radius.", "For a circle with radius r, doubling r doubles its circumference.", "Explain how radius affects circumference."),
    ("mean_example", "mathematics", "relation", "worked_example", "train", "For example, the mean of two and six is four because their sum is eight.", "For instance, the arithmetic mean of three and nine is six.", "Calculate a mean from two numbers."),
    ("angle_pairs", "mathematics", "relation", "comparison", "test", "Supplementary angles sum to 180 degrees, whereas complementary angles sum to 90.", "Unlike complementary angles, supplementary angles total 180 degrees.", "Compare complementary and supplementary angles."),
    ("binary_tree", "computing", "structure", "diagram", "train", "A binary tree diagram shows nodes and child links; each node has at most two children.", "In a tree diagram, the root connects by edges to its child nodes.", "Draw a binary tree with a root and two children."),
    ("hash_collision", "computing", "relation", "definition", "train", "A hash collision occurs when distinct keys map to the same hash value.", "Two different keys can share a hash value; this is a collision.", "Explain a hash collision."),
    ("merge_step", "computing", "algorithm", "sequence", "train", "First compare the front items of two sorted lists, then move the smaller item to the merged list.", "Repeat the comparison until one list is empty, then append the remaining items.", "Trace a merge of two sorted lists."),
    ("scope_local", "computing", "relation", "comparison", "validation", "A local variable belongs to a function scope, whereas a global variable belongs to the module scope.", "Unlike a local name inside a function, a module global name can be read by functions in that module.", "Compare local and global variables."),
    ("exception_flow", "computing", "procedure", "sequence", "test", "First a matching exception handler runs after a raised error, then execution can continue after the handler.", "When an exception is raised, control leaves the protected block and looks for a matching handler.", "Explain exception handling step by step."),
    ("boolean_not", "digital_electronics", "relation", "definition", "train", "A NOT gate outputs the opposite of its single binary input.", "When the input is zero, a NOT gate outputs one; when it is one, the output is zero.", "Explain the NOT gate."),
    ("nand_relation", "digital_electronics", "relation", "comparison", "train", "NAND is the negation of AND, whereas AND is one only when both inputs are one.", "A NAND gate outputs zero only when both inputs are one.", "Compare NAND and AND gates."),
    ("half_adder", "digital_electronics", "structure", "diagram", "validation", "A half-adder diagram shows an XOR gate for sum and an AND gate for carry.", "In a half-adder diagram the input bits feed both nodes, with separate sum and carry links.", "Draw the half-adder circuit."),
    ("counter_steps", "digital_electronics", "process", "sequence", "test", "First a two-bit up counter moves from 00 to 01, then it advances to 10.", "The counter repeats its four states in order: 00, 01, 10, 11, then 00.", "Animate a two-bit counter."),
    ("velocity_axes", "physics", "representation", "graph", "train", "On a velocity-time graph, the horizontal axis measures time and the vertical axis measures velocity.", "The slope of a straight line on a velocity-time graph represents acceleration.", "Plot velocity against time."),
    ("reflection", "physics", "relation", "comparison", "train", "The angle of incidence equals the angle of reflection, measured from the normal.", "The incoming and reflected rays make equal angles with the surface normal.", "Compare the incident and reflected angles."),
    ("spring_force", "physics", "relation", "formula", "validation", "For an ideal spring, the restoring force is F = -k*x, where x is displacement from equilibrium.", "The spring constant k sets how strongly an ideal spring resists a displacement.", "Explain the ideal spring force equation."),
    ("series_circuit", "physics", "structure", "diagram", "test", "A series circuit diagram shows components on one path, so the same current passes through each.", "In a simple series circuit the battery and resistors form one closed loop.", "Draw a series circuit."),
    ("phase_change", "physics", "process", "sequence", "train", "First ice warms to its melting point, then added energy can melt it without raising its temperature.", "At a fixed pressure, pure ice melts at a nearly constant temperature while solid and liquid coexist.", "Explain the stages of melting ice."),
    ("atom_number", "chemistry", "relation", "definition", "train", "An element's atomic number equals the number of protons in its nucleus.", "Carbon has six protons, so its atomic number is six.", "Explain atomic number."),
    ("ionic_covalent", "chemistry", "relation", "comparison", "train", "Ionic bonding involves attraction between ions, whereas covalent bonding involves shared electron density.", "Unlike a covalent bond, an ionic bond is commonly described as electrostatic attraction between oppositely charged ions.", "Compare ionic and covalent bonding."),
    ("molar_mass", "chemistry", "relation", "formula", "validation", "The amount of substance is n = m/M, where m is mass and M is molar mass.", "A sample of mass m has n moles when its molar mass is M and n = m/M.", "Explain the relation between mass and moles."),
    ("chromatography", "chemistry", "procedure", "sequence", "test", "First place an ink spot above the solvent level, then let the solvent rise through the paper.", "As solvent moves through paper, different ink components can travel different distances.", "Describe paper chromatography steps."),
    ("osmosis", "biology", "process", "definition", "train", "Osmosis is net water movement across a selectively permeable membrane driven by a water potential difference.", "Water can move across a membrane toward lower water potential when other conditions permit.", "Explain osmosis."),
    ("mitosis_order", "biology", "process", "sequence", "train", "First chromosomes align at the cell equator, then sister chromatids separate during mitosis.", "In metaphase chromosomes align; in anaphase sister chromatids move apart.", "Describe metaphase and anaphase in order."),
    ("plant_animal", "biology", "relation", "comparison", "validation", "Plant cells have a cell wall, whereas animal cells do not.", "Unlike animal cells, many plant cells contain chloroplasts for photosynthesis.", "Compare plant and animal cells."),
    ("food_web", "biology", "structure", "diagram", "test", "A food web diagram uses arrows from a food source to the organism that consumes it.", "In a food web diagram, a grass-to-rabbit arrow represents energy transfer through feeding.", "Draw a simple food web."),
    ("enzyme_temp", "biology", "relation", "definition", "train", "High temperatures can disrupt an enzyme's structure and reduce its activity.", "An enzyme's activity depends partly on temperature and its molecular structure.", "Explain how temperature can affect an enzyme."),
    ("sample_bias", "statistics", "relation", "definition", "train", "Sampling bias occurs when a sampling process systematically favors some population members.", "A survey of gym members alone may overrepresent people who exercise regularly.", "Explain sampling bias using a survey."),
    ("median_calc", "statistics", "procedure", "sequence", "train", "First sort the observations, then select the middle value when the count is odd.", "For an even count, sort the values and average the two middle values to find the median.", "Show how to find a median."),
    ("variance_calc", "statistics", "relation", "formula", "validation", "Population variance is the sum of squared deviations from the population mean divided by the population size.", "For values one and three, the population mean is two and the population variance is one.", "Calculate population variance."),
    ("scatter_axes", "statistics", "representation", "graph", "test", "On a scatter plot, each point pairs an x value with a y value from one observation.", "A scatter plot's horizontal and vertical axes represent the two measured variables.", "Draw a scatter plot of paired measurements."),
    ("correlation_cause", "statistics", "relation", "comparison", "train", "Correlation describes association, whereas causation means one factor affects another.", "An association between two variables does not by itself show that one causes the other.", "Compare correlation and causation."),
    ("claim_evidence", "general_education", "relation", "definition", "train", "A claim is a statement to be supported by reasons and evidence.", "Evidence helps readers assess whether a claim is well supported.", "Explain the role of evidence in an argument."),
    ("source_check", "general_education", "procedure", "sequence", "train", "First identify the author and publication date, then check the claim against other reliable sources.", "A source check can include reviewing the author's expertise and comparing independent accounts.", "Describe how to check a source."),
    ("fact_opinion", "general_education", "relation", "comparison", "validation", "A factual claim can be checked against evidence, whereas an opinion expresses a judgment.", "Unlike a factual claim, a preference such as a favorite color expresses a personal judgment.", "Compare a fact and an opinion."),
    ("map_routes", "general_education", "structure", "diagram", "test", "A route diagram shows places as nodes and paths between them as links.", "In a route diagram, a link connects two places that share a direct route.", "Draw a route diagram."),
    ("percent_change", "mathematics", "relation", "formula", "train", "Percent change is 100*(new-old)/old when the original value is nonzero.", "A change from ten to twelve is a twenty percent increase relative to ten.", "Calculate a percentage increase."),
    ("loop_bounds", "computing", "algorithm", "sequence", "test", "First initialize the counter, then test the loop condition before each iteration of a while loop.", "A while loop repeats its body while the condition is true and stops when it becomes false.", "Trace a while loop."),
    ("resistor_voltage", "digital_electronics", "relation", "formula", "train", "For an ohmic resistor at constant temperature, voltage and current satisfy V = I*R.", "With resistance R fixed, doubling current I doubles the voltage V across an ohmic resistor.", "Explain the voltage across a resistor."),
    ("momentum", "physics", "relation", "formula", "test", "Classical momentum is p = m*v, where m is mass and v is velocity.", "At a fixed mass, doubling velocity doubles classical momentum.", "Calculate classical momentum."),
    ("balance_equation", "chemistry", "procedure", "sequence", "train", "First count the atoms on each side, then adjust coefficients to balance a chemical equation.", "Repeat the atom counts after changing coefficients until each element is balanced.", "Show how to balance a chemical equation."),
    ("dna_pair", "biology", "relation", "comparison", "test", "In DNA, adenine pairs with thymine, whereas cytosine pairs with guanine.", "DNA base pairing connects adenine to thymine and cytosine to guanine.", "Compare the two DNA base pairs."),
    ("conditional_probability", "statistics", "relation", "formula", "train", "For P(B) greater than zero, P(A|B) = P(A and B)/P(B).", "Conditional probability measures the chance of A among outcomes where B occurs.", "Calculate a conditional probability."),
    ("paragraph_structure", "general_education", "structure", "definition", "test", "A paragraph often develops one main idea through supporting sentences.", "A topic sentence can introduce the main idea that the rest of a paragraph develops.", "Explain paragraph structure."),
    ("histogram", "statistics", "representation", "graph", "train", "A histogram groups numeric observations into intervals shown on the horizontal axis.", "For equal-width bins, histogram bar height can show the number of observations in each interval.", "Plot a histogram of measurements."),
    ("vector_components", "physics", "representation", "diagram", "validation", "A vector diagram can show horizontal and vertical components as perpendicular arrows.", "The components of a vector can be drawn along the coordinate axes to sum to the original arrow.", "Draw the components of a vector."),
    ("function_return", "computing", "structure", "definition", "train", "A return statement ends a function call and can send a value back to its caller.", "A function may return a value that the calling code then uses.", "Explain a function return value."),
    ("boolean_or", "digital_electronics", "relation", "definition", "test", "An inclusive OR gate outputs one when at least one input is one.", "An OR gate outputs zero only when all its binary inputs are zero.", "Explain the inclusive OR gate."),
    ("solution_concentration", "chemistry", "relation", "formula", "train", "Molar concentration is c = n/V, with amount n in moles and solution volume V in liters.", "For a fixed amount of solute, doubling solution volume halves molar concentration.", "Explain molar concentration."),
    ("cell_respiration", "biology", "process", "sequence", "validation", "First glycolysis breaks glucose into pyruvate, then aerobic respiration can continue through later stages.", "Glycolysis occurs in the cytosol before the citric acid cycle in aerobic respiration.", "Describe the early stages of respiration."),
    ("argument_example", "general_education", "relation", "worked_example", "train", "For example, a claim that a bus is late can be supported by its scheduled and actual arrival times.", "For instance, a reading log can provide evidence for a claim about how many books were read.", "Give an example of evidence supporting a claim."),
    ("moment_arm", "physics", "relation", "definition", "validation", "A moment arm is the perpendicular distance from a pivot to a force's line of action.", "A force applied farther from a pivot can produce a larger torque for the same angle.", "Explain a moment arm."),
    ("set_intersection", "mathematics", "structure", "diagram", "train", "A set diagram shows the intersection as the overlap between two sets.", "In a two-set diagram, elements in the overlap belong to both sets.", "Draw the intersection of two sets."),
]


def records():
    for family, subject, category, method, split, first, second, request in FAMILIES:
        # Related concepts share a split; reserve all gate relatives for acceptance.
        split = {"boolean_not": "acceptance", "nand_relation": "acceptance", "half_adder": "acceptance",
                 "counter_steps": "acceptance", "boolean_or": "acceptance", "fraction_reciprocal": "train",
                 "conditional_probability": "validation", "velocity_axes": "validation"}.get(family, split)
        # Use the V1 concept_category vocabulary; this is an authored family label,
        # not a measured property or an independent review.
        category = ({"formula": "formula", "comparison": "comparison", "worked_example": "example"}.get(method)
                    or {"structure": "definition", "relation": "definition", "representation": "other",
                        "procedure": "process", "algorithm": "process", "process": "process"}[category])
        visual = method if method in ("sequence", "comparison", "formula", "code", "diagram", "graph") else "text"
        caps = ["diagram_specification"] if method == "diagram" else ["graph_specification"] if method == "graph" else ["screen_content"]
        for i, source in enumerate((first, second, request), 1):
            instruction = i == 3
            yield dict(version="1.0.0", id=f"{family}_{i}", family=family, subject=subject,
                       split=split, source=source, category=category if not instruction else "unknown",
                       intent="instruction_only" if instruction else "content", method=None if instruction else method,
                       capabilities=[] if instruction else caps, objective_evidence=[] if instruction else [source],
                       visual_form="none" if instruction else visual, needs_example=False,
                       provenance="original_synthetic", license="CC0-1.0", review="unreviewed",
                       failure_category="intent" if instruction else None)


if __name__ == "__main__":
    path = Path(__file__).resolve().parents[1] / "data/veim/expansion_v2.jsonl"
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records()))
