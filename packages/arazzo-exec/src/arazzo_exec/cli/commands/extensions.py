from __future__ import annotations

from arazzo_exec.cli.registry import build_cli_registry


def command_extensions(args) -> int:
    registry = build_cli_registry(args)
    print("extensions:")
    if not registry.manifests:
        print("  - none")
    for manifest in sorted(registry.manifests.values(), key=lambda item: item.name):
        keys = ", ".join(manifest.keys) if manifest.keys else "-"
        extra = manifest.package_extra or "core"
        print(f"  - {manifest.name} {manifest.version} [{extra}] keys: {keys}")
    print("operation resolvers:")
    for registration in sorted(registry.operation_resolvers.registrations, key=lambda item: item.name):
        kinds = ", ".join(registration.produced_kinds) if registration.produced_kinds else "-"
        print(f"  - {registration.name} via {registration.selector.describe()} -> {kinds}")
    print("executors:")
    for registration in sorted(registry.step_executor_registrations, key=lambda item: item.name):
        print(f"  - {registration.name} ({registration.kind}) via {registration.selector.describe()}")
    print("decorators:")
    for registration in sorted(registry.step_decorator_registrations, key=lambda item: item.name):
        print(f"  - {registration.name} via {registration.selector.describe()}")
    print("assertions:")
    for registration in sorted(registry.step_assertion_registrations, key=lambda item: item.name):
        print(f"  - {registration.name} via {registration.selector.describe()}")
    print("output mappers:")
    for registration in sorted(registry.output_mapper_registrations, key=lambda item: item.name):
        print(f"  - {registration.name} via {registration.selector.describe()}")
    return 0
