package com.ocrweb.controlplane.archive.service;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.ocrweb.controlplane.archive.domain.ReworkTaskEntity;
import com.ocrweb.controlplane.config.AiServiceProperties;
import com.ocrweb.controlplane.config.InternalApiProperties;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;
import org.springframework.web.server.ResponseStatusException;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.UUID;

@Service
public class ArchiveWorkflowClient {
    private final AiServiceProperties aiServiceProperties;
    private final InternalApiProperties internalApiProperties;
    private final ObjectMapper objectMapper;
    private final HttpClient httpClient;

    public ArchiveWorkflowClient(
            AiServiceProperties aiServiceProperties,
            InternalApiProperties internalApiProperties,
            ObjectMapper objectMapper
    ) {
        this.aiServiceProperties = aiServiceProperties;
        this.internalApiProperties = internalApiProperties;
        this.objectMapper = objectMapper;
        this.httpClient = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(Math.max(1, aiServiceProperties.getConnectTimeoutSeconds())))
                .build();
    }

    public ReworkWorkflowResponse startRework(ReworkTaskEntity task) {
        ObjectNode payload = objectMapper.createObjectNode();
        payload.put("request_id", UUID.randomUUID().toString());
        payload.put("batch_id", safe(task.getBatchId(), ""));
        payload.put("tenant_id", safe(task.getTenantId(), "default"));
        payload.put("rework_task_id", safe(task.getReworkTaskId(), ""));
        payload.put("rework_level", safe(task.getReworkLevel(), "partial"));

        JsonNode affectedScope = task.getAffectedScopeJson();
        payload.set(
                "affected_scope",
                affectedScope != null && affectedScope.isObject() ? affectedScope.deepCopy() : objectMapper.createObjectNode()
        );

        String resumeFromCheckpoint = affectedScope == null ? "" : safe(affectedScope.path("resume_from_checkpoint").asText(""), "");
        if (StringUtils.hasText(resumeFromCheckpoint)) {
            payload.put("resume_from_checkpoint", resumeFromCheckpoint);
        }

        HttpRequest.Builder builder = HttpRequest.newBuilder()
                .uri(resolveUri("/internal/workflow/rework"))
                .timeout(Duration.ofSeconds(Math.max(1, aiServiceProperties.getReadTimeoutSeconds())))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(payload.toString(), StandardCharsets.UTF_8));

        if (StringUtils.hasText(internalApiProperties.getToken())) {
            builder.header("X-Internal-Token", internalApiProperties.getToken());
        }

        try {
            HttpResponse<byte[]> response = httpClient.send(builder.build(), HttpResponse.BodyHandlers.ofByteArray());
            if (response.statusCode() < 200 || response.statusCode() >= 300) {
                String detail = new String(response.body(), StandardCharsets.UTF_8);
                throw new ResponseStatusException(
                        HttpStatus.BAD_GATEWAY,
                        "触发返工工作流失败: HTTP " + response.statusCode() + (detail.isBlank() ? "" : " - " + detail)
                );
            }
            JsonNode body = parseJson(response.body());
            return new ReworkWorkflowResponse(
                    body.path("run_id").asText(""),
                    body.path("batch_id").asText(task.getBatchId() == null ? "" : task.getBatchId()),
                    body.path("message").asText("rework_started")
            );
        } catch (IOException | InterruptedException error) {
            if (error instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
            throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "触发返工工作流失败。", error);
        }
    }

    private JsonNode parseJson(byte[] body) throws IOException {
        if (body == null || body.length == 0) {
            return objectMapper.createObjectNode();
        }
        return objectMapper.readTree(body);
    }

    private URI resolveUri(String path) {
        String baseUrl = safe(aiServiceProperties.getBaseUrl(), "http://127.0.0.1:8001");
        if (baseUrl.endsWith("/")) {
            baseUrl = baseUrl.substring(0, baseUrl.length() - 1);
        }
        String normalizedPath = path.startsWith("/") ? path : "/" + path;
        return URI.create(baseUrl + normalizedPath);
    }

    private static String safe(String value, String defaultValue) {
        String trimmed = value == null ? "" : value.trim();
        return trimmed.isEmpty() ? defaultValue : trimmed;
    }

    public record ReworkWorkflowResponse(String runId, String batchId, String message) {
    }
}
