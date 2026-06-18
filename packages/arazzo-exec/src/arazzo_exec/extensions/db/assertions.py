from __future__ import annotations

from dataclasses import dataclass

from arazzo_exec.core.errors import ArazzoExecutionError
from arazzo_exec.core.events import EventSeverity, ExecutionEvent
from arazzo_exec.core.execution import AssertionResult, StepExecutionRequest, StepResult
from arazzo_exec.core.extensions import StepAssertion

from .events import DbEventType, DbQueryCompletedPayload, DbQueryStartedPayload
from .executor import run_db_statement_for_request, statement_from_spec
from .spec import DbAssertSpec


@dataclass(frozen=True, slots=True)
class DbStepAssertion(StepAssertion):
    async def assert_after(self, request: StepExecutionRequest, spec: object, result: StepResult) -> AssertionResult:
        if not isinstance(spec, DbAssertSpec):
            raise ArazzoExecutionError("x-ae-db-assert spec did not load as DbAssertSpec")
        evaluator = request.evaluator(current_result=result)
        sql = statement_from_spec(spec)
        if not sql:
            raise ArazzoExecutionError("x-ae-db-assert requires sql, queryOne, queryMany, or execute")
        resolved_args = evaluator.evaluate(dict(spec.args))
        statement_kind = "query_many" if spec.query_many else "execute" if spec.execute else "query_one"
        await request.services.event_bus.emit(
            ExecutionEvent.create(
                run_id=request.run_state.run_id,
                type=DbEventType.DB_QUERY_STARTED,
                severity=EventSeverity.INFO,
                workflow_id=request.workflow.workflow_id,
                step_id=request.step.step_id,
                attempt=request.attempt_state.attempt,
                payload=DbQueryStartedPayload(connection=spec.connection, statement_kind=statement_kind),
            )
        )
        query_result = await run_db_statement_for_request(request, spec, str(sql), resolved_args, statement_kind)
        await request.services.event_bus.emit(
            ExecutionEvent.create(
                run_id=request.run_state.run_id,
                type=DbEventType.DB_QUERY_COMPLETED,
                severity=EventSeverity.INFO,
                workflow_id=request.workflow.workflow_id,
                step_id=request.step.step_id,
                attempt=request.attempt_state.attempt,
                payload=DbQueryCompletedPayload(connection=spec.connection, row_count=query_result.row_count),
            )
        )
        if not spec.expect:
            return AssertionResult(name=spec.name, success=True)
        for key, expected_expression in spec.expect.items():
            expected = evaluator.evaluate(expected_expression)
            actual = query_result.row.get(key) if query_result.row is not None else None
            if actual != expected:
                message = f"DB assertion failed for {key!r}: expected {expected!r}, got {actual!r}"
                await request.services.event_bus.emit(
                    ExecutionEvent.create(
                        run_id=request.run_state.run_id,
                        type=DbEventType.DB_ASSERTION_FAILED,
                        severity=EventSeverity.ERROR,
                        workflow_id=request.workflow.workflow_id,
                        step_id=request.step.step_id,
                        attempt=request.attempt_state.attempt,
                        payload={"name": spec.name, "message": message},
                    )
                )
                return AssertionResult(name=spec.name, success=False, message=message)
        await request.services.event_bus.emit(
            ExecutionEvent.create(
                run_id=request.run_state.run_id,
                type=DbEventType.DB_ASSERTION_PASSED,
                severity=EventSeverity.INFO,
                workflow_id=request.workflow.workflow_id,
                step_id=request.step.step_id,
                attempt=request.attempt_state.attempt,
                payload={"name": spec.name},
            )
        )
        return AssertionResult(name=spec.name, success=True)
