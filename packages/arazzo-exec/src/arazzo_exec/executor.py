from __future__ import annotations

import asyncio
import importlib
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

import httpx
from jsonpath_ng.ext import parse as parse_jsonpath

from .redpanda import read_json
from .utils import ArazzoExecError, find_feature_arazzo, info, load_json, load_yaml


class ExecutionContext:
    def __init__(self, *, inputs: dict[str, Any], runtime: dict[str, Any], feature_dir: Path):
        self.inputs = inputs
        self.runtime = runtime
        self.feature_dir = feature_dir
        self.steps: dict[str, dict[str, Any]] = {}
        self.current: dict[str, Any] = {}

    def get(self, path: str) -> Any:
        if path.startswith("$inputs."):
            return _deep_get(self.inputs, path[len("$inputs."):].split("."))
        if path.startswith("$steps."):
            rest = path[len("$steps."):]
            step_id, _, suffix = rest.partition(".")
            step_data = self.steps.get(step_id, {})
            if suffix == "outputs":
                return step_data.get("outputs", {})
            if suffix.startswith("outputs."):
                return _deep_get(step_data.get("outputs", {}), suffix[len("outputs."):].split("."))
            return _deep_get(step_data, suffix.split("."))
        if path.startswith("$response.body#"):
            return _json_pointer(self.current.get("response", {}).get("body"), path[len("$response.body#"):])
        if path == "$response.body":
            return self.current.get("response", {}).get("body")
        if path.startswith("$response.body."):
            return _deep_get(self.current.get("response", {}).get("body"), path[len("$response.body."):].split("."))
        if path == "$statusCode":
            return self.current.get("statusCode")
        if path.startswith("$message.payload#"):
            return _json_pointer(self.current.get("message", {}).get("payload"), path[len("$message.payload#"):])
        if path == "$message.payload":
            return self.current.get("message", {}).get("payload")
        if path.startswith("$message.payload."):
            return _deep_get(self.current.get("message", {}).get("payload"), path[len("$message.payload."):].split("."))
        if path.startswith("$temporal.result#"):
            return _json_pointer(self.current.get("temporal", {}).get("result"), path[len("$temporal.result#"):])
        if path == "$temporal.result":
            return self.current.get("temporal", {}).get("result")
        if path.startswith("$temporal.result."):
            return _deep_get(self.current.get("temporal", {}).get("result"), path[len("$temporal.result."):].split("."))
        if path == "$db.row":
            return self.current.get("db", {}).get("row")
        if path.startswith("$db.row."):
            return _deep_get(self.current.get("db", {}).get("row"), path[len("$db.row."):].split("."))
        if path == "$job.exitCode":
            return self.current.get("job", {}).get("exitCode")
        return path

    def resolve(self, value: Any) -> Any:
        if isinstance(value, str):
            if value.startswith("$"):
                return self.get(value)
            return _substitute_inline(value, self)
        if isinstance(value, list):
            return [self.resolve(item) for item in value]
        if isinstance(value, dict):
            return {key: self.resolve(item) for key, item in value.items()}
        return value


def _deep_get(data: Any, keys: list[str]) -> Any:
    current = data
    for key in keys:
        if key == "":
            continue
        if isinstance(current, dict):
            current = current[key]
        else:
            current = getattr(current, key)
    return current


def _json_pointer(data: Any, pointer: str) -> Any:
    if pointer in {"", "/"}:
        return data
    current = data
    for part in pointer.strip("/").split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        if isinstance(current, list):
            current = current[int(part)]
        else:
            current = current[part]
    return current


def _substitute_inline(text: str, ctx: ExecutionContext) -> str:
    def replace(match: re.Match[str]) -> str:
        expr = match.group(1)
        value = ctx.get(expr)
        return str(value)
    return re.sub(r"\{([^{}]+)\}", replace, text)


def _load_input(path: Path | None) -> dict[str, Any]:
    if path is None:
        return {}
    if path.suffix.lower() == ".json":
        data = load_json(path)
    else:
        data = load_yaml(path)
    if not isinstance(data, dict):
        raise ArazzoExecError("Input file must contain an object")
    return data


def _load_sources(arazzo_path: Path, document: dict[str, Any]) -> dict[str, dict[str, Any]]:
    sources: dict[str, dict[str, Any]] = {}
    for source in document.get("sourceDescriptions", []):
        if not isinstance(source, dict):
            continue
        name = source["name"]
        url = source["url"]
        path = (arazzo_path.parent / url).resolve()
        sources[name] = {"meta": source, "path": path}
    return sources


