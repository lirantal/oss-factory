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
        user_config = worker / "user.npmrc"
        global_config = worker / "global.npmrc"
        user_config.touch()
        global_config.touch()
        environment = {"PATH": os.environ["PATH"], "TMPDIR": temporary}
        npm = ["npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund",
               "--registry=https://registry.npmjs.org", f"--userconfig={user_config}",
               f"--globalconfig={global_config}", f"--cache={worker / 'cache'}"]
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
