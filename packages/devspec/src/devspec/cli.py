from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path

from arazzo_exec.executor import run_arazzo
from arazzo_exec.utils import ArazzoExecError, info, redocly_command
from arazzo_exec.validator import run_schemathesis, validate_feature

from .feature_pack import create_feature_pack
from .utils import DevSpecError

ROOT = Path(__file__).resolve().parents[4]


def _skills_source_dir() -> Path:
    package_skills = Path(__file__).resolve().parent / "skills"
    if package_skills.exists():
        return package_skills
    repo_skills = ROOT / "skills"
    if repo_skills.exists():
        return repo_skills
    raise DevSpecError("Cannot find devspec skills directory")


def _copy_skill(content: str, target: Path, name: str, overwrite: bool) -> None:
    if target.exists() and not overwrite:
        info(f"Skill exists; kept existing: {target}")
        return
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True, exist_ok=True)
    rewritten = content
    if "name:" in content.split("---", 2)[1]:
        lines = content.splitlines()
        for index, line in enumerate(lines):
            if line.startswith("name:"):
                lines[index] = f"name: {name}"
                break
        rewritten = "\n".join(lines) + "\n"
    (target / "SKILL.md").write_text(rewritten, encoding="utf-8")


def install_skills(repo_root: Path, agent: str, short_install_command: bool, overwrite: bool, run_command: str) -> None:
    skills_src = _skills_source_dir()
    if agent in {"claude", "both"}:
        root = repo_root / ".claude" / "skills"
        root.mkdir(parents=True, exist_ok=True)
        for source in sorted(p for p in skills_src.iterdir() if p.is_dir()):
            base = source.name
            name = base if short_install_command else f"dev-spec-{base}"
            content = (source / "SKILL.md").read_text(encoding="utf-8").replace("{{DEV_SPEC_RUN}}", run_command)
            _copy_skill(content, root / name, name, overwrite)
            info(f"Installed Claude skill: {(root / name).relative_to(repo_root)}")
    if agent in {"codex", "both"}:
        root = repo_root / ".agents" / "skills"
        root.mkdir(parents=True, exist_ok=True)
        for source in sorted(p for p in skills_src.iterdir() if p.is_dir()):
            base = source.name
            name = f"dev-spec-{base}"
            content = (source / "SKILL.md").read_text(encoding="utf-8").replace("{{DEV_SPEC_RUN}}", run_command)
            _copy_skill(content, root / name, name, overwrite)
            info(f"Installed Codex skill: {(root / name).relative_to(repo_root)}")


def append_agents_guidance(repo_root: Path, run_command: str) -> None:
    path = repo_root / "AGENTS.md"
    snippet = f"""

## dev-spec Arazzo-first local executable feature planning

Use dev-spec for local feature-level executable specifications only. The source of truth is `.feature-checks/<feature>/workflows/feature.arazzo.yaml` plus `contracts/openapi.feature.yaml` and `contracts/asyncapi.feature.yaml`.
Do not create Hurl files for dev-spec features. Use Arazzo standard OpenAPI/AsyncAPI steps and `x-devspec-*` extensions for local-only checks such as Temporal, DB probes, periodic jobs, Redpanda runtime, and Testcontainers.
Run dev-spec through: `{run_command}`.
Do not add repository-wide CI or global standards unless explicitly requested.
"""
    if path.exists():
        content = path.read_text(encoding="utf-8")
        if "## dev-spec Arazzo-first local executable feature planning" in content:
            return
        path.write_text(content.rstrip() + snippet, encoding="utf-8")
    else:
        path.write_text("# Agent instructions\n" + snippet, encoding="utf-8")
    info(f"Updated {path.relative_to(repo_root)}")


def command_install(args: argparse.Namespace) -> None:
    repo_root = Path(args.repo_root).resolve()
    repo_root.mkdir(parents=True, exist_ok=True)
    run_command = args.run_command or "uvx --from /path/to/dev-spec-arazzo/dev-spec devspec"
    (repo_root / ".dev-spec").mkdir(exist_ok=True)
    (repo_root / ".dev-spec" / "config.yaml").write_text(f"runCommand: {run_command!r}\nprofile: arazzo-first\n", encoding="utf-8")
    install_skills(repo_root, args.agent, args.short_install_command, args.overwrite, run_command)
    append_agents_guidance(repo_root, run_command)
    info("dev-spec skills installed.")


def command_init(args: argparse.Namespace) -> None:
    feature_dir = create_feature_pack(
        Path(args.repo_root).resolve(),
        feature_id=args.feature_id,
        title=args.title,
        service=args.service,
        stack=args.stack,
        database=args.database,
        include_redpanda=args.include_redpanda,
        include_temporal=args.include_temporal,
        include_job=args.include_job,
        base_url=args.base_url,
        output_root=args.output_root,
        force=args.force,
    )
    info(f"Created Arazzo-first feature pack: {feature_dir}")
    info(f"Run validate: devspec validate {feature_dir}")
    info(f"Run workflow: devspec run {feature_dir} --input {feature_dir / 'inputs' / 'happy-path.yaml'} --base-url {args.base_url}")


