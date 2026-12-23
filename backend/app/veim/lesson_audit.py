"""Independently inspect rendered files against saved typed trace evidence."""
import argparse
from array import array
import hashlib
import json
import math
import sys
from pathlib import Path
import subprocess

from .lesson_video import validate_video
from .trace import Trace, replay


def audit(directory):
    report=json.loads((directory/"report.json").read_text())
    results={}
    for name, entry in report.items():
        if "unresolved" in entry:
            results[name]={"unresolved":entry["unresolved"]}
            continue
        if not name.isalnum():
            raise ValueError("Invalid lesson name")
        path=directory/(name+".mp4")
        if hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
            raise ValueError("Video hash mismatch")
        meta=json.loads(subprocess.run(["ffprobe","-v","error","-show_entries",
            "stream=codec_name,codec_type,duration,nb_frames,width,height,r_frame_rate", "-of","json",str(path)],
            capture_output=True,check=True,timeout=30).stdout)
        video=next(s for s in meta["streams"] if s["codec_type"]=="video")
        audio=next(s for s in meta["streams"] if s["codec_type"]=="audio")
        if int(video["nb_frames"]) != entry["frames"] or abs(float(audio["duration"])-entry["seconds"]) > .3:
            raise ValueError("Video or audio timing mismatch")
        pcm=subprocess.run(["ffmpeg","-v","error","-i",str(path),"-map","0:a:0","-f","s16le",
            "-ar","24000","-ac","1","pipe:1"],capture_output=True,check=True,timeout=60).stdout
        samples=array("h"); samples.frombytes(pcm)
        if sys.byteorder != "little":
            samples.byteswap()
        rms=math.sqrt(sum(v*v for v in samples)/len(samples)) if samples else 0
        if rms < 10:
            raise ValueError("Audio track is silent or too quiet")
        trace=Trace.model_validate(entry["trace"])
        decoded=validate_video(path, trace, replay(trace), entry["offset_frames"])
        results[name]={"sha256":entry["sha256"],"streams":meta["streams"],"audio_rms_pcm16":round(rms,2),"decoded":decoded,
                       "objective_coverage":entry["objective_coverage"]}
    return results


if __name__ == "__main__":
    p=argparse.ArgumentParser(); p.add_argument("--directory",type=Path,required=True)
    p.add_argument("--report",type=Path,required=True)
    a=p.parse_args()
    with a.report.open("x") as f:
        json.dump(audit(a.directory),f,indent=2); f.write("\n")
