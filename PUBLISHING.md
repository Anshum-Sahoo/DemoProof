# Publish DemoProof 2.0.1

Start with GitHub. People can install the complete plugin from that marketplace without waiting for either directory. The two directory submissions are optional.

## 1. Create the GitHub repository

Open [GitHub New](https://github.com/new). This example assumes the account is `Anshum-Sahoo` and the repository name is `DemoProof`. Change both wherever needed. Start private to run the hosted tests first or choose public when ready to share the code. Leave README, license and .gitignore unchecked. Those files are already present.

Open PowerShell in the folder containing demoproof.py. If you are using the original local Git checkout, skip the next block. For a fresh copy from the full ZIP, extract the DemoProof folder with all hidden directories and run these commands once.

```powershell
git init -b main
git add .
git diff --cached --check
git commit -m "Prepare DemoProof 2.0.1"
```

Inspect `git status`, `git log -1` and `git remote -v`. Confirm the source, author information and MIT license. If there is no origin, connect the empty repository and push.

```powershell
git remote add origin https://github.com/Anshum-Sahoo/DemoProof.git
git push -u origin main
```

If origin already exists, verify its URL instead of adding a second origin. Use GitHub's normal sign-in. Never paste credentials into project files. Avoid force-pushing.

## 2. Verify hosted checks

Open Actions → DemoProof checks. Confirm Windows and Linux on Python 3.10 and 3.12 and the Playwright browser job all pass. Fix any failures and repeat before promoting a stable release. Try both installs below on separate test projects. Verify a small code edit triggers one follow-up for missing evidence and a relevant verified change can finish normally. Confirm saved preferences persist across sessions.

For fresh archives, start from a clean Git checkout and choose a new output folder.

```powershell
python -B -m unittest discover -s tests -v
python -B benchmark.py
python -B release.py dist
python -B tests/verify_dist.py dist
```

With Playwright and Chromium installed, run `python -B tests/browser_smoke.py` to check real downloads and local page inspection. The supplemental Edge test `python -B tests/native_smoke.py` checks the browser-generated CSV payload before the download reaches disk.

## 3. Release and share

Go to Releases → Draft a new release. Create tag `v2.0.1` on the tested commit of main. Use the title **DemoProof 2.0.1** and [release notes](RELEASE_NOTES.md). Attach the full ZIP and checksums. Label the on-demand ZIP separately if you attach it. Publish the release when checks pass. Make the repository public for general access.

Inside Claude Code after publication, use

```text
/plugin marketplace add Anshum-Sahoo/DemoProof
/plugin install demoproof@demoproof-local
/demoproof:demo-proof audit
```

In a Codex CLI with plugin management, use

```powershell
codex plugin marketplace add Anshum-Sahoo/DemoProof
codex plugin add demoproof@demoproof-local
codex plugin list -m demoproof-local
```

If your client lacks plugin add, select DemoProof in the desktop Plugins menu after adding the marketplace. Review and trust hooks on a supported local host. Installation alone does not grant hook approval.

## 4. Optional directory submissions

**Anthropic** — Connect the GitHub account with push access at [Claude's developer portal](https://claude.ai/directory/manage). A paid plan and eligible role are required. Submit from GitHub using repository `Anshum-Sahoo/DemoProof`, path `plugins/demoproof` and branch `main` or a tested tag. Validate, resolve any findings, submit for review and publish after approval. The repository must be public before going live. A listing in the directory is separate from Anthropic's official marketplace.

**OpenAI** — Open [OpenAI Plugins](https://platform.openai.com/plugins). Select the organization, project and verified publisher with submission access. Choose Upload new or existing plugin. Upload only `DemoProof-OpenAI-2.0.1.zip` without extracting or nesting it. The directory excludes lifecycle hooks. This edition runs on request and omits the local project's persistent settings and regression wrapper. Confirm the listing, developer identity and icon. Resolve portal findings, submit for review and publish after approval. The portal determines eligibility and name availability.

[GitHub upload instructions](https://docs.github.com/en/migrations/importing-source-code/using-the-command-line-to-import-source-code/adding-locally-hosted-code-to-github) · [GitHub releases](https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository) · [Claude publishing](https://code.claude.com/docs/en/plugins/publish) · [OpenAI packaging](https://developers.openai.com/plugins/build/plugins) · [OpenAI submission](https://developers.openai.com/plugins/deploy/submission)
