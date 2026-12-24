"""Host-owned, bounded preview rendering for a validated storyboard."""
import json
import sys
from pathlib import Path

from PIL import Image

from backend.app.engines.cinematic_render import render_cinematic, render_frame
from backend.app.engines.cinematic_state import storyboard_events
from backend.app.engines.common import Context
from backend.app.engines.media import probe
from backend.app.intelligence.cinematic import Storyboard


def main():
    root = Path(sys.argv[1]).resolve()
    if not root.is_relative_to(Path("storage/v4_agent").resolve()) or not root.is_dir():
        raise SystemExit(1)
    raw = sys.stdin.read(1_000_001)
    if len(raw) > 1_000_000:
        raise SystemExit(1)
    board = Storyboard.model_validate_json(raw)
    frames = 60
    events = storyboard_events(board, frames, [])
    sheet = Image.new("RGB", (960, 540))
    for n, frame in enumerate((0, 19, 39, 59)):
        sheet.paste(render_frame(board, frame, frames, events, [], [], scale=.5),
                    ((n % 2)*480, (n // 2)*270))
    sheet.save(root / "contact.png")
    output = root / "preview.mp4"
    _, validation = render_cinematic(Context(root), board, {"frames": frames, "fps": 30, "cues": []},
                                     None, output)
    streams = [{k:s.get(k) for k in ("codec_type", "codec_name", "width", "height",
                                      "r_frame_rate", "duration")} for s in probe(output)["streams"]]
    print(json.dumps({"video": "preview.mp4", "contact": "contact.png", "streams": streams,
                      "validation": validation, "audio": False}))


if __name__ == "__main__":
    main()
