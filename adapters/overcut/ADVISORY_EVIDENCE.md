# Private advisory evidence candidate

The published Advisory Intake workers still use the bounded task documented in [Native Advisory Intake](advisory-pilot/NATIVE.md). The FaC candidate adds the full report and available screenshots to the same case's private asset directory. The two preview workflow versions are published and inactive.

## Compile and inspect

```sh
python3 scripts/compile_advisory_evidence.py
python3 scripts/compile_advisory_evidence.py --verify
python3 scripts/test_native_advisory.py
python3 explorer/build.py --advisory-evidence fac-out/advisory-evidence/advisory-remediation.json --output fac-out/advisory-evidence-explorer
```

Open the Advisory Intake preview in the Explorer and take the `needs remediation` branch. The optional candidate shows the expanded remediation workflow. Build registration-ready definitions by passing `--designer-id` and `--server-id` together. The compiler also emits the designer profile, local MCP server configuration and prior production version bindings. The model is the workspace's vision-enabled Azure OpenAI GPT-5.4 configuration. Keep these generated files under `fac-out/`.

## Handoff and access

- After the existing authorization and intake security checks, Check Advisory Evidence reads the GitHub record. The candidate saves the verbatim UTF-8 description in `advisory-report/report.md`. The manifest binds it and each downloaded file to the case-bound `advisory-task.json` using file digests. The routing receipt carries the original asset name and status. Empty reports and reports over 1 MiB hold the case without truncation.
- The worker resolves inline and referenced Markdown images and HTML image sources. It fetches at most six PNG, JPEG or WebP files of up to 4 MiB each from the supported GitHub attachment URLs. It checks each redirect against the same host and path policy and sends no credentials, cookies or referrer. External links, login-required URLs, unsupported formats and failed downloads receive an unavailable status. Additional image references are counted in the manifest. Their original references stay in the Markdown. Private GitHub URLs that require a browser session still need a supported authenticated attachment API.
- The remediation workflow checks the original trigger, files and cloned base SHA. The dedicated design profile has local read and search tools and the advisory image MCP tool. That tool accepts an index into the validated manifest and emits MCP image content from the instance's own assets. It has no URL or arbitrary path input. The later implementation step receives the private defensive plan after a script removes the raw report directory. The public PR worker must use synthetic regression inputs and a neutral summary. The ordinary issue builder receives no private evidence or added tools.
- The image tool and remediation workflow have no attached secrets. Overcut run traces still contain data read by the agent, including Markdown and MCP tool results. The status comment and model run are separate disclosure surfaces. Limit access to authorized maintainers and verify retention, log access and public status suppression using synthetic evidence before handing real reports to this designer.

## Overcut verification and release state

| Workflow | Inactive preview ID | Published preview version |
| --- | --- | --- |
| FaC Preview · Check Advisory Evidence | `cmy3eo6c4005j13tii39pdihg` | `cmy3eo6r80053hx2kiiyuruh1` |
| FaC Preview · Design and Implement Advisory Fix | `cmy3eo7260054hx2kbc70depb` | `cmy3eo7ho00507czeewfo1ksw` |

Both preview workflows were read back inactive with zero attached secrets. The live verification and remediation versions were read back as `cmy3c1s81004113tix5vt7e09` and `cmy2rwssl001dsue2o8cpuw82` respectively. The previews are outside the production index.

A synthetic standalone run and a run from a disposable orchestration recovered the exact Markdown marker. The local MCP server returned PNG image content and the canary logged the PNG payload. The designer could not reliably read the text in the screenshot. In the orchestration run it returned unrelated text. Overcut also wrote agent status to the linked public GitHub fixture. The synthetic status contained no report contents, but the agent could supply arbitrary text to that surface. The temporary test objects and GitHub fixture changes were removed.

Production promotion requires both a pixel-only canary that the configured agent reads correctly and a public-tracker canary that proves private agent progress and results stay off GitHub. Test authenticated GitHub attachment retrieval separately before promising coverage for login-required images. Use a synthetic private report for the qualification. Once the gates pass, compare the preview pair against current production pins, publish the paired definitions and follow [published export sync](README.md#sync-a-published-change). Restore both previous definitions together if the readback fails.
