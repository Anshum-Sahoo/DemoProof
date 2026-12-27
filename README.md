# DemoProof

A local verification plugin for Claude Code and Codex. After the agent edits code, DemoProof asks for a relevant check or an honest explanation of what remains unverified. You can also check CSV exports, inspect a page, compare regression tests and practise an interview about your own project.

**Start here** · [Commands and privacy](plugins/demoproof/README.md) · [Publishing guide](PUBLISHING.md) · [Release notes](RELEASE_NOTES.md) · [Hook source](plugins/demoproof/hooks/guard.py) · [MIT license](LICENSE)

## Try it in one minute

Extract the whole archive including hidden directories. Open a terminal in the folder containing this README. Use Python 3.10+ with the command `python` available on PATH. No extra packages are needed for the core checks.

```sh
python demoproof.py doctor
python demoproof.py demo --html my-first-report.html
```

Open the report. The first example has two rides worth ₹500 in both files. One cancelled ride replaced a completed one. The checker catches the wrong ID. Five deliberate failures, three correct exports and two missing-input cases should all match their expected verdicts.

## Load the plugin

**Claude Code** — For a temporary session, run this command from the extracted folder.

```sh
claude --plugin-dir ./plugins/demoproof
```

Then try `/demoproof:demo-proof data Check the paid West orders in examples/report.csv against examples/orders.csv. The key is order and the amount is net.` The report should flag two IDs. For a persistent local install, open Claude Code at this folder and use `/plugin marketplace add ./` followed by `/plugin install demoproof@demoproof-local`. Review the requested scope. Keep this directory in place for updates.

**Codex** — On a supported client, add the local marketplace from the extracted folder. The CLI command below registers the source. Then open Plugins in the desktop app, choose the DemoProof marketplace and install DemoProof. Review the three hooks in Settings → Hooks or `/hooks` before enabling them. Pick the DemoProof skill from the skill picker. If your client exposes namespaced skills, try `$demoproof:demo-proof audit`.

```sh
codex plugin marketplace add .
codex plugin add demoproof@demoproof-local
codex plugin list -m demoproof-local
```

If the CLI is unavailable, open this folder as a trusted project in a client supporting repo marketplaces and look for the local marketplace under Plugins. Host support varies. Standalone checks work without an installed agent. A copied SKILL.md alone cannot activate hooks. The original v1 project skill is independent. To avoid ambiguity, select the namespaced plugin when both appear.

[Claude Code local marketplaces](https://code.claude.com/docs/en/plugins/install) · [Codex local marketplaces](https://developers.openai.com/codex/plugins/build) · [Codex hook approval](https://developers.openai.com/codex/hooks)

## A real workflow

In a trusted project, try asking the agent to fix a filter and prove it still works after a reload. DemoProof prompts the agent to test the resulting behaviour. The hooks never run commands taken from project files. You choose the test. The agent can use the verification wrapper to record its exit status or describe manual evidence and limitations.

For CLI checks in another project, stay in that project's directory and replace demoproof.py below with its absolute path. The commands below use the supplied fixtures and tests when run here.

```sh
python demoproof.py scan
python demoproof.py check --source examples/orders.csv --export examples/report.csv --key order --amount net --where state=Paid --where region=West --show-ids
python demoproof.py run --baseline -- python -m unittest discover -s tests
python demoproof.py run --compare -- python -m unittest discover -s tests
```

The example export is deliberately faulty and exits 1. Compare expects the same arguments used for the baseline. A command that passes after failing counts as a recovery. Passing before and failing afterwards counts as a regression. It compares the overall result, so inspect individual failed assertions too. The command runs once per explicit request.

For the student workflow, ask `student on`, then `explain the export path` and `viva`. For a one-off explanation, skip the preference. Save architecture decisions only on request. See [the mode guide](plugins/demoproof/README.md) for setup, storage and limits. Use the host's plugin manager to disable or remove DemoProof. A temporary session ends when you exit it.

## Benchmark and tests

```sh
python -B -m unittest discover -s tests -v
python -B benchmark.py
```

The included benchmark compares an aggregate-only check against row-level reconciliation. In the bundled synthetic cases, the aggregate check caught 4 of 5 defects and the ID and amount comparison caught 5 of 5. Neither flagged the three valid controls. This measures fixture behaviour only. It does not compare AI models, estimate real-world detection rates or measure productivity. Snapshot times are local timings excluding interpreter startup.

The tests cover stale results, deletions, failed tests, unchanged turns, student mode, hook command invocation with both host environments, CSV errors and more. Browser tests require Playwright and Chromium. Run `python tests/browser_smoke.py` after installing them. Continuous integration is configured for Windows and Linux. It runs when enabled on a hosted copy.

## Project layout

| Location | Purpose |
| --- | --- |
| plugins/demoproof | Self-contained dual-host plugin, instructions, scripts and icon |
| .agents/plugins and .claude-plugin | Local marketplace entries |
| demoproof.py | Offline CLI for the plugin tools |
| examples | Synthetic order files and a deliberately flawed layout |
| benchmark.py and tests | Reproducible measurements and regression tests |

Version 2.0.1 · Local source release · No hosted service required.