def _source_document(source: dict[str, Any]) -> dict[str, Any]:
    document = source.get("document")
    if not isinstance(document, dict):
        document = load_yaml(source["path"])
        source["document"] = document
    return document


def _find_openapi_operation(openapi: dict[str, Any], operation_id: str) -> tuple[str, str, dict[str, Any]]:
    paths = openapi.get("paths", {})
    for path, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue
        for method, operation in path_item.items():
            if method.lower() in {"get", "post", "put", "patch", "delete"} and isinstance(operation, dict):
                if operation.get("operationId") == operation_id:
                    return method.upper(), path, operation
    raise ArazzoExecError(f"OpenAPI operationId not found: {operation_id}")


def _resolve_source_operation(ref: str) -> tuple[str, str]:
    if not ref.startswith("$sourceDescriptions."):
        raise ArazzoExecError(f"Only sourceDescription operation refs are supported: {ref}")
    rest = ref[len("$sourceDescriptions."):]
    source_name, _, operation_name = rest.partition(".")
    if not source_name or not operation_name:
        raise ArazzoExecError(f"Invalid sourceDescription operation ref: {ref}")
    return source_name, operation_name


def _eval_criteria(criteria: list[dict[str, Any]], ctx: ExecutionContext) -> None:
    for criterion in criteria:
        condition = str(criterion.get("condition", "")).strip()
        ctype = criterion.get("type")

        # Preferred x-ae style for extension steps:
        #   actual: $temporal.result.status
        #   equals: charged
        if "actual" in criterion:
            actual = ctx.resolve(criterion["actual"])
            if "equals" in criterion:
                expected = ctx.resolve(criterion["equals"])
                if actual != expected:
                    raise ArazzoExecError(f"Expected {criterion['actual']} == {expected!r}, got {actual!r}")
                continue
            if "notEquals" in criterion:
                unexpected = ctx.resolve(criterion["notEquals"])
                if actual == unexpected:
                    raise ArazzoExecError(f"Expected {criterion['actual']} != {unexpected!r}")
                continue
            if "contains" in criterion:
                expected_item = ctx.resolve(criterion["contains"])
                if expected_item not in actual:
                    raise ArazzoExecError(f"Expected {criterion['actual']} to contain {expected_item!r}, got {actual!r}")
                continue
            if "matches" in criterion:
                pattern = str(ctx.resolve(criterion["matches"]))
                if re.fullmatch(pattern, str(actual)) is None:
                    raise ArazzoExecError(f"Expected {criterion['actual']} to match {pattern!r}, got {actual!r}")
                continue
            if criterion.get("exists") is True:
                if actual is None:
                    raise ArazzoExecError(f"Expected {criterion['actual']} to exist")
                continue
            if criterion.get("isNull") is True:
                if actual is not None:
                    raise ArazzoExecError(f"Expected {criterion['actual']} to be null, got {actual!r}")
                continue
            if criterion.get("isNotNull") is True:
                if actual is None:
                    raise ArazzoExecError(f"Expected {criterion['actual']} to be non-null")
                continue

        if condition.startswith("$statusCode"):
            match = re.fullmatch(r"\$statusCode\s*==\s*(\d+)", condition)
            if not match:
                raise ArazzoExecError(f"Unsupported status criterion: {condition}")
            expected = int(match.group(1))
            actual = ctx.current.get("statusCode")
            if actual != expected:
                raise ArazzoExecError(f"Expected status {expected}, got {actual}")
            continue
        if ctype == "simple" and condition == "$ == 0":
            value = ctx.get(str(criterion.get("context", "$job.exitCode")))
            if value != 0:
                raise ArazzoExecError(f"Expected zero value for criterion, got {value!r}")
            continue
        context_expr = criterion.get("context")
        if context_expr:
            data = ctx.get(str(context_expr))
            if ctype == "jsonpath" or condition.startswith("$"):
                matches = [match.value for match in parse_jsonpath(condition).find(data)]
                if not matches:
                    raise ArazzoExecError(f"JSONPath criterion did not match: {condition} on {data!r}")
                continue
        raise ArazzoExecError(f"Unsupported success criterion: {criterion}")


