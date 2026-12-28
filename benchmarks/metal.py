"""Sequential, loopback-only comparison. Reject partial GPU offload."""
import argparse
import json
import os
import re
import socket
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

from . import legacy, scenarios


def require_gpu(log):
    match = re.search(r"offloaded (\d+)/(\d+) layers to GPU", log)
    if not match or int(match[1]) == 0 or match[1] != match[2]:
        raise RuntimeError("Full GPU offload not confirmed. Check server.log")
    return int(match[1])


def stop_server(proc):
    """Reap this server directly to avoid cumulative RSS across models."""
    proc.terminate()
    deadline = time.monotonic() + 15
    while True:
        pid, status, usage = os.wait4(proc.pid, os.WNOHANG)
        if pid:
            proc.returncode = os.waitstatus_to_exitcode(status)
            return usage.ru_maxrss / 2**30  # Darwin reports bytes
        if time.monotonic() > deadline:
            proc.kill()
        time.sleep(.05)


def benchmark(server, model, out, suite):
    out.mkdir(parents=True)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    command = [server, "-m", model, "-np", "1", "-c", "4096", "-t", "7",
               "--port", str(port), "--host", "127.0.0.1", "-fit", "off",
               "--reasoning", "off", "-lv", "4", "-ngl", "99"]
    log = out / "server.log"
    start = time.monotonic()
    stats = {}
    with log.open("w") as stream:
        proc = subprocess.Popen(command, stdout=stream, stderr=stream)
        try:
            while time.monotonic() - start < 300:
                if proc.poll() is not None:
                    raise RuntimeError(f"Startup failed. See {log}")
                try:
                    with urlopen(url + "/health", timeout=2) as response:
                        if response.status == 200:
                            break
                except OSError:
                    time.sleep(.5)
            else:
                raise TimeoutError("Model load exceeded five minutes")
            stats = dict(model=model.name, load_s=time.monotonic()-start,
                         layers=require_gpu(log.read_text(errors="replace")))
            print(stats, flush=True)
            if suite != "structured":
                legacy.run(url, out)
            if suite != "legacy":
                stats["structured"] = scenarios.evaluate(port, out / "structured.jsonl")
        finally:
            if proc.returncode is None:
                stats["peak_rss_gib"] = stop_server(proc)
    (out / "metrics.json").write_text(json.dumps(stats, indent=2))
    print(stats)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("server", type=Path)
    parser.add_argument("models", nargs="+", type=Path)
    parser.add_argument("--suite", choices=["legacy", "structured", "all"], default="all")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        probe = Path(tmp) / "probe"
        subprocess.run(["clang", "-fmodules-cache-path=" + tmp + "/cache",
                        "-framework", "Foundation", "-framework", "Metal",
                        Path(__file__).with_name("metal.m"), "-o", probe], check=True)
        if subprocess.run([probe]).returncode:
            raise SystemExit("Metal command failed. Run in a Mac terminal with GPU access.")
    run = Path("runs") / time.strftime("%Y%m%d-%H%M%S")
    for model in args.models:
        benchmark(args.server, model, run / model.stem, args.suite)


if __name__ == "__main__":
    main()
