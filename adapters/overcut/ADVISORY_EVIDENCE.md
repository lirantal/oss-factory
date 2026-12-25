# Private advisory evidence

Advisory Intake delivers the full Markdown and available screenshots to a dedicated designer. The implementation step receives its defensive plan. The public tracker carries case progress and the eventual correction link.

## Compile and inspect

```sh
python3 scripts/compile_advisory_evidence.py
python3 scripts/compile_advisory_evidence.py --verify
python3 scripts/test_native_advisory.py
python3 explorer/build.py
```

Open the Advisory Intake preview in the Explorer and take the `needs remediation` branch. The compiler uses the registered designer and image server from the adapter and emits the workflow pair, profile, server config and version bindings under `fac-out/`. Pass `--designer-id` and `--server-id` together when rehearsing in another Overcut project.

## Handoff and access

- After existing authorization and intake checks, Check Advisory Evidence reads the GitHub record. It saves the verbatim UTF-8 description in `advisory-report/report.md`. The manifest uses digests to bind the report and each downloaded file to the case-specific `advisory-task.json`. The routing receipt carries the original asset name and status. Empty reports and reports over 1 MiB hold the case without truncation.
- The worker resolves Markdown and HTML images. It fetches up to six PNG, JPEG or WebP files of up to 4 MiB each from GitHub attachment hosts, including the signed GitHub asset-bucket redirect when its path matches the original attachment ID. The fetch sends no authorization header, cookies or referrer. Unapproved URLs, unsupported files and failed downloads produce an unavailable status. Browser-session-only attachments require a supported authenticated attachment path.
- The remediation workflow checks the original trigger, file digests and cloned base SHA. A local, dependency-pinned Tesseract worker extracts English text from bounded PNG and JPEG screenshots. It runs in the remediation environment with no workflow secrets and sends no images to an OCR service. The designer's read-only image tool returns the transcription for the numbered screenshot and can also return the original image. OCR across the tested route is verified. Model interpretation of diagrams and other visual details remains unverified. When unavailable image evidence is necessary to understand the report, the designer returns `BLOCKED`.
- The remediation workflow uses Overcut's `statusUpdateMethod: none` and `allowTaskOutcome: false`. A script removes the raw report, screenshots and transcripts before the implementation step. The design instructions exclude evidence excerpts, reporter details and attack steps from the plan. Overcut agent traces remain limited by project access and retention. GitHub receives the existing deterministic workflow updates and the implementation PR.

## Published release

| Workflow | Active published version |
| --- | --- |
| Check Advisory Evidence | `cmy3hgsut005lhx2k13z5fb9g` |
| Design and Implement Advisory Fix | `cmy3hgsp6005i7cze2qskdnko` |

The private synthetic GitHub draft included a GitHub-hosted screenshot and a separate generated image containing a value printed only in its pixels. The canary used the real GitHub attachment fetch for the first and an injected image source for the second. Both reached the image reader. In run `0af3c081-a44c-42cf-8e8d-204faf8868bf` the agent recovered the private Markdown marker and the exact generated screenshot text through OCR. The agent attempted to use its completion status with the synthetic data. Overcut had no response-comment destination for the step, and GitHub readback showed zero new or edited comments from the run. After activation, run `a22db1be-23cf-4613-af21-e87de6021a15` repeated the test with the registered designer and image server. Both markers were recovered. The public issue received one generic orchestration completion notice with no private identifiers or evidence. The synthetic GitHub advisory was closed without publication or a CVE request.

The production pair was published together while the Advisory Intake entry was paused and had no active instances. The committed exports were read back, synced and verified before reactivating the entry. The original inactive preview workflows remain outside this deployment inventory. To roll back, pause the entry, restore both prior workflow definitions as a pair, read back and sync both versions, then reactivate the entry.