def command_validate(args: argparse.Namespace) -> None:
    validate_feature(Path(args.feature_dir))


def command_schemathesis(args: argparse.Namespace) -> None:
    run_schemathesis(Path(args.feature_dir), base_url=args.base_url, max_examples=args.max_examples, seed=args.seed)


def command_run(args: argparse.Namespace) -> None:
    target = Path(args.feature_dir_or_file)
    feature_dir = target if target.is_dir() else target.parents[1]
    if not args.skip_validate:
        validate_feature(feature_dir)
    if not args.skip_schemathesis:
        run_schemathesis(feature_dir, base_url=args.base_url, max_examples=args.max_examples, seed=args.seed)
    run_arazzo(Path(args.feature_dir_or_file), workflow_id=args.workflow, input_path=Path(args.input) if args.input else None, base_url=args.base_url)


def command_doctor(args: argparse.Namespace) -> None:
    tools = {
        "uv": "uvx runner",
        "python3": "Python runtime",
        "npx": "fallback runner for Redocly CLI",
        "redocly": "Redocly CLI if installed globally; otherwise npx fallback is used",
        "schemathesis": "Schemathesis CLI from the dev-spec uvx environment or PATH",
        "docker": "Docker for Redpanda/Testcontainers modes",
    }
    for tool, label in tools.items():
        found = shutil.which(tool)
        status = found if found else "missing"
        info(f"{tool:14} {status:48} {label}")
    try:
        info("Redocly command: " + " ".join(redocly_command()))
    except Exception as exc:
        info(f"Redocly command: unavailable ({exc})")
    info("devspec uses arazzo-exec for validate, schemathesis, and run commands.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="devspec", description="Arazzo-first local executable feature specs for AI agents")
    sub = parser.add_subparsers(dest="command", required=True)

    install = sub.add_parser("install", help="Install Claude/Codex skills into a repository")
    install.add_argument("--repo-root", default=".")
    install.add_argument("--agent", choices=["claude", "codex", "both"], default="both")
    install.add_argument("--short-install-command", action="store_true", help="Use /install, /plan etc. in Claude instead of /dev-spec-install")
    install.add_argument("--overwrite", action="store_true")
    install.add_argument("--run-command", default=None, help="Command that skills should use, e.g. 'uvx --from git+https://... devspec'")
    install.set_defaults(func=command_install)

    init = sub.add_parser("init", help="Create an Arazzo-first feature pack")
    init.add_argument("--repo-root", default=".")
    init.add_argument("--feature-id", required=True)
    init.add_argument("--title", required=True)
    init.add_argument("--service", required=True)
    init.add_argument("--stack", choices=["fastapi", "flask", "python"], default="fastapi")
    init.add_argument("--database", choices=["postgres", "mysql", "none"], default="postgres")
    init.add_argument("--include-redpanda", action="store_true")
    init.add_argument("--include-temporal", action="store_true")
    init.add_argument("--include-job", action="store_true")
    init.add_argument("--base-url", default="http://127.0.0.1:8000")
    init.add_argument("--output-root", default=".feature-checks")
    init.add_argument("--force", action="store_true")
    init.set_defaults(func=command_init)

    validate = sub.add_parser("validate", help="Validate OpenAPI, AsyncAPI, and Arazzo files with Redocly")
    validate.add_argument("feature_dir")
    validate.set_defaults(func=command_validate)

    st = sub.add_parser("schemathesis", help="Run OpenAPI generative smoke checks")
    st.add_argument("feature_dir")
    st.add_argument("--base-url")
    st.add_argument("--max-examples", type=int)
    st.add_argument("--seed", type=int)
    st.set_defaults(func=command_schemathesis)

    run = sub.add_parser("run", help="Validate contracts, run Schemathesis, then execute the Arazzo workflow")
    run.add_argument("feature_dir_or_file")
    run.add_argument("--workflow")
    run.add_argument("--input")
    run.add_argument("--base-url")
    run.add_argument("--max-examples", type=int)
    run.add_argument("--seed", type=int)
    run.add_argument("--skip-validate", action="store_true")
    run.add_argument("--skip-schemathesis", action="store_true")
    run.set_defaults(func=command_run)

    doctor = sub.add_parser("doctor", help="Check local tooling")
    doctor.set_defaults(func=command_doctor)
    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        args.func(args)
    except (DevSpecError, ArazzoExecError) as exc:
        print(f"devspec: error: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc


if __name__ == "__main__":
    main()
