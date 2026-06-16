from __future__ import annotations

from dataclasses import dataclass

import yaml


@dataclass(frozen=True)
class FeatureMetadata:
    feature_id: str
    title: str
    slug: str
    service: str
    stack: str
    database: str
    include_redpanda: bool
    include_temporal: bool
    include_job: bool
    base_url: str


def y(data: dict) -> str:
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True)


def openapi_feature(meta: FeatureMetadata) -> str:
    return y({
        "openapi": "3.1.0",
        "info": {
            "title": f"{meta.service} feature REST contract for {meta.feature_id}",
            "version": "0.1.0",
            "summary": meta.title,
        },
        "servers": [{"url": meta.base_url}],
        "paths": {
            "/invoices/{invoiceId}/retry-charge": {
                "post": {
                    "operationId": "retryInvoiceCharge",
                    "summary": "Retry charge for an open invoice",
                    "parameters": [
                        {"name": "invoiceId", "in": "path", "required": True, "schema": {"type": "string", "pattern": "^inv_[0-9]{4}$"}},
                        {"name": "Idempotency-Key", "in": "header", "required": True, "schema": {"type": "string", "minLength": 8}},
                        {"name": "X-Correlation-Id", "in": "header", "required": False, "schema": {"type": "string", "minLength": 4}},
                    ],
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/RetryChargeRequest"},
                                "examples": {"accepted": {"value": {"idempotencyKey": "retry-inv-1001-attempt-1"}}},
                            }
                        },
                    },
                    "responses": {
                        "202": {
                            "description": "Retry accepted",
                            "content": {"application/json": {"schema": {"$ref": "#/components/schemas/RetryChargeAccepted"}, "examples": {"accepted": {"value": {"invoiceId": "inv_1001", "attemptId": "attempt_1001", "status": "accepted"}}}}},
                        },
                        "404": {"description": "Invoice not found", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ErrorEnvelope"}}}},
                        "409": {"description": "Invoice cannot be retried", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ErrorEnvelope"}, "examples": {"alreadyPaid": {"value": {"error": {"code": "INVOICE_ALREADY_PAID", "message": "Invoice is already paid."}}}}}}},
                    },
                }
            },
            "/invoices/{invoiceId}/charge-attempts/{attemptId}": {
                "get": {
                    "operationId": "getInvoiceChargeAttempt",
                    "summary": "Get charge attempt state",
                    "parameters": [
                        {"name": "invoiceId", "in": "path", "required": True, "schema": {"type": "string"}},
                        {"name": "attemptId", "in": "path", "required": True, "schema": {"type": "string"}},
                    ],
                    "responses": {
                        "200": {"description": "Charge attempt", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ChargeAttempt"}}}},
                        "404": {"description": "Not found", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ErrorEnvelope"}}}},
                    },
                }
            },
        },
        "components": {
            "schemas": {
                "RetryChargeRequest": {"type": "object", "additionalProperties": False, "required": ["idempotencyKey"], "properties": {"idempotencyKey": {"type": "string", "minLength": 8}}},
                "RetryChargeAccepted": {"type": "object", "additionalProperties": False, "required": ["invoiceId", "attemptId", "status"], "properties": {"invoiceId": {"type": "string"}, "attemptId": {"type": "string"}, "status": {"type": "string", "enum": ["accepted"]}}},
                "ChargeAttempt": {"type": "object", "additionalProperties": True, "required": ["invoiceId", "attemptId", "status"], "properties": {"invoiceId": {"type": "string"}, "attemptId": {"type": "string"}, "status": {"type": "string"}}},
                "ErrorEnvelope": {"type": "object", "additionalProperties": False, "required": ["error"], "properties": {"error": {"type": "object", "additionalProperties": False, "required": ["code", "message"], "properties": {"code": {"type": "string"}, "message": {"type": "string"}}}}},
            }
        },
    })


def asyncapi_feature(meta: FeatureMetadata) -> str:
    return y({
        "asyncapi": "3.0.0",
        "info": {"title": f"{meta.service} feature events for {meta.feature_id}", "version": "0.1.0"},
        "defaultContentType": "application/json",
        "servers": {"localRedpanda": {"host": "localhost:19092", "protocol": "kafka", "protocolVersion": "3.6"}},
        "channels": {"invoiceChargeRequested": {"address": "billing.invoice_charge_requested.v1", "messages": {"invoiceChargeRequested": {"$ref": "#/components/messages/InvoiceChargeRequested"}}}},
        "operations": {"receiveInvoiceChargeRequested": {"action": "receive", "channel": {"$ref": "#/channels/invoiceChargeRequested"}, "messages": [{"$ref": "#/channels/invoiceChargeRequested/messages/invoiceChargeRequested"}]}},
        "components": {"messages": {"InvoiceChargeRequested": {"name": "InvoiceChargeRequested", "title": "Invoice charge requested", "contentType": "application/json", "headers": {"type": "object", "additionalProperties": False, "required": ["correlationId"], "properties": {"correlationId": {"type": "string"}}}, "payload": {"type": "object", "additionalProperties": False, "required": ["eventId", "eventType", "invoiceId", "attemptId", "customerId", "amountCents", "currency", "occurredAt"], "properties": {"eventId": {"type": "string"}, "eventType": {"type": "string", "const": "billing.invoice_charge_requested.v1"}, "invoiceId": {"type": "string"}, "attemptId": {"type": "string"}, "customerId": {"type": "string"}, "amountCents": {"type": "integer", "minimum": 1}, "currency": {"type": "string", "enum": ["USD", "EUR", "PLN"]}, "occurredAt": {"type": "string", "format": "date-time"}}}, "examples": [{"name": "retryChargeAccepted", "headers": {"correlationId": "corr_1001"}, "payload": {"eventId": "evt_1001", "eventType": "billing.invoice_charge_requested.v1", "invoiceId": "inv_1001", "attemptId": "attempt_1001", "customerId": "cust_1001", "amountCents": 1299, "currency": "EUR", "occurredAt": "2026-06-15T10:30:00Z"}}]}}},
    })


def arazzo_feature(meta: FeatureMetadata) -> str:
    steps: list[dict] = [
        {
            "stepId": "retryCharge",
            "description": "Request retry charge through public HTTP API.",
            "operationId": "$sourceDescriptions.billingHttp.retryInvoiceCharge",
            "parameters": [
                {"name": "invoiceId", "in": "path", "value": "$inputs.invoiceId"},
                {"name": "Idempotency-Key", "in": "header", "value": "$inputs.idempotencyKey"},
                {"name": "X-Correlation-Id", "in": "header", "value": "$inputs.correlationId"},
            ],
            "requestBody": {"contentType": "application/json", "payload": {"idempotencyKey": "$inputs.idempotencyKey"}},
            "successCriteria": [
                {"condition": "$statusCode == 202"},
                {"context": "$response.body", "condition": "$[?(@.invoiceId == 'inv_1001')]", "type": "jsonpath"},
                {"context": "$response.body", "condition": "$[?(@.status == 'accepted')]", "type": "jsonpath"},
            ],
            "outputs": {"attemptId": "$response.body#/attemptId"},
        }
    ]
    if meta.include_redpanda:
        steps.append({
            "stepId": "expectChargeRequestedEvent",
            "description": "Observe charge-request event in Redpanda/Kafka-compatible topic.",
            "operationId": "$sourceDescriptions.billingEvents.receiveInvoiceChargeRequested",
            "action": "receive",
            "correlationId": "$inputs.correlationId",
            "dependsOn": ["retryCharge"],
            "timeout": 10000,
            "successCriteria": [
                {"context": "$message.payload", "condition": "$[?(@.invoiceId == 'inv_1001')]", "type": "jsonpath"},
                {"context": "$message.payload", "condition": "$[?(@.eventType == 'billing.invoice_charge_requested.v1')]", "type": "jsonpath"},
            ],
            "outputs": {"eventId": "$message.payload#/eventId"},
        })
    if meta.include_temporal:
        steps.append({
            "stepId": "runAuthorizePaymentActivity",
            "description": "Run changed Temporal Activity as a contract check.",
            "dependsOn": ["retryCharge"],
            "x-devspec-temporal": {
                "action": "runActivity",
                "activity": "your_project.billing.activities:authorize_payment",
                "input": {"invoiceId": "$inputs.invoiceId", "attemptId": "$steps.retryCharge.outputs.attemptId", "amountCents": "$inputs.amountCents", "currency": "$inputs.currency"},
                "timeoutMs": 10000,
            },
            "x-devspec-successCriteria": [{"actual": "$temporal.result.status", "equals": "authorized"}],
        })
        steps.append({
            "stepId": "runChargeWorkflow",
            "description": "Run changed Temporal Workflow through local Temporal test environment or existing server.",
            "dependsOn": ["runAuthorizePaymentActivity"],
            "x-devspec-temporal": {
                "action": "runWorkflow",
                "workflow": "your_project.billing.workflows:ChargeInvoiceWorkflow",
                "taskQueue": "billing-charge-test",
                "workflowId": "charge-inv-1001-attempt-1001",
                "input": {"invoiceId": "$inputs.invoiceId", "attemptId": "$steps.retryCharge.outputs.attemptId", "amountCents": "$inputs.amountCents", "currency": "$inputs.currency"},
                "timeoutMs": 30000,
            },
            "x-devspec-successCriteria": [{"actual": "$temporal.result.status", "equals": "charged"}],
            "x-devspec-outputs": {"providerReference": "$temporal.result.providerReference"},
        })
    steps.append({
        "stepId": "assertChargeAttemptPersisted",
        "description": "Optional DB observation probe for side effects.",
        "dependsOn": [steps[-1]["stepId"]],
        "x-devspec-db": {"action": "queryOne", "sql": "SELECT invoice_id, attempt_id, status FROM invoice_charge_attempts WHERE invoice_id = :invoiceId AND attempt_id = :attemptId"},
        "x-devspec-parameters": {"invoiceId": "$inputs.invoiceId", "attemptId": "$steps.retryCharge.outputs.attemptId"},
        "x-devspec-successCriteria": [{"actual": "$db.row.status", "isNotNull": True}],
    })
    if meta.include_job:
        steps.append({
            "stepId": "runExpireOverdueInvoicesJob",
            "description": "Run periodic job entrypoint locally and check that it is idempotent.",
            "x-devspec-job": {"command": ["python", "-m", "your_project.billing.jobs.expire_overdue_invoices"], "timeoutMs": 60000, "env": {"FROZEN_TIME": "2026-06-15T00:00:00Z"}},
            "x-devspec-successCriteria": [{"context": "$job.exitCode", "condition": "$ == 0", "type": "simple"}],
        })
    return y({
        "arazzo": "1.1.0",
        "info": {"title": f"{meta.feature_id}: {meta.title}", "version": "0.1.0", "summary": "Local executable feature specification."},
        "sourceDescriptions": [
            {"name": "billingHttp", "url": "../contracts/openapi.feature.yaml", "type": "openapi"},
            {"name": "billingEvents", "url": "../contracts/asyncapi.feature.yaml", "type": "asyncapi"},
        ],
        "x-devspec-runtime": {
            "mode": "external",
            "baseUrl": meta.base_url,
            "testcontainers": {"enabled": False, "postgresImage": "postgres:16-alpine", "mysqlImage": "mysql:8.4", "redpandaImage": "docker.redpanda.com/redpandadata/redpanda:v25.3.15"},
            "redpanda": {"bootstrapServersEnv": "DEV_SPEC_REDPANDA_BOOTSTRAP_SERVERS", "defaultBootstrapServers": "localhost:19092", "consumerGroup": f"devspec-{meta.slug}"},
            "database": {"kind": meta.database, "dsnEnv": "DEV_SPEC_DATABASE_URL"},
            "temporal": {"mode": "existing", "addressEnv": "DEV_SPEC_TEMPORAL_ADDRESS", "defaultAddress": "localhost:7233", "namespaceEnv": "DEV_SPEC_TEMPORAL_NAMESPACE", "defaultNamespace": "default"},
        },
        "x-devspec-schemathesis": {"enabled": True, "maxExamples": 20, "seed": 417, "operations": ["retryInvoiceCharge", "getInvoiceChargeAttempt"]},
        "workflows": [{"workflowId": "retryInvoiceChargeHappyPath", "summary": "Open invoice can be retried and side effects are observable.", "inputs": {"type": "object", "required": ["invoiceId", "customerId", "amountCents", "currency", "idempotencyKey", "correlationId"], "properties": {"invoiceId": {"type": "string"}, "customerId": {"type": "string"}, "amountCents": {"type": "integer"}, "currency": {"type": "string"}, "idempotencyKey": {"type": "string"}, "correlationId": {"type": "string"}}}, "steps": steps, "outputs": {"attemptId": "$steps.retryCharge.outputs.attemptId"}}],
    })


def input_happy_path() -> str:
    return y({"invoiceId": "inv_1001", "customerId": "cust_1001", "amountCents": 1299, "currency": "EUR", "idempotencyKey": "retry-inv-1001-attempt-1", "correlationId": "corr_1001"})


def redocly_config() -> str:
    return y({"extends": ["minimal"], "arazzo1Rules": {"sourceDescription-name-unique": "warn", "respect-supported-versions": "warn"}})


def redpanda_compose() -> str:
    return """
services:
  redpanda:
    image: docker.redpanda.com/redpandadata/redpanda:v25.3.15
    command:
      - redpanda
      - start
      - --overprovisioned
      - --smp
      - "1"
      - --memory
      - 512M
      - --reserve-memory
      - 0M
      - --node-id
      - "0"
      - --check=false
      - --kafka-addr
      - PLAINTEXT://0.0.0.0:9092,OUTSIDE://0.0.0.0:19092
      - --advertise-kafka-addr
      - PLAINTEXT://redpanda:9092,OUTSIDE://localhost:19092
    ports:
      - "19092:19092"
    healthcheck:
      test: ["CMD-SHELL", "rpk cluster health --brokers localhost:9092 | grep -E 'Healthy|true' || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 20
""".lstrip()
