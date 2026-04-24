package com.ocrweb.controlplane.archive.service;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.ocrweb.controlplane.archive.domain.ArchiveRecordEntity;
import com.ocrweb.controlplane.archive.dto.ArchiveDtos;
import com.ocrweb.controlplane.archive.repository.ArchiveRecordRepository;
import com.ocrweb.controlplane.task.repository.OcrTaskRepository;
import com.ocrweb.controlplane.task.service.TaskStorageService;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import java.lang.reflect.Field;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class ArchiveRecordServiceTest {

    private static final String FIELD_DOC_NO = "\u6587\u53f7";
    private static final String FIELD_RESPONSIBLE = "\u8d23\u4efb\u8005";
    private static final String FIELD_TITLE = "\u9898\u540d";
    private static final String FIELD_DATE = "\u65e5\u671f";
    private static final String FIELD_PAGES = "\u9875\u6570";
    private static final String FIELD_CLASSIFICATION = "\u5bc6\u7ea7";
    private static final String FIELD_REMARKS = "\u5907\u6ce8";

    private final ObjectMapper objectMapper = new ObjectMapper();

    @Test
    void saveArchiveRecordFromTaskCompletionTruncatesOversizedFieldsBeforeSave() {
        ArchiveRecordRepository archiveRecordRepository = mock(ArchiveRecordRepository.class);
        OcrTaskRepository ocrTaskRepository = mock(OcrTaskRepository.class);
        PathAccessService pathAccessService = mock(PathAccessService.class);
        ReworkTaskService reworkTaskService = mock(ReworkTaskService.class);
        TaskStorageService taskStorageService = mock(TaskStorageService.class);
        ArchiveRecordService service = new ArchiveRecordService(
                archiveRecordRepository,
                ocrTaskRepository,
                pathAccessService,
                reworkTaskService,
                taskStorageService
        );

        when(archiveRecordRepository.findByTaskId(286L)).thenReturn(Optional.empty());

        String longTitle = "T".repeat(1205);
        String longRemarks = "R".repeat(1308);
        ObjectNode payload = objectMapper.createObjectNode()
                .put("archive_no", "KJ-JJ-2017-02-001-026")
                .put("title", longTitle)
                .put("remarks", longRemarks);

        service.saveArchiveRecordFromTaskCompletion(286L, "batch_x", "D:/archive", "tenant_a", payload);

        ArgumentCaptor<ArchiveRecordEntity> captor = ArgumentCaptor.forClass(ArchiveRecordEntity.class);
        verify(archiveRecordRepository).save(captor.capture());
        ArchiveRecordEntity saved = captor.getValue();

        assertEquals(1000, saved.getTitle().length());
        assertEquals(1000, saved.getRemarks().length());
        assertTrue(saved.getTitle().endsWith("..."));
        assertTrue(saved.getRemarks().endsWith("..."));
        assertEquals("KJ-JJ-2017-02-001-026", saved.getArchiveNo());
    }

    @Test
    void syncFinalRecordsCreatesRecordByFinalDocId() {
        ArchiveRecordRepository archiveRecordRepository = mock(ArchiveRecordRepository.class);
        ArchiveRecordService service = newService(archiveRecordRepository);
        when(archiveRecordRepository.findByTenantIdAndBatchIdAndDocId("tenant-a", "batch-a", "doc-1"))
                .thenReturn(Optional.empty());
        when(archiveRecordRepository.findByTenantIdAndBatchIdAndArchiveNo("tenant-a", "batch-a", "WS.2024.D30.001"))
                .thenReturn(Optional.empty());

        ArchiveDtos.FinalRecordSyncResponse response = service.syncFinalRecords(new ArchiveDtos.FinalRecordSyncRequest(
                "batch-a",
                "tenant-a",
                "run-a",
                List.of(new ArchiveDtos.FinalRecordDoc(
                        "doc-1",
                        "WS.2024.D30.001",
                        new ArchiveDtos.FinalRecordMetadata(
                                "About Safety Inspection",
                                "2024-05-24",
                                "DOC-013",
                                "Long",
                                "Responsible Unit",
                                "",
                                "",
                                ""
                        ),
                        5
                ))
        ));

        ArgumentCaptor<ArchiveRecordEntity> captor = ArgumentCaptor.forClass(ArchiveRecordEntity.class);
        verify(archiveRecordRepository).save(captor.capture());
        ArchiveRecordEntity saved = captor.getValue();
        assertTrue(response.accepted());
        assertEquals(1, response.synced());
        assertEquals("tenant-a", saved.getTenantId());
        assertEquals("batch-a", saved.getBatchId());
        assertEquals("doc-1", saved.getDocId());
        assertEquals("WS.2024.D30.001", saved.getArchiveNo());
        assertEquals("About Safety Inspection", saved.getTitle());
        assertEquals("DOC-013", saved.getDocNo());
        assertEquals("Long", saved.getPreservationPeriod());
        assertEquals("5", saved.getPages());
    }

    @Test
    void syncFinalRecordsUpdatesExistingAndPreservesOptionalLegacyFields() {
        ArchiveRecordRepository archiveRecordRepository = mock(ArchiveRecordRepository.class);
        ArchiveRecordService service = newService(archiveRecordRepository);
        ArchiveRecordEntity existing = new ArchiveRecordEntity();
        existing.setTenantId("tenant-a");
        existing.setBatchId("batch-a");
        existing.setDocId("doc-1");
        existing.setClassification("Internal");
        existing.setStoragePath("/archive/long/2024");
        existing.setRemarks("legacy remark");
        when(archiveRecordRepository.findByTenantIdAndBatchIdAndDocId("tenant-a", "batch-a", "doc-1"))
                .thenReturn(Optional.of(existing));

        service.syncFinalRecords(new ArchiveDtos.FinalRecordSyncRequest(
                "batch-a",
                "tenant-a",
                "run-a",
                List.of(new ArchiveDtos.FinalRecordDoc(
                        "doc-1",
                        "",
                        new ArchiveDtos.FinalRecordMetadata(
                                "Final Title",
                                "",
                                "",
                                "",
                                "",
                                "",
                                "",
                                ""
                        ),
                        null
                ))
        ));

        verify(archiveRecordRepository).save(existing);
        assertEquals("Final Title", existing.getTitle());
        assertEquals("Internal", existing.getClassification());
        assertEquals("/archive/long/2024", existing.getStoragePath());
        assertEquals("legacy remark", existing.getRemarks());
    }

    @Test
    void syncFinalRecordsUpdatesLegacyRecordMatchedByArchiveNo() {
        ArchiveRecordRepository archiveRecordRepository = mock(ArchiveRecordRepository.class);
        ArchiveRecordService service = newService(archiveRecordRepository);
        ArchiveRecordEntity legacy = new ArchiveRecordEntity();
        legacy.setTenantId("tenant-a");
        legacy.setBatchId("batch-a");
        legacy.setArchiveNo("WS.2024.D30.001");
        legacy.setTitle("Wrong Body Text Title");
        when(archiveRecordRepository.findByTenantIdAndBatchIdAndDocId("tenant-a", "batch-a", "doc-1"))
                .thenReturn(Optional.empty());
        when(archiveRecordRepository.findByTenantIdAndBatchIdAndArchiveNo("tenant-a", "batch-a", "WS.2024.D30.001"))
                .thenReturn(Optional.of(legacy));

        service.syncFinalRecords(new ArchiveDtos.FinalRecordSyncRequest(
                "batch-a",
                "tenant-a",
                "run-a",
                List.of(new ArchiveDtos.FinalRecordDoc(
                        "doc-1",
                        "WS.2024.D30.001",
                        new ArchiveDtos.FinalRecordMetadata(
                                "Final Title",
                                "2024-05-24",
                                "DOC-013",
                                "Long",
                                "Responsible Unit",
                                "",
                                "",
                                ""
                        ),
                        2
                ))
        ));

        verify(archiveRecordRepository).save(legacy);
        assertEquals("doc-1", legacy.getDocId());
        assertEquals("Final Title", legacy.getTitle());
        assertEquals("Long", legacy.getPreservationPeriod());
        assertEquals("2", legacy.getPages());
    }

    @Test
    void listRecordsAggregatesByArchiveNoAndSuppressesBodyLikeTitle() {
        ArchiveRecordRepository archiveRecordRepository = mock(ArchiveRecordRepository.class);
        ArchiveRecordService service = newService(archiveRecordRepository);
        ArchiveRecordEntity noisyPage = new ArchiveRecordEntity();
        noisyPage.setTenantId("tenant-a");
        noisyPage.setBatchId("batch-a");
        noisyPage.setArchiveNo("WS.2024.D30-0156");
        noisyPage.setTitle("2024-05-24 long body text that should not be used as title. Meeting minutes follow with multiple sentences.");
        noisyPage.setPages("1");
        ArchiveRecordEntity cleanPage = new ArchiveRecordEntity();
        cleanPage.setTenantId("tenant-a");
        cleanPage.setBatchId("batch-a");
        cleanPage.setArchiveNo("WS.2024.D30-0156");
        cleanPage.setTitle("About Safety Inspection");
        cleanPage.setDocNo("DOC-013");
        cleanPage.setResponsible("Responsible Unit");
        cleanPage.setPages("1");
        when(archiveRecordRepository.findAllByTenantIdAndFilters("tenant-a", "", "batch-a"))
                .thenReturn(List.of(noisyPage, cleanPage));

        ArchiveDtos.ArchiveRecordListResponse result = service.listRecords(
                "",
                "batch-a",
                "",
                "",
                "",
                "",
                "",
                "",
                "",
                1,
                20,
                "tenant-a"
        );

        assertEquals(1, result.total());
        assertEquals("WS.2024.D30-0156", result.records().get(0).archiveNo());
        assertEquals("About Safety Inspection", result.records().get(0).title());
        assertEquals("2", result.records().get(0).pages());
    }

    @Test
    void listRecordsAggregatesPageSuffixedArchiveNumbersIntoSingleLogicalArchiveNo() {
        ArchiveRecordRepository archiveRecordRepository = mock(ArchiveRecordRepository.class);
        ArchiveRecordService service = newService(archiveRecordRepository);
        ArchiveRecordEntity page1 = new ArchiveRecordEntity();
        page1.setTenantId("tenant-a");
        page1.setBatchId("batch-a");
        page1.setArchiveNo("WS.2024.D10-0311-001");
        page1.setTitle("Weekly Brief");
        page1.setResponsible("Office");
        page1.setPages("1");
        ArchiveRecordEntity page2 = new ArchiveRecordEntity();
        page2.setTenantId("tenant-a");
        page2.setBatchId("batch-a");
        page2.setArchiveNo("WS.2024.D10-0311-009");
        page2.setTitle("Weekly Brief");
        page2.setResponsible("Office");
        page2.setPages("1");
        when(archiveRecordRepository.findAllByTenantIdAndFilters("tenant-a", "", "batch-a"))
                .thenReturn(List.of(page1, page2));

        ArchiveDtos.ArchiveRecordListResponse result = service.listRecords(
                "",
                "batch-a",
                "",
                "",
                "",
                "",
                "",
                "",
                "",
                1,
                20,
                "tenant-a"
        );

        assertEquals(1, result.total());
        assertEquals("WS.2024.D10-0311", result.records().get(0).archiveNo());
        assertEquals("2", result.records().get(0).pages());
    }

    @Test
    void applyMergeWritebackUpdatesJavaArchiveRecordsByTaskId() {
        ArchiveRecordRepository archiveRecordRepository = mock(ArchiveRecordRepository.class);
        ArchiveRecordService service = newService(archiveRecordRepository);
        ArchiveRecordEntity first = new ArchiveRecordEntity();
        setRecordId(first, 101L);
        first.setTenantId("tenant-a");
        first.setBatchId("batch-a");
        first.setTaskId(11L);
        ArchiveRecordEntity second = new ArchiveRecordEntity();
        setRecordId(second, 102L);
        second.setTenantId("tenant-a");
        second.setBatchId("batch-a");
        second.setTaskId(12L);
        second.setArchiveNo("WS.2024.D10-0311-009");
        when(archiveRecordRepository.findByTaskIdIn(List.of(11L, 12L))).thenReturn(List.of(first, second));

        Map<String, String> writebackFields = new LinkedHashMap<>();
        writebackFields.put(FIELD_DOC_NO, "DOC-001");
        writebackFields.put(FIELD_RESPONSIBLE, "Responsible Unit");
        writebackFields.put(FIELD_TITLE, "Final Title");
        writebackFields.put(FIELD_DATE, "2024-05-24");
        writebackFields.put(FIELD_PAGES, "5");
        writebackFields.put(FIELD_CLASSIFICATION, "Internal");
        writebackFields.put(FIELD_REMARKS, "Merged Writeback");

        ArchiveDtos.MergeWritebackResponse response = service.applyMergeWriteback(new ArchiveDtos.MergeWritebackRequest(
                "batch-a",
                "tenant-a",
                List.of(new ArchiveDtos.MergeWritebackDocument(
                        "group-a",
                        List.of(11L, 12L),
                        "WS.2024.D10-0311",
                        "/WS/2024/D10/0311",
                        9,
                        writebackFields
                ))
        ));

        assertTrue(response.accepted());
        assertEquals(1, response.updated());
        assertEquals("DOC-001", first.getDocNo());
        assertEquals("Responsible Unit", first.getResponsible());
        assertEquals("Final Title", first.getTitle());
        assertEquals("2024-05-24", first.getDate());
        assertEquals("9", first.getPages());
        assertEquals("WS.2024.D10-0311", first.getArchiveNo());
        assertEquals("/WS/2024/D10/0311", first.getStoragePath());
        assertEquals("Internal", first.getClassification());
        assertEquals("Merged Writeback", first.getRemarks());
        verify(archiveRecordRepository).deleteAll(List.of(second));
    }

    private ArchiveRecordService newService(ArchiveRecordRepository archiveRecordRepository) {
        return new ArchiveRecordService(
                archiveRecordRepository,
                mock(OcrTaskRepository.class),
                mock(PathAccessService.class),
                mock(ReworkTaskService.class),
                mock(TaskStorageService.class)
        );
    }

    private static void setRecordId(ArchiveRecordEntity record, Long value) {
        try {
            Field field = ArchiveRecordEntity.class.getDeclaredField("id");
            field.setAccessible(true);
            field.set(record, value);
        } catch (Exception error) {
            throw new RuntimeException(error);
        }
    }
}
