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
        # npm expands the user config at install time. Keep these out of OCR itself.
        install_env = environment.copy()
        for key in ("SNYK_FIREWALL_TENANT_ID", "SNYK_FIREWALL_TOKEN"):
            if key in os.environ:
                install_env[key] = os.environ[key]
        commands = [(npm, install_env), (["node", "--max-old-space-size=192", "read.cjs",
                                 str(task.with_name("advisory-report")), *images], environment)]
        for command, env in commands:
            try:
                subprocess.run(command, check=True, cwd=worker, env=env, timeout=80,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except (OSError, subprocess.SubprocessError):
                # The original image remains available. The image tool reports that OCR is absent.
                print("Screenshot transcription unavailable.")
                return
