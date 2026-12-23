"""Research-only, author-written teaching suggestions for synthetic V4 families.

These are pedagogical proposals, not assertions extracted from the source.
Examples and misconceptions require review; no private submissions are used.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Teaching:
    outcome: str
    method: str
    visual: str
    prerequisite: str
    misconception: str
    example: str = ""


def t(outcome, method, visual, prerequisite, misconception, example=""):
    return Teaching(outcome, method, visual, prerequisite, misconception, example)


CATALOG = {
    "argument_example": t("Choose evidence that directly supports a claim and explain the link.", "worked_example", "comparison", "Distinguish a claim from a reason.", "Any detail about a topic supports every claim."),
    "atom_number": t("Determine an element's atomic number from its proton count.", "definition", "diagram", "Distinguish protons from electrons.", "Changing the electron count changes the atomic number.", "A nucleus with six protons has atomic number six."),
    "balance_equation": t("Balance a simple equation by adjusting coefficients and recounting each element.", "sequence", "sequence", "Count atoms in a chemical formula.", "Changing a subscript is equivalent to changing a coefficient.", "For H₂ + O₂ → H₂O, coefficients 2, 1, 2 give four H and two O on each side."),
    "binary_tree": t("Identify the root and child links and check the two-child bound.", "diagram", "diagram", "Recognize nodes and edges.", "Every binary tree node must have exactly two children."),
    "cell_boundary": t("Distinguish selective membrane transport from the support provided by a cell wall.", "comparison", "comparison", "Recognize the cell boundary.", "A cell wall and membrane have identical transport roles."),
    "cell_respiration": t("Order glycolysis before the citric acid cycle in aerobic respiration and identify glycolysis's location.", "sequence", "sequence", "Identify glucose and pyruvate.", "Glycolysis occurs in the citric acid cycle."),
    "claim_evidence": t("Evaluate whether a piece of evidence supports a stated claim.", "comparison", "comparison", "Identify claims and supporting reasons.", "Evidence makes a claim true regardless of relevance."),
    "correlation_cause": t("Explain why an observed association alone cannot establish causation.", "comparison", "comparison", "Distinguish two measured variables.", "Every correlation establishes a causal effect."),
    "energy": t("Calculate kinetic energy from mass and speed using one half m v squared.", "worked_example", "formula", "Square a number and use consistent units.", "Kinetic energy increases linearly with speed.", "At 2 kg and 3 m/s, kinetic energy is 9 J."),
    "enzyme_temp": t("Relate a loss of enzyme activity at high temperature to changes in structure.", "sequence", "diagram", "Recognize an enzyme's active site.", "All temperature increases raise enzyme activity indefinitely."),
    "fact_opinion": t("Classify statements by whether evidence can check them or they express a judgment.", "comparison", "comparison", "Distinguish a statement from its support.", "A strongly worded preference is a testable fact."),
    "fraction_addition": t("Find a common denominator before adding fractions with unlike denominators.", "worked_example", "formula", "Find equivalent fractions.", "Add denominators when adding fractions.", "One half plus one third equals three sixths plus two sixths, or five sixths."),
    "fraction_reciprocal": t("Divide by a nonzero fraction by multiplying by its reciprocal.", "worked_example", "formula", "Multiply fractions and identify a reciprocal.", "Invert the dividend instead of the divisor.", "Two thirds divided by four fifths equals two thirds times five fourths, or five sixths."),
    "function_return": t("Predict the value received by a caller when a function returns.", "code", "code", "Distinguish a function call from a definition.", "A return statement always prints its value."),
    "hash_collision": t("Recognize a collision when distinct keys have the same hash value.", "comparison", "diagram", "Distinguish keys from hash values.", "Equal hash values prove the keys are identical."),
    "heat_transfer": t("Trace energy transfer from a warmer region to a cooler region by conduction.", "sequence", "sequence", "Distinguish temperature from transferred energy.", "Heat flows from cooler to warmer regions without external work."),
    "histogram": t("Assign numeric observations to bins and interpret equal-width bin counts.", "graph", "graph", "Read intervals and count observations.", "A histogram's horizontal axis lists individual categories."),
    "integer_order": t("Order negative integers by locating them on a number line.", "comparison", "graph", "Read the direction of a number line.", "Negative three is greater than negative one because three is larger."),
    "ionic_covalent": t("Contrast attraction between ions with shared electron density in a covalent bond.", "comparison", "comparison", "Distinguish ions from neutral atoms.", "Ionic and covalent bonding describe the same mechanism."),
    "linear_equation": t("Evaluate a linear expression at a chosen input and interpret slope and intercept.", "formula", "graph", "Substitute a value into an expression.", "The intercept is the rate of change."),
    "list_syntax": t("Identify a list operation and predict the resulting list state for a bounded example.", "code", "code", "Read list literals and method calls.", "Appending replaces the entire list."),
    "mean_example": t("Compute the arithmetic mean by dividing the sum by the number of values.", "worked_example", "formula", "Add and divide small integers.", "The mean is always one of the original values.", "The mean of two and six is (2 + 6) / 2 = 4."),
    "median_calc": t("Find the median by sorting values and choosing the middle value or mean of the middle pair.", "sequence", "sequence", "Order numeric values.", "The median is the middle value before sorting."),
    "merge_step": t("Trace how comparing list heads builds a sorted merged list.", "sequence", "sequence", "Read the order of values in a sorted list.", "Merging requires comparing every item with every other item."),
    "mitosis_order": t("Order metaphase and anaphase and distinguish alignment from separation.", "sequence", "diagram", "Identify chromosomes and sister chromatids.", "Sister chromatids separate during metaphase."),
    "molar_mass": t("Calculate amount in moles by dividing mass by molar mass with matching units.", "formula", "formula", "Distinguish mass from amount of substance.", "Multiply mass by molar mass to obtain moles.", "Eighteen grams at 18 g/mol corresponds to one mole."),
    "moment_arm": t("Locate the perpendicular moment arm and compare torques at a fixed force.", "diagram", "diagram", "Identify a pivot and a force line of action.", "The moment arm is always the distance to the point of application."),
    "motion_graph": t("Read the axes of a motion graph and interpret the slope with its units.", "graph", "graph", "Distinguish distance from velocity.", "A velocity-time graph's slope is velocity rather than acceleration."),
    "distance_plot": t("Label time and distance axes and interpret a change in distance over time.", "graph", "graph", "Read coordinate axes and units.", "The vertical axis of a distance-time plot measures time."),
    "velocity_axes": t("Interpret the slope of a velocity-time graph as acceleration.", "graph", "graph", "Read velocity and time units.", "A horizontal velocity-time line implies nonzero acceleration."),
    "network_links": t("Identify which pairs of nodes are connected by links in a network diagram.", "diagram", "diagram", "Distinguish nodes from edges.", "A link and a node represent the same object."),
    "osmosis": t("Predict net water movement across a selective membrane from the water-potential difference.", "sequence", "sequence", "Distinguish water from solute movement.", "Water always moves toward higher water potential."),
    "percent_change": t("Calculate percentage change relative to a nonzero original value.", "worked_example", "formula", "Find a difference and divide by the original value.", "Divide by the new value to find percent change.", "From 10 to 12, the increase is 100 × (12 − 10) / 10 = 20%."),
    "phase_change": t("Distinguish warming ice from melting at nearly constant temperature at fixed pressure.", "sequence", "graph", "Distinguish temperature from energy transfer.", "Temperature must rise continuously while pure ice melts."),
    "plant_animal": t("Compare plant and animal cells using cell walls and chloroplasts with appropriate qualifications.", "comparison", "diagram", "Identify common cell structures.", "Every plant cell contains chloroplasts."),
    "conditional_probability": t("Calculate conditional probability by restricting to outcomes where the condition holds.", "formula", "formula", "Interpret event probability and nonzero denominators.", "P(A given B) always equals P(B given A).", "If 4 of 10 outcomes satisfy B and 2 satisfy both A and B, P(A|B) is 2/4."),
    "probability": t("Distinguish independent from dependent events by checking whether conditioning changes probability.", "comparison", "comparison", "Identify an event and its probability.", "Any two events with equal probability are independent."),
    "ratio_unit": t("Compute a unit rate by dividing a quantity by the number of units.", "worked_example", "formula", "Divide quantities and label units.", "A total price is the same as a price per item.", "Six dollars for three apples is two dollars per apple."),
    "reflection": t("Measure incident and reflected angles from the normal and compare them.", "diagram", "diagram", "Identify the surface normal.", "Measure both angles from the surface rather than the normal."),
    "resistor_voltage": t("Use V = I R to predict voltage changes at fixed resistance for an ohmic resistor.", "formula", "formula", "Identify voltage, current and resistance.", "Doubling current halves voltage at fixed resistance.", "At 2 A and 3 ohms, voltage is 6 V."),
    "sample_bias": t("Identify how a sampling method can systematically overrepresent a group.", "comparison", "comparison", "Distinguish a population from a sample.", "A large sample always eliminates selection bias."),
    "scope_local": t("Distinguish a function's local name from a module-level name in a bounded example.", "code", "code", "Recognize function and module scope.", "Every name inside a function is global."),
    "set_intersection": t("Identify elements belonging to both sets in an overlap diagram.", "diagram", "diagram", "Recognize membership in a set.", "The intersection contains all elements from either set."),
    "solution_concentration": t("Calculate molar concentration from amount and solution volume in liters.", "formula", "formula", "Distinguish amount of solute from solution volume.", "Doubling volume at fixed solute doubles concentration.", "Two moles in one liter give 2 mol/L."),
    "source_check": t("Check a claim by comparing source expertise, date and independent accounts.", "sequence", "sequence", "Distinguish a claim from its source.", "A recent source is necessarily accurate."),
    "spring_force": t("Predict the direction and magnitude of an ideal spring's restoring force from displacement.", "formula", "formula", "Distinguish signed displacement from magnitude.", "The restoring force points in the direction of displacement.", "With k = 2 N/m and x = 3 m, F = −6 N."),
    "triangle_area": t("Calculate triangle area from a base and its perpendicular height.", "worked_example", "formula", "Identify a perpendicular height.", "Any slanted side can serve as the height.", "Base 4 and perpendicular height 3 give area 6 square units."),
    "variance_calc": t("Compute population variance by averaging squared deviations from the population mean.", "worked_example", "formula", "Compute a mean and square deviations.", "Average signed deviations without squaring them.", "For 1 and 3, the mean is 2 and population variance is (1 + 1) / 2 = 1."),
    "vector_components": t("Resolve a vector into perpendicular horizontal and vertical components.", "diagram", "diagram", "Read coordinate axes and directed arrows.", "The components must each have the same length as the vector."),
}
