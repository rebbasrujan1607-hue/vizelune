import pytest
from pydantic import ValidationError

from backend.app.engines.cinematic_render import layout_report
from backend.app.engines.cinematic_state import evaluate, logical_signals, position_on_path, warp_time
from backend.app.intelligence.cinematic import CreativeAdvice, blend, storyboard
from backend.app.intelligence.director import MotionPlan, direct_scene
from backend.app.intelligence.gate_lesson import expected_rows


def gate_plan(gate="xor", kind="gate_circuit"):
    return MotionPlan(kind=kind,title=gate.upper(),gate=gate,rows=expected_rows(gate))


@pytest.mark.parametrize("gate,truth", [
    ("xor",[0,1,1,0]), ("xnor",[1,0,0,1]), ("and",[0,0,0,1]),
    ("or",[0,1,1,1]), ("nand",[1,1,1,0]), ("nor",[1,0,0,0]), ("not",[1,0]),
])
def test_all_gate_states_share_one_source(gate,truth):
    motion = gate_plan(gate)
    board = storyboard(motion)
    events = [(i*30,i) for i in range(len(truth))]
    for i, expected in enumerate(truth):
        signals = logical_signals(motion,i)
        assert signals["Y"] == expected
        if gate == "xor":
            assert signals["term1"] | signals["term2"] == expected
        items = evaluate(board,i*30+15,len(truth)*30,events)
        for item in items:
            if item.get("role"):
                assert item["signal"] == signals[item["role"]]
                if item["shape"] == "text":
                    assert item["text"] == str(signals[item["role"]])


def test_persistent_objects_and_advice_cannot_change_logic():
    circuit, table = storyboard(gate_plan()), storyboard(gate_plan(kind="gate_table"))
    assert circuit.continuity == table.continuity
    assert {"signal.a","signal.b","signal.y","logic.core"} <= (
        {o.id for o in circuit.objects} & {o.id for o in table.objects})
    advice = CreativeAdvice(strategy="construct",focus="signals",rationale="Trace the inputs.")
    advised = storyboard(gate_plan(),advice=advice)
    assert advised.motion == circuit.motion
    assert advised.camera != circuit.camera
    assert {o.id for o in advised.objects} == {o.id for o in circuit.objects}
    with pytest.raises(ValidationError):
        CreativeAdvice(strategy="execute",focus="signals",rationale="run code")


def test_comparison_moves_same_objects_and_preserves_state_labels():
    board = storyboard(gate_plan(kind="gate_rule"))
    events = [(i*30,i) for i in range(4)]
    items = {o["id"]:o for o in evaluate(board,45,120,events)}
    # The camera projects the two persistent objects about the canvas center.
    assert items["signal.a"]["x"] == pytest.approx(276)
    assert items["signal.b"]["x"] == pytest.approx(684)
    assert items["compare.symbol"]["text"] == "≠"
    assert items["value.y"]["text"] == "1"
    equal = {o["id"]:o for o in evaluate(board,25,120,events)}
    assert equal["compare.symbol"]["text"] == "="
    assert equal["value.y"]["text"] == "0"


def test_untrusted_storyboard_cannot_bind_incomplete_state_labels():
    board = storyboard(gate_plan())
    data = board.model_dump()
    data["objects"].append({"id":"bad.label","shape":"text","state_labels":["one"],
                            "poses":[{"at":0,"x":10,"y":10}]})
    with pytest.raises(ValidationError):
        type(board).model_validate(data)


@pytest.mark.parametrize("kind",["gate_intro","gate_rule","gate_circuit","gate_table","gate_step","gate_compare"])
def test_gate_layout_has_no_sampled_text_collisions(kind):
    board = storyboard(gate_plan(kind=kind))
    assert layout_report(board,120,[(i*30,i) for i in range(4)]) == []


def test_math_and_stack_use_same_declarative_renderer():
    for source, code in [("y = 2x + 1",False),
                         ("s = []\ns.append(2)\ns.append(5)\ns.pop()",True)]:
        motion = direct_scene(source,code=code)
        board = storyboard(motion)
        assert layout_report(board,90,[(0,0)]) == []
        assert evaluate(board,45,90,[(0,0)])


def test_motion_follows_a_polyline_by_distance():
    assert position_on_path([(0,0),(3,0),(3,4)],.5) == pytest.approx((3,.5))
    board = storyboard(direct_scene("y = 2x + 1"))
    marker = next(o for o in board.objects if o.id == "function.point")
    assert len(marker.travel_path) == 2
    item = next(o for o in evaluate(board,45,90,[(0,0)]) if o["id"] == marker.id)
    (x0,y0),(x1,y1) = marker.travel_path
    assert (item["y"]-y0)/(y1-y0) == pytest.approx((item["x"]-x0)/(x1-x0))


def test_easing_and_anchor_clock_are_bounded():
    assert blend(0,1,-1) == 0
    assert blend(0,1,2) == 1
    assert blend(0,1,.5) == pytest.approx(.5)
    assert warp_time(.6,[(.3,.5)]) == pytest.approx(.44)
    assert warp_time(.5,[(.3,.5)]) == pytest.approx(.3)


@pytest.mark.parametrize("gate", ["xor", "xnor"])
def test_expanded_formula_and_circuit_remain_visible_after_construction(gate):
    board = storyboard(gate_plan(gate))
    items = {o["id"]:o for o in evaluate(board,86,101,[(0,0)])}
    for name in ("formula.term1", "formula.term2", "formula.equals", "formula.plus",
                 "product.1", "product.2", "logic.or.name"):
        assert items[name]["opacity"] > .99
    assert items["formula.term1"]["x"] < items["formula.plus"]["x"] < items["formula.term2"]["x"]
