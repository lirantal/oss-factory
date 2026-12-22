"""Exercise the built Explorer in a temporary local Chromium profile, with no dependencies."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import threading


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--severity", action="store_true", help="Exercise the offline Review severity preview")
    severity = parser.parse_args().severity
    chrome = (os.getenv("CHROME") or shutil.which("chromium") or shutil.which("google-chrome")
              or "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    tests = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory() as folder:
        site = Path(folder) / "site"
        source = tests.parent.parent / "fac-out/review-severity/explorer" if severity else tests.parent / "dist"
        shutil.copytree(source, site)
        shutil.copyfile(tests / "canvas_test.js", site / "canvas_test.js")
        (site / "test.html").write_text(
            '<!doctype html><body><pre>Running</pre><iframe width="1440" height="920"></iframe>'
            f'<script src="canvas_test.js" data-severity="{int(severity)}"></script></body>')
        handler = partial(Handler, directory=str(site))
        with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                result = subprocess.run([
                    chrome, "--headless", "--no-first-run", "--disable-background-networking",
                    "--disable-sync", f"--user-data-dir={folder}/profile", "--dump-dom",
                    "--virtual-time-budget=20000", f"http://127.0.0.1:{server.server_port}/test.html",
                ], capture_output=True, timeout=60, text=True, check=True)
            finally:
                server.shutdown()
            if "<pre>PASS " not in result.stdout:
                raise SystemExit(result.stdout[:1800] + result.stderr[-300:])
            print(result.stdout.split("<pre>")[1].split("</pre>")[0])


if __name__ == "__main__":
    main()