def _collect_outputs(outputs: dict[str, Any], ctx: ExecutionContext) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for name, expression in outputs.items():
        result[name] = ctx.resolve(expression)
    return result


def _execute_http_step(step: dict[str, Any], ctx: ExecutionContext, sources: dict[str, dict[str, Any]], base_url: str) -> dict[str, Any]:
    source_name, operation_name = _resolve_source_operation(step["operationId"])
    source = sources[source_name]
    method, path_template, _operation = _find_openapi_operation(_source_document(source), operation_name)
    headers: dict[str, str] = {}
    query: dict[str, Any] = {}
    path = path_template
    for parameter in step.get("parameters", []):
        name = parameter["name"]
        location = parameter.get("in")
        value = ctx.resolve(parameter.get("value"))
        if location == "path":
            path = path.replace("{" + name + "}", str(value))
        elif location == "header":
            headers[name] = str(value)
        elif location == "query":
            query[name] = value
    body = None
    if "requestBody" in step:
        request_body = step.get("requestBody", {})
        if isinstance(request_body, dict):
            body = ctx.resolve(request_body.get("payload", {}))
            if request_body.get("contentType"):
                headers.setdefault("Content-Type", str(request_body["contentType"]))
    url = base_url.rstrip("/") + path
    info(f"HTTP {method} {url}")
    with httpx.Client(timeout=30) as client:
        try:
            response = client.request(method, url, headers=headers, params=query, json=body)
        except httpx.HTTPError as exc:
            raise ArazzoExecError(f"HTTP step failed for {method} {url}: {exc}") from exc
    try:
        response_body: Any = response.json()
    except Exception:
        response_body = response.text
    ctx.current = {"statusCode": response.status_code, "response": {"body": response_body, "headers": dict(response.headers)}}
    _eval_criteria(step.get("successCriteria", []), ctx)
    return _collect_outputs(step.get("outputs", {}), ctx)


def _asyncapi_topic(sources: dict[str, dict[str, Any]], source_name: str, operation_name: str) -> str:
    asyncapi = _source_document(sources[source_name])
    operation = asyncapi.get("operations", {}).get(operation_name)
    if not operation:
        raise ArazzoExecError(f"AsyncAPI operation not found: {operation_name}")
    channel_ref = operation.get("channel", {}).get("$ref")
    if not channel_ref or not channel_ref.startswith("#/channels/"):
        raise ArazzoExecError(f"Unsupported AsyncAPI channel ref for operation {operation_name}")
    channel_name = channel_ref.split("/")[-1]
    channel = asyncapi.get("channels", {}).get(channel_name, {})
    topic = channel.get("address")
    if not topic:
        raise ArazzoExecError(f"AsyncAPI channel {channel_name} does not have address")
    return str(topic)


def _execute_asyncapi_receive(step: dict[str, Any], ctx: ExecutionContext, sources: dict[str, dict[str, Any]]) -> dict[str, Any]:
    source_name, operation_name = _resolve_source_operation(step["operationId"])
    topic = _asyncapi_topic(sources, source_name, operation_name)
    runtime = ctx.runtime.get("redpanda", {}) if isinstance(ctx.runtime.get("redpanda"), dict) else {}
    bootstrap = os.environ.get(runtime.get("bootstrapServersEnv", "AE_REDPANDA_BOOTSTRAP_SERVERS"), runtime.get("defaultBootstrapServers", "localhost:19092"))
    group_id = runtime.get("consumerGroup", "arazzo-exec")
    timeout_seconds = float(step.get("timeout", 10000)) / 1000.0
    expected_correlation = ctx.resolve(step.get("correlationId")) if step.get("correlationId") else None

    def predicate(message: Any) -> bool:
        if expected_correlation is None:
            return True
        return message.headers.get("correlationId") == expected_correlation or str(message.payload).find(str(expected_correlation)) >= 0

    info(f"Redpanda receive topic={topic} bootstrap={bootstrap}")
    message = read_json(bootstrap_servers=bootstrap, topic=topic, group_id=group_id, timeout_seconds=timeout_seconds, predicate=predicate)
    ctx.current = {"message": {"payload": message.payload, "headers": message.headers, "topic": message.topic}}
    _eval_criteria(step.get("successCriteria", []), ctx)
    return _collect_outputs(step.get("outputs", {}), ctx)


