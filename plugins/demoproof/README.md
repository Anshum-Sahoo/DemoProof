# DemoProof

DemoProof adds a verification reminder to coding sessions and a set of project checks for developers and students. The plugin has one skill with multiple modes. It uses Python 3.10 or newer under the name `python` on PATH.

## What happens automatically

1. On session start the plugin explains its verification rule and points to any saved decision file.
2. On prompt submission it takes a bounded snapshot of source files in the working directory. It adds a short teaching reminder if you enabled student mode.
3. On stop it compares snapshots. A changed project with no fresh successful test record gets one request to verify or disclose the limitation. It also looks for possible placeholder code. It respects a manual check with an observation or an explicit reason for skipping. It never launches project tests automatically or stops a continuation twice.

During a live prompt the agent receives a one-turn option to use with the test wrapper. Outside a session the same wrapper runs without a token and reports the result directly. Standalone runs do not approve work in an active chat.

Run from a project root containing a typical marker such as `.git`, `README.md`, `src`, `index.html`, `package.json` or `pyproject.toml`. Home and filesystem roots are excluded. The hooks need host support and approval. Without hooks, invoke the skill or scripts directly.

## Try it

When the marketplace root is the current directory in Claude Code, use `/plugin install demoproof --marketplace ./`. To try without installing, run `claude --plugin-dir ./plugins/demoproof` from that root.

In Claude Code type `/demoproof:demo-proof audit`. In Codex choose the DemoProof skill in the skill picker and ask it to audit the current project. The plugin namespace is demoproof and the skill name is demo-proof.

| Mode | What to ask for |
| --- | --- |
| audit | Verify a real user journey and an edge case. Show replay steps. |
| scan | Flag possible empty handlers, placeholder links, sample data and unfinished code for review. |
| inspect | Review the local app at three viewport sizes and verify important interactions. |
| regression | Compare the exit status of the same reviewed command before and after an edit. |
| data | Compare the exported IDs and decimal amounts with a trusted filtered source. |
| fix | Reproduce a confirmed defect, patch within scope and retest. |
| memory | Show saved design decisions or save an approved non-sensitive note. |
| student on / off | Set a project preference for explanations and practice questions. |
| explain | Trace a specific input through real source files. |
| viva | Ask five questions one at a time and evaluate the answers. |
| demo | Rehearse a short presentation with confirmed features and limitations. |

## Direct checks

Run from this plugin directory for the synthetic examples. In a different project, use the full path to the Python file and run from the project's root.

```sh
python skills/demo-proof/scripts/proof.py demo --html examples.html
python -I hooks/guard.py scan
python -I hooks/guard.py run --baseline -- python -m unittest discover -s tests
python -I hooks/guard.py run --compare -- python -m unittest discover -s tests
python -I hooks/guard.py student on
python -I hooks/guard.py remember "Use integer paise for payments"
python -I hooks/guard.py memory
```

The two unittest examples assume your project has tests in a tests directory. Run the baseline before a change and compare after it. Inspect every command first. A test exit code only covers that test. The wrapper does not prove the assertions were meaningful. For browser capture and layout inspection, use a local test app with an existing Python Playwright and Chromium environment.

```sh
python skills/demo-proof/scripts/inspect_ui.py http://127.0.0.1:3000
python skills/demo-proof/scripts/proof.py check --sample good
```

## Privacy and coverage

Hooks do not send data over the network or store chat content. Source snapshots and the most recent check use digest-based files in the OS temporary directory named demoproof-v2-*.json. Prompt snapshots are consumed on stop and ignored after one day. A one-turn ID links each wrapped check to its prompt. The stop hook consumes the evidence. Interrupted sessions can leave temporary files. Student preferences, memory and the baseline are shared within a project.

Explicit commands store decisions, student settings or a baseline in .demoproof in the project. Decisions are plain text in JSON. Keep this directory out of version control unless you want to share it. Review it before removing it to reset preferences. Hooks point to the decision file and do not inject its text. No command from it is run.

The automatic path fingerprints relative filenames, sizes and filesystem timestamps. It reads source text for changed files during placeholder checks. Edits that preserve timestamps and size can be missed. Only common source extensions are tracked. Hidden paths, dependencies, output folders, CSV fixtures and common lockfiles are outside scope. Files larger than 1 MB and links are skipped. Automatic scans stop at about 3 seconds, 3,000 source files, 20,000 entries or 32 MB. The explicit scan allows 30 seconds. Partial coverage requires a manual check. Placeholder and geometry warnings can be false positives. Browser checks use an isolated session and restrict page requests to loopback. Use only trusted test apps. A live account, background services, external assets or custom controls can require a project-specific test.

The hook is a reminder, not an enforcement boundary. A manual report is self-reported. Repeated stop attempts, disabled hooks and unsupported hosts can finish without automatic verification.
