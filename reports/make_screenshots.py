"""Capture screenshots of the program's real command-line output.

Each command below is run, its output captured, rendered in a terminal-style
HTML page and photographed with a headless Chromium browser
(``--screenshot``). Nothing is typed by hand: the text in every image is the
program's own output from this run.

    python reports/make_screenshots.py
"""

import html
import subprocess
import sys
from pathlib import Path

from build_report import run_browser

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / "figures"
PY = sys.executable

SHOTS = [
    ("shot_validation", [PY, "-c", "from src.validation import validate_master_release as v; e=v('data/master_release_v1.zip'); print('python -c validate_master_release(data/master_release_v1.zip)'); print('errors:', e); print('PASSED' if not e else 'FAILED')"], None),
    ("shot_campaign", [PY, "-m", "src.campaign", "--case-id", "2-47", "--output", str(HERE / "_shot_tmp")], 24),
    ("shot_tests", [PY, "-m", "pytest", "-q", "-p", "no:cacheprovider"], None),
]


def render(name, command, output, keep):
    lines = output.rstrip().splitlines()
    if keep and len(lines) > keep:
        lines = lines[:keep] + [f"... ({len(lines) - keep} more lines)"]
    shown = " ".join(Path(part).name if part == PY else part for part in command)
    body = html.escape("$ " + shown + "\n" + "\n".join(lines))
    page = HERE / f"_{name}.html"
    page.write_text("<html><body style='margin:0;background:#0c0c0c'><pre style=\"margin:0;padding:14px;color:#e5e5e5;"
                    "font:13px Consolas,monospace;white-space:pre-wrap;width:1180px\">" + body + "</pre></body></html>", encoding="utf-8")
    height = 40 + 18 * sum(1 + len(line) // 150 for line in body.splitlines())
    run_browser(["--hide-scrollbars", f"--window-size=1210,{min(height, 1800)}", f"--screenshot={OUT / (name + '.png')}", page.as_uri()],
                OUT / (name + ".png"))
    page.unlink()


UI_SHOTS = [
    ("ui_overview", "?case=2-47", 900),
    ("ui_modules", "?case=2-47&tab=modules&modules=A,B&day=1", 1250),
    ("ui_map", "?case=1-25&tab=map&day=2&target=1&cable=1", 1250),
    ("ui_unreachable", "?case=1-05&tab=map&day=6&target=1", 1250),
    ("ui_campaign", "?case=2-47&tab=campaign", 1500),
]


def interface_shots():
    """Start the web interface in-process and photograph it through deep links."""
    import threading
    sys.path.insert(0, str(ROOT))
    from src.ui.server import make_server
    server = make_server(ROOT / "data" / "master_release_v1.zip", 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}/"
    try:
        for name, query, height in UI_SHOTS:
            run_browser(["--hide-scrollbars", f"--window-size=1360,{height}", "--virtual-time-budget=180000",
                         f"--screenshot={OUT / (name + '.png')}", base + query], OUT / (name + ".png"))
            print(name, "ok")
    finally:
        server.shutdown()


def main():
    OUT.mkdir(exist_ok=True)
    if "--ui-only" in sys.argv:
        return interface_shots()
    for name, command, keep in SHOTS:
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=1800)
        render(name, command, result.stdout + result.stderr, keep)
        print(name, "exit", result.returncode)
    interface_shots()
    import shutil
    for tmp in (HERE / "_shot_tmp", HERE / "_edge_profile"):
        if tmp.exists():
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
