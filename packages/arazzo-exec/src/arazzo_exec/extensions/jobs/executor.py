from __future__ import annotations

import asyncio
import os
import subprocess
from pathlib import Path
from typing import Any

from arazzo_exec.core.errors import ArazzoExecutionError
from arazzo_exec.core.events import CoreEventType, EventSeverity, ExecutionEvent, SecurityDecisionPayload
from arazzo_exec.core.execution import StepExecutionRequest, StepResult
from arazzo_exec.core.extensions import StepExecutor

from .events import JobCompletedPayload, JobEventType, JobStartedPayload
from .spec import JobStepSpec


class JobStepExecutor(StepExecutor):
    async def execute(self, request: StepExecutionRequest, spec: object | None) -> StepResult:
        if not isinstance(spec, JobStepSpec):
            raise ArazzoExecutionError("x-ae-job spec did not load as JobStepSpec")
        evaluator = request.evaluator()
        command = tuple(str(item) for item in evaluator.evaluate(list(spec.command)))
        if not command:
            raise ArazzoExecutionError("x-ae-job.command is required")
        security_error = _job_security_error(command, timeout_ms=spec.timeout_ms, request=request)
        if security_error is not None:
            await request.services.event_bus.emit(
                ExecutionEvent.create(
                    run_id=request.run_state.run_id,
                    type=CoreEventType.SECURITY_DENIED,
                    severity=EventSeverity.ERROR,
                    workflow_id=request.workflow.workflow_id,
                    step_id=request.step.step_id,
                    attempt=request.attempt_state.attempt,
                    payload=SecurityDecisionPayload(decision="denied", reason=security_error),
                )
            )
            raise ArazzoExecutionError(security_error)
        policy = request.services.security_policy
        if policy.dry_run:
            await request.services.event_bus.emit(
                ExecutionEvent.create(
                    run_id=request.run_state.run_id,
                    type=CoreEventType.SECURITY_DRY_RUN,
                    severity=EventSeverity.INFO,
                    workflow_id=request.workflow.workflow_id,
                    step_id=request.step.step_id,
                    attempt=request.attempt_state.attempt,
                    payload=SecurityDecisionPayload(decision="dry_run", reason="Job command was not executed"),
                )
            )
            return StepResult.succeeded(
                request.step.step_id,
                outputs={"dryRun": True, "exitCode": 0, "command": list(command)},
                data={"dryRun": True, "command": list(command)},
                namespaces={"job": {"dryRun": True, "exitCode": 0, "stdout": "", "stderr": ""}},
            )
        env = os.environ.copy()
        env.update({str(key): str(value) for key, value in evaluator.evaluate(dict(spec.env)).items()})
        timeout_ms = spec.timeout_ms
        if policy.max_step_timeout_ms is not None:
            timeout_ms = min(timeout_ms, policy.max_step_timeout_ms)
        timeout = float(timeout_ms) / 1000.0
        cwd = request.document.path.parent if request.document.path else Path.cwd()
        await request.services.event_bus.emit(
            ExecutionEvent.create(
                run_id=request.run_state.run_id,
                type=JobEventType.JOB_STARTED,
                severity=EventSeverity.INFO,
                workflow_id=request.workflow.workflow_id,
                step_id=request.step.step_id,
                attempt=request.attempt_state.attempt,
                payload=JobStartedPayload(command=command),
            )
        )
        completed = await asyncio.to_thread(
            subprocess.run,
            list(command),
            cwd=str(cwd),
            env=env,
            timeout=timeout,
            text=True,
            capture_output=True,
            check=False,
        )
        await request.services.event_bus.emit(
            ExecutionEvent.create(
                run_id=request.run_state.run_id,
                type=JobEventType.JOB_COMPLETED,
                severity=EventSeverity.INFO,
                workflow_id=request.workflow.workflow_id,
                step_id=request.step.step_id,
                attempt=request.attempt_state.attempt,
                payload=JobCompletedPayload(exit_code=completed.returncode),
            )
        )
        return StepResult.succeeded(
            request.step.step_id,
            outputs={"exitCode": completed.returncode},
            data={"exitCode": completed.returncode, "stdout": completed.stdout, "stderr": completed.stderr},
            namespaces={"job": {"exitCode": completed.returncode, "stdout": completed.stdout, "stderr": completed.stderr}},
        )


def _job_security_error(command: tuple[str, ...], *, timeout_ms: int, request: StepExecutionRequest) -> str | None:
    policy = request.services.security_policy
    if not policy.allow_job_execution:
        return "Security policy denied local job execution"
    if policy.allowed_job_commands:
        executable = Path(command[0]).name
        allowed = {Path(item).name for item in policy.allowed_job_commands}
        if command[0] not in policy.allowed_job_commands and executable not in allowed:
            return f"Security policy denied job command: {command[0]}"
    if policy.max_step_timeout_ms is not None and timeout_ms > policy.max_step_timeout_ms:
        return f"Security policy denied job timeout {timeout_ms}ms > max_step_timeout_ms={policy.max_step_timeout_ms}"
    return None