def _import_ref(ref: str) -> Any:
    module_name, _, attr = ref.partition(":")
    if not module_name or not attr:
        raise ArazzoExecError(f"Expected import reference in module:attribute form, got {ref!r}")
    module = importlib.import_module(module_name)
    return getattr(module, attr)


async def _run_temporal_async(spec: dict[str, Any], ctx: ExecutionContext) -> Any:
    try:
        from temporalio.testing import ActivityEnvironment, WorkflowEnvironment  # type: ignore
        from temporalio.worker import Worker  # type: ignore
    except Exception as exc:  # pragma: no cover
        raise ArazzoExecError("Temporal steps require temporalio. Install arazzo-exec with the [temporal] or [all] extra.") from exc
    action = spec.get("action")
    timeout_seconds = float(spec.get("timeoutMs", 30000)) / 1000.0
    if action == "runActivity":
        activity = _import_ref(str(spec["activity"]))
        env = ActivityEnvironment()
        if "args" in spec:
            args = ctx.resolve(spec.get("args", []))
            if not isinstance(args, list):
                raise ArazzoExecError("x-ae-temporal.args must be a list")
            coro = env.run(activity, *args)
        else:
            input_value = ctx.resolve(spec.get("input", {}))
            coro = env.run(activity, input_value)
        return await asyncio.wait_for(coro, timeout=timeout_seconds)
    if action == "runWorkflow":
        workflow = _import_ref(str(spec["workflow"]))
        task_queue = str(ctx.resolve(spec.get("taskQueue", "arazzo-temporal-test")))
        workflow_id = str(ctx.resolve(spec.get("workflowId", "arazzo-workflow")))
        activity_refs = spec.get("activities", []) or []
        activities = [_import_ref(str(ref)) for ref in activity_refs]
        if "args" in spec:
            args = ctx.resolve(spec.get("args", []))
            if not isinstance(args, list):
                raise ArazzoExecError("x-ae-temporal.args must be a list")
        else:
            args = [ctx.resolve(spec.get("input", {}))]
        async with await WorkflowEnvironment.start_time_skipping() as env:
            async with Worker(env.client, task_queue=task_queue, workflows=[workflow], activities=activities):
                coro = env.client.execute_workflow(workflow.run, *args, id=workflow_id, task_queue=task_queue)
                return await asyncio.wait_for(coro, timeout=timeout_seconds)
    raise ArazzoExecError(f"Unsupported x-ae-temporal action: {action}")


def _execute_temporal_step(step: dict[str, Any], ctx: ExecutionContext) -> dict[str, Any]:
    result = asyncio.run(_run_temporal_async(step["x-ae-temporal"], ctx))
    if hasattr(result, "model_dump"):
        result = result.model_dump()
    elif not isinstance(result, (dict, list, str, int, float, bool, type(None))):
        result = getattr(result, "__dict__", result)
    ctx.current = {"temporal": {"result": result}}
    _eval_criteria(step.get("x-ae-successCriteria", []), ctx)
    return _collect_outputs(step.get("x-ae-outputs", {}), ctx)


def _execute_db_step(step: dict[str, Any], ctx: ExecutionContext) -> dict[str, Any]:
    from urllib.parse import urlparse

    spec = step["x-ae-db"]
    runtime_database = ctx.runtime.get("database", {}) if isinstance(ctx.runtime.get("database"), dict) else {}
    dsn_env = str(spec.get("dsnEnv") or runtime_database.get("dsnEnv") or "AE_DATABASE_URL")
    dsn = os.environ.get(dsn_env) or spec.get("dsn") or runtime_database.get("dsn")
    if not dsn:
        raise ArazzoExecError(f"DB step requires {dsn_env} environment variable or x-ae-db.dsn")
    dsn = str(dsn)
    sql = str(spec["sql"])
    params = ctx.resolve(step.get("x-ae-parameters", {}))
    ordered: list[Any] = []
    sql_exec = re.sub(r":([a-zA-Z_][a-zA-Z0-9_]*)", lambda m: ordered.append(params[m.group(1)]) or "%s", sql)
    # Lightweight implementation: prefer psycopg for Postgres DSNs and pymysql for MySQL DSNs.
    if dsn.startswith(("postgres://", "postgresql://")):
        import psycopg  # type: ignore
        with psycopg.connect(dsn) as conn:
            with conn.cursor() as cur:
                cur.execute(sql_exec, ordered)
                row = cur.fetchone()
                columns = [desc.name for desc in cur.description] if cur.description else []
    elif dsn.startswith(("mysql://", "mysql+pymysql://")):
        import pymysql  # type: ignore
        parsed = urlparse(dsn.replace("mysql+pymysql://", "mysql://", 1))
        conn = pymysql.connect(
            host=parsed.hostname or "localhost",
            port=parsed.port or 3306,
            user=parsed.username or "root",
            password=parsed.password or "",
            database=parsed.path.lstrip("/") or None,
            charset="utf8mb4",
            autocommit=True,
        )
        try:
            with conn.cursor() as cur:
                cur.execute(sql_exec, ordered)
                row = cur.fetchone()
                columns = [desc[0] for desc in cur.description] if cur.description else []
        finally:
            conn.close()
    else:
        raise ArazzoExecError(f"Unsupported database DSN: {dsn}")
    row_dict = dict(zip(columns, row)) if row is not None else None
    ctx.current = {"db": {"row": row_dict}}
    _eval_criteria(step.get("x-ae-successCriteria", []), ctx)
    return _collect_outputs(step.get("x-ae-outputs", {}), ctx)


