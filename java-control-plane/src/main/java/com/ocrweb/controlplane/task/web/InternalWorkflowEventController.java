package com.ocrweb.controlplane.task.web;

import com.fasterxml.jackson.databind.JsonNode;
import com.ocrweb.controlplane.archive.service.ReworkTaskService;
import com.ocrweb.controlplane.config.InternalApiProperties;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpHeaders;
import org.springframework.util.StringUtils;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

import java.util.LinkedHashMap;
import java.util.Map;

import static org.springframework.http.HttpStatus.UNAUTHORIZED;

@RestController
@RequestMapping("/internal/events/workflow")
public class InternalWorkflowEventController {
    private final ReworkTaskService reworkTaskService;
    private final InternalApiProperties internalApiProperties;

    public InternalWorkflowEventController(ReworkTaskService reworkTaskService, InternalApiProperties internalApiProperties) {
        this.reworkTaskService = reworkTaskService;
        this.internalApiProperties = internalApiProperties;
    }

    @PostMapping
    public Map<String, Object> acceptEvent(@RequestBody(required = false) JsonNode event, HttpServletRequest request) {
        verifyInternalToken(request);
        String eventType = text(event, "event_type");
        String tenantId = text(event, "tenant_id");
        String batchId = text(event, "batch_id");
        String reworkTaskId = text(event == null ? null : event.path("payload"), "rework_task_id");

        boolean reworkUpdated = false;
        if ("WORKFLOW_COMPLETED".equals(eventType) && StringUtils.hasText(reworkTaskId)) {
            reworkUpdated = reworkTaskService.markDoneFromWorkflowEvent(tenantId, batchId, reworkTaskId);
        }

        Map<String, Object> response = new LinkedHashMap<>();
        response.put("accepted", true);
        response.put("event_type", eventType);
        response.put("rework_updated", reworkUpdated);
        return response;
    }

    private static String text(JsonNode node, String field) {
        if (node == null) {
            return "";
        }
        return node.path(field).asText("").trim();
    }

    private void verifyInternalToken(HttpServletRequest request) {
        if (!StringUtils.hasText(internalApiProperties.getToken())) {
            return;
        }
        String expected = "Bearer " + internalApiProperties.getToken();
        String actual = request.getHeader(HttpHeaders.AUTHORIZATION);
        if (!expected.equals(actual)) {
            throw new ResponseStatusException(UNAUTHORIZED, "Invalid internal token.");
        }
    }
}
