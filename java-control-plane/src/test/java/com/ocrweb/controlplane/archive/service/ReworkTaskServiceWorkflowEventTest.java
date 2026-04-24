package com.ocrweb.controlplane.archive.service;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.ocrweb.controlplane.archive.domain.ReworkTaskEntity;
import com.ocrweb.controlplane.archive.repository.ArchiveRecordRepository;
import com.ocrweb.controlplane.archive.repository.ReworkTaskRepository;
import com.ocrweb.controlplane.auth.repository.AppUserRepository;
import org.junit.jupiter.api.Test;

import java.util.Optional;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class ReworkTaskServiceWorkflowEventTest {
    private final ReworkTaskRepository reworkTaskRepository = mock(ReworkTaskRepository.class);
    private final ArchiveRecordRepository archiveRecordRepository = mock(ArchiveRecordRepository.class);
    private final ArchiveWorkflowClient archiveWorkflowClient = mock(ArchiveWorkflowClient.class);
    private final ObjectMapper objectMapper = new ObjectMapper();
    private final AppUserRepository appUserRepository = mock(AppUserRepository.class);

    private final ReworkTaskService service = new ReworkTaskService(
            reworkTaskRepository,
            archiveRecordRepository,
            archiveWorkflowClient,
            objectMapper,
            appUserRepository
    );

    @Test
    void markDoneFromWorkflowEventMarksMatchingTaskDone() {
        ReworkTaskEntity entity = new ReworkTaskEntity();
        entity.setReworkTaskId("rw_batch_a_001");
        entity.setTenantId("tenant-a");
        entity.setBatchId("batch-a");
        entity.setStatus("in_rework");
        entity.setAffectedScopeJson(objectMapper.createObjectNode());
        when(reworkTaskRepository.findById("rw_batch_a_001")).thenReturn(Optional.of(entity));

        boolean updated = service.markDoneFromWorkflowEvent("tenant-a", "batch-a", "rw_batch_a_001");

        assertThat(updated).isTrue();
        assertThat(entity.getStatus()).isEqualTo("done");
        verify(reworkTaskRepository).save(entity);
    }

    @Test
    void markDoneFromWorkflowEventRejectsTenantMismatch() {
        ReworkTaskEntity entity = new ReworkTaskEntity();
        entity.setReworkTaskId("rw_batch_a_001");
        entity.setTenantId("tenant-b");
        entity.setBatchId("batch-a");
        entity.setStatus("in_rework");
        entity.setAffectedScopeJson(new ObjectNode(objectMapper.getNodeFactory()));
        when(reworkTaskRepository.findById("rw_batch_a_001")).thenReturn(Optional.of(entity));

        boolean updated = service.markDoneFromWorkflowEvent("tenant-a", "batch-a", "rw_batch_a_001");

        assertThat(updated).isFalse();
        assertThat(entity.getStatus()).isEqualTo("in_rework");
        verifyNoInteractions(archiveRecordRepository, archiveWorkflowClient);
    }
}
