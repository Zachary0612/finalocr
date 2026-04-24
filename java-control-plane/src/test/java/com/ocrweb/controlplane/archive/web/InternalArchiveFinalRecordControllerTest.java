package com.ocrweb.controlplane.archive.web;

import com.ocrweb.controlplane.archive.dto.ArchiveDtos;
import com.ocrweb.controlplane.archive.service.ArchiveRecordService;
import com.ocrweb.controlplane.config.InternalApiProperties;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

class InternalArchiveFinalRecordControllerTest {

    @Test
    void syncAcceptsInternalBearerToken() throws Exception {
        ArchiveRecordService archiveRecordService = mock(ArchiveRecordService.class);
        InternalApiProperties internalApiProperties = new InternalApiProperties();
        internalApiProperties.setToken("internal-token");
        when(archiveRecordService.syncFinalRecords(any()))
                .thenReturn(new ArchiveDtos.FinalRecordSyncResponse(true, "batch-a", "tenant-a", 1));

        MockMvc mockMvc = MockMvcBuilders
                .standaloneSetup(new InternalArchiveFinalRecordController(archiveRecordService, internalApiProperties))
                .build();

        mockMvc.perform(
                        post("/internal/archive/final-records/sync")
                                .contentType(MediaType.APPLICATION_JSON)
                                .header(HttpHeaders.AUTHORIZATION, "Bearer internal-token")
                                .content("""
                                        {
                                          "batch_id": "batch-a",
                                          "tenant_id": "tenant-a",
                                          "run_id": "run-a",
                                          "docs": [
                                            {
                                              "doc_id": "doc-1",
                                              "archive_no": "WS.2024.D30.001",
                                              "metadata": {
                                                "title": "Final Title",
                                                "doc_no": "DOC-013"
                                              },
                                              "page_count": 5
                                            }
                                          ]
                                        }
                                        """))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.accepted").value(true))
                .andExpect(jsonPath("$.synced").value(1));

        verify(archiveRecordService).syncFinalRecords(any());
    }

    @Test
    void syncRejectsInvalidInternalToken() throws Exception {
        ArchiveRecordService archiveRecordService = mock(ArchiveRecordService.class);
        InternalApiProperties internalApiProperties = new InternalApiProperties();
        internalApiProperties.setToken("internal-token");

        MockMvc mockMvc = MockMvcBuilders
                .standaloneSetup(new InternalArchiveFinalRecordController(archiveRecordService, internalApiProperties))
                .build();

        mockMvc.perform(
                        post("/internal/archive/final-records/sync")
                                .contentType(MediaType.APPLICATION_JSON)
                                .header(HttpHeaders.AUTHORIZATION, "Bearer wrong-token")
                                .content("{}"))
                .andExpect(status().isUnauthorized());

        verifyNoInteractions(archiveRecordService);
    }

    @Test
    void mergeWritebackAcceptsInternalBearerToken() throws Exception {
        ArchiveRecordService archiveRecordService = mock(ArchiveRecordService.class);
        InternalApiProperties internalApiProperties = new InternalApiProperties();
        internalApiProperties.setToken("internal-token");
        when(archiveRecordService.applyMergeWriteback(any()))
                .thenReturn(new ArchiveDtos.MergeWritebackResponse(true, "batch-a", "tenant-a", 1));

        MockMvc mockMvc = MockMvcBuilders
                .standaloneSetup(new InternalArchiveFinalRecordController(archiveRecordService, internalApiProperties))
                .build();

        mockMvc.perform(
                        post("/internal/archive/final-records/merge-writeback")
                                .contentType(MediaType.APPLICATION_JSON)
                                .header(HttpHeaders.AUTHORIZATION, "Bearer internal-token")
                                .content("""
                                        {
                                          "batch_id": "batch-a",
                                          "tenant_id": "tenant-a",
                                          "documents": [
                                            {
                                              "group_id": "group-a",
                                              "task_ids": [11, 12],
                                              "archive_no": "WS.2024.D10-0311",
                                              "storage_path": "/WS/2024/D10/0311",
                                              "page_count": 9,
                                              "recommended_fields": {
                                                "\\u6587\\u53f7": "DOC-001",
                                                "\\u8d23\\u4efb\\u8005": "Responsible Unit"
                                              }
                                            }
                                          ]
                                        }
                                        """))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.accepted").value(true))
                .andExpect(jsonPath("$.updated").value(1));

        verify(archiveRecordService).applyMergeWriteback(any());
    }
}
