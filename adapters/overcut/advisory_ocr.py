"""Transcribe private screenshots locally after the case and checkout are verified."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def transcribe_screenshots(task, inputs):
    manifest = check_report(task)
    images = [image["file"] for image in manifest["images"] if image["status"] == "available"]
    if not images:
        return
    with TemporaryDirectory(prefix="fac-advisory-ocr-") as temporary:
        worker = Path(temporary)
        for filename, source in inputs.items():
            (worker / filename).write_text(source, encoding="utf-8")
        # Allow npm to discover the runner's defaults without forwarding job secrets.
        environment = {"PATH": os.environ["PATH"], "TMPDIR": temporary}
        if os.environ.get("HOME"):
            environment["HOME"] = os.environ["HOME"]
        npm = ["npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund",
               f"--cache={worker / 'cache'}"]
        commands = [(npm, 80), (["node", "--max-old-space-size=192", "read.cjs",
                                 str(task.with_name("advisory-report")), *images], 80)]
        for command, timeout in commands:
            try:
                subprocess.run(command, check=True, cwd=worker, env=environment, timeout=timeout,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except (OSError, subprocess.SubprocessError):
                # The original image remains available. The image tool reports that OCR is absent.
                print("Screenshot transcription unavailable.")
                return
