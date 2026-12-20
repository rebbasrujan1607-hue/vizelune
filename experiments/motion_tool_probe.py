"""Compare native vector frames with existing Remotion and optional D3 geometry."""
import argparse
import json
import subprocess
import time
from pathlib import Path

from resvg_py import svg_to_bytes


def svg_at(t, path=None):
    x = 110 + 740*t
    curve = path or 'M110 360 C280 90 600 90 850 300'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1080" viewBox="0 0 960 540">'
            '<rect width="960" height="540" fill="#10182b"/>'
            '<rect x="48" y="60" width="864" height="418" rx="22" fill="#19243b"/>'
            f'<path d="{curve}" fill="none" stroke="#a692ff" stroke-width="5"/>'
            f'<circle cx="{x}" cy="270" r="15" fill="#34e3c3"/>'
            '<text x="75" y="108" font-family="Arial" font-size="26" fill="#eef4ff">'
            'Vector motion study</text></svg>')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--d3-module', type=Path)
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    path = None
    if args.d3_module:
        code = ('const {line,curveBasis}=await import(process.argv[1]);'
                'process.stdout.write(line().curve(curveBasis)([[110,360],[280,90],[600,90],[850,300]]))')
        path = subprocess.check_output(['node', '--input-type=module', '-e', code,
                                        args.d3_module.resolve().as_uri()], text=True)
    times = []
    for i in range(12):
        start = time.perf_counter()
        png = svg_to_bytes(svg_string=svg_at(i/11, path), width=1920, height=1080)
        times.append(time.perf_counter()-start)
        if i in (0, 5, 11):
            (args.output / f'vector_{i}.png').write_bytes(png)
    print(json.dumps({'frames': len(times), 'mean_seconds': sum(times)/len(times),
                      'max_seconds': max(times), 'd3_path': bool(path)}))


if __name__ == '__main__':
    main()