def _execute_job_step(step: dict[str, Any], ctx: ExecutionContext, feature_dir: Path) -> dict[str, Any]:
    spec = step["x-ae-job"]
    command = [str(item) for item in ctx.resolve(spec.get("command", []))]
    if not command:
        raise ArazzoExecError("x-ae-job.command is required")
    env = os.environ.copy()
    env.update({str(k): str(v) for k, v in ctx.resolve(spec.get("env", {})).items()})
    timeout = float(spec.get("timeoutMs", 60000)) / 1000.0
    info("JOB " + " ".join(command))
    completed = subprocess.run(command, cwd=feature_dir.parents[1], env=env, timeout=timeout, text=True)
    ctx.current = {"job": {"exitCode": completed.returncode}}
    _eval_criteria(step.get("x-ae-successCriteria", []), ctx)
    return {}


def run_arazzo(feature_dir_or_file: Path, *, workflow_id: str | None = None, input_path: Path | None = None, base_url: str | None = None) -> None:
    if feature_dir_or_file.is_dir():
        feature_dir = feature_dir_or_file.resolve()
        arazzo_path = find_feature_arazzo(feature_dir)
    else:
        arazzo_path = feature_dir_or_file.resolve()
        feature_dir = arazzo_path.parents[1]
    document = load_yaml(arazzo_path)
    inputs = _load_input(input_path)
    runtime = document.get("x-ae-runtime", {}) if isinstance(document.get("x-ae-runtime"), dict) else {}
    if base_url:
        runtime["baseUrl"] = base_url
    sources = _load_sources(arazzo_path, document)
    workflows = document.get("workflows", [])
    if not workflows:
        raise ArazzoExecError("Arazzo document does not contain workflows")
    workflow = None
    for item in workflows:
        if workflow_id is None or item.get("workflowId") == workflow_id:
            workflow = item
            break
    if workflow is None:
        raise ArazzoExecError(f"Workflow not found: {workflow_id}")
    ctx = ExecutionContext(inputs=inputs, runtime=runtime, feature_dir=feature_dir)
    default_base_url = str(runtime.get("baseUrl") or os.environ.get("AE_BASE_URL") or "")
    for step in workflow.get("steps", []):
        step_id = step.get("stepId", "<unnamed>")
        info(f"\n== Step: {step_id} ==")
        if "operationId" in step and step.get("action") == "receive":
            outputs = _execute_asyncapi_receive(step, ctx, sources)
        elif "operationId" in step:
            if not default_base_url:
                raise ArazzoExecError("base-url is required for HTTP steps")
            outputs = _execute_http_step(step, ctx, sources, default_base_url)
        elif "x-ae-temporal" in step:
            outputs = _execute_temporal_step(step, ctx)
        elif "x-ae-db" in step:
            outputs = _execute_db_step(step, ctx)
        elif "x-ae-job" in step:
            outputs = _execute_job_step(step, ctx, feature_dir)
        else:
            raise ArazzoExecError(f"Unsupported step: {step_id}")
        ctx.steps[step_id] = {"outputs": outputs}
        info(f"Step passed: {step_id}")
    info("\nArazzo workflow completed successfully.")
