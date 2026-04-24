package com.ocrweb.controlplane.task.web;

import com.ocrweb.controlplane.archive.service.ReworkTaskService;
import com.ocrweb.controlplane.config.InternalApiProperties;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

class InternalWorkflowEventControllerTest {

    @Test
    void workflowCompletedWithReworkTaskMarksTaskDone() throws Exception {
        ReworkTaskService reworkTaskService = mock(ReworkTaskService.class);
        InternalApiProperties internalApiProperties = new InternalApiProperties();
        internalApiProperties.setToken("internal-token");
        when(reworkTaskService.markDoneFromWorkflowEvent("tenant-a", "batch-a", "rw_batch_a_001")).thenReturn(true);

        MockMvc mockMvc = MockMvcBuilders
                .standaloneSetup(new InternalWorkflowEventController(reworkTaskService, internalApiProperties))
                .build();

        mockMvc.perform(
                        post("/internal/events/workflow")
                                .contentType(MediaType.APPLICATION_JSON)
                                .header(HttpHeaders.AUTHORIZATION, "Bearer internal-token")
                                .content("""
                                        {
                                          "event_type": "WORKFLOW_COMPLETED",
                                          "tenant_id": "tenant-a",
                                          "batch_id": "batch-a",
                                          "payload": {
                                            "rework_task_id": "rw_batch_a_001"
                                          }
                                        }
                                        """))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.accepted").value(true))
                .andExpect(jsonPath("$.rework_updated").value(true));

        verify(reworkTaskService).markDoneFromWorkflowEvent("tenant-a", "batch-a", "rw_batch_a_001");
    }

    @Test
    void nonCompletedEventDoesNotTouchReworkState() throws Exception {
        ReworkTaskService reworkTaskService = mock(ReworkTaskService.class);
        InternalApiProperties internalApiProperties = new InternalApiProperties();
        internalApiProperties.setToken("internal-token");

        MockMvc mockMvc = MockMvcBuilders
                .standaloneSetup(new InternalWorkflowEventController(reworkTaskService, internalApiProperties))
                .build();

        mockMvc.perform(
                        post("/internal/events/workflow")
                                .contentType(MediaType.APPLICATION_JSON)
                                .header(HttpHeaders.AUTHORIZATION, "Bearer internal-token")
                                .content("""
                                        {
                                          "event_type": "EXPORT_READY",
                                          "tenant_id": "tenant-a",
                                          "batch_id": "batch-a",
                                          "payload": {
                                            "rework_task_id": "rw_batch_a_001"
                                          }
                                        }
                                        """))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.accepted").value(true))
                .andExpect(jsonPath("$.rework_updated").value(false));

        verifyNoInteractions(reworkTaskService);
    }
}
