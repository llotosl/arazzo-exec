from __future__ import annotations

from argparse import ArgumentParser, Namespace

from arazzo_exec.core.extensions import register_entry_point_extensions, register_extension_references
from arazzo_exec.extensions import build_default_registry, build_kafka_registry


def add_registry_arguments(parser: ArgumentParser) -> None:
    parser.add_argument(
        "--extension",
        action="append",
        default=[],
        metavar="MODULE:OBJECT",
        help="Load a custom ArazzoExtension class, instance, or factory. Can be repeated.",
    )
    parser.add_argument(
        "--discover-extensions",
        action="store_true",
        help="Load installed Python entry points from the arazzo_exec.extensions group.",
    )
    parser.add_argument(
        "--kafka",
        action="store_true",
        help="Register the Kafka AsyncAPI executor in addition to default extensions.",
    )


def build_cli_registry(args: Namespace):
    registry = build_kafka_registry() if getattr(args, "kafka", False) else build_default_registry()
    if getattr(args, "discover_extensions", False):
        register_entry_point_extensions(registry)
    references = tuple(getattr(args, "extension", ()) or ())
    if references:
        register_extension_references(registry, references)
    return registry
