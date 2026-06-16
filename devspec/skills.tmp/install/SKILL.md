---
name: install
description: Install dev-spec Arazzo-first skills and local guidance into this repository.
---

Use this skill when the user wants to install or refresh dev-spec in a repository.

Run:

```bash
{{DEV_SPEC_RUN}} install --repo-root . --agent both --short-install-command
```

If slash command names conflict, rerun without `--short-install-command`.

After installation, tell the user which skills were installed and that dev-spec is local-only by default.
