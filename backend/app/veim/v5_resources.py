"""Conservative macOS resource guard for local research runs."""
import re
import resource
import shutil
import subprocess
import time

from .baseline import ROOT

GIB = 1024**3


def command(args):
    return subprocess.run(args, capture_output=True, text=True, check=True, timeout=10).stdout


def sample(mx=None):
    pressure = command(["memory_pressure", "-Q"])
    vm = command(["vm_stat"])
    free = re.search(r"System-wide memory free percentage:\s*(\d+)%", pressure)
    swap = re.search(r"Swapouts:\s*(\d+)", vm)
    page = re.search(r"page size of (\d+) bytes", vm)
    if not all((free, swap, page)):
        raise RuntimeError("Cannot measure system memory pressure or swap")
    return {"time": time.time(), "disk_free_bytes": shutil.disk_usage(ROOT).free,
            "memory_free_percent": int(free[1]), "swapout_bytes": int(swap[1])*int(page[1]),
            "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "mlx_active_bytes": mx.get_active_memory() if mx else None,
            "mlx_peak_bytes": mx.get_peak_memory() if mx else None}


def enforce(current, initial):
    if current["disk_free_bytes"] < 12*GIB:
        raise RuntimeError("12 GiB free storage floor reached")
    if current["memory_free_percent"] < 15:
        raise RuntimeError("System memory pressure guard reached")
    if current["swapout_bytes"] - initial["swapout_bytes"] > 512*1024**2:
        raise RuntimeError("System swapout growth guard reached")
    if current["peak_rss_bytes"] > 8*GIB or (current["mlx_peak_bytes"] or 0) > 7*GIB:
        raise RuntimeError("Process or MLX allocation guard reached")


def configure_mlx(mx):
    mx.set_memory_limit(6*GIB)
    mx.set_cache_limit(512*1024**2)
