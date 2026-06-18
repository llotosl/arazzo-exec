from __future__ import annotations

from enum import StrEnum


class EventSeverity(StrEnum):
    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


class CoreEventType(StrEnum):
    RUN_STARTED = "run.started"
    RUN_COMPLETED = "run.completed"
    RUN_FAILED = "run.failed"

    WORKFLOW_STARTED = "workflow.started"
    WORKFLOW_COMPLETED = "workflow.completed"
    WORKFLOW_FAILED = "workflow.failed"

    STEP_SCHEDULED = "step.scheduled"
    STEP_STARTED = "step.started"
    STEP_COMPLETED = "step.completed"
    STEP_FAILED = "step.failed"
    STEP_RETRYING = "step.retrying"
    STEP_SKIPPED = "step.skipped"

    OPERATION_RESOLUTION_STARTED = "operation.resolution.started"
    OPERATION_RESOLVED = "operation.resolved"
    OPERATION_RESOLUTION_FAILED = "operation.resolution.failed"


    EXECUTOR_SELECTED = "executor.selected"

    ACTION_SELECTED = "action.selected"
    ACTION_GOTO = "action.goto"
    ACTION_RETRY = "action.retry"
    ACTION_END = "action.end"

    ASSERTION_STARTED = "assertion.started"
    ASSERTION_PASSED = "assertion.passed"
    ASSERTION_FAILED = "assertion.failed"

    EXTENSION_STARTED = "extension.started"
    EXTENSION_COMPLETED = "extension.completed"
    EXTENSION_FAILED = "extension.failed"

    RESOURCE_STARTING = "resource.starting"
    RESOURCE_STARTED = "resource.started"
    RESOURCE_STOPPING = "resource.stopping"
    RESOURCE_STOPPED = "resource.stopped"
    RESOURCE_FAILED = "resource.failed"

    HTTP_REQUEST = "http.request"
    HTTP_RESPONSE = "http.response"

    ASYNCAPI_MESSAGE_SENT = "asyncapi.message.sent"
    ASYNCAPI_MESSAGE_RECEIVED = "asyncapi.message.received"

    SECURITY_DENIED = "security.denied"
    SECURITY_DRY_RUN = "security.dry_run"
    ENV_MISSING = "env.missing"
