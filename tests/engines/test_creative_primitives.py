from PIL import ImageChops

from backend.app.engines.cinematic_render import render_frame
from backend.app.engines.cinematic_state import evaluate
from backend.app.intelligence.cinematic import path, pose, storyboard
from backend.app.intelligence.director import MotionPlan, direct_scene
from backend.app.intelligence.gate_lesson import expected_rows


def test_staged_pulse_uses_the_verified_and_state():
    board = storyboard(MotionPlan(kind="gate_step",title="AND",gate="and",
                                  rows=expected_rows("and"),order=[3]))
    wire = next(o for o in board.objects if o.id == "wire.a")
    wire.pulse_stage, wire.pulse_count = 0, 2
    items = evaluate(board,55,120,[(0,3)])
    assert any(o["id"] == "wire.a.pulse" for o in items)
    assert not any(o["id"] == "wire.a.pulse" for o in evaluate(board,55,120,[(0,0)]))


def test_shared_path_morph_and_camera_work_with_math_and_stack():
    for source,code in [("y = 2x + 1",False),("s = []\ns.append(2)\ns.pop()",True)]:
        board = storyboard(direct_scene(source,code=code))
        board.objects.append(path("test.transform",[(0,0),(30,0)],
            [pose(0,400,200,morph=0),pose(1,400,200,morph=1)],target=[(0,0),(30,30)]))
        middle = next(o for o in evaluate(board,45,91,[(0,0)]) if o["id"] == "test.transform")
        assert middle["points"][1] == (430,215)
        a = render_frame(board,20,91,[(0,0)],[],[])
        b = render_frame(board,70,91,[(0,0)],[],[])
        assert ImageChops.difference(a,b).getbbox()
