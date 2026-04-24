package com.ocrweb.controlplane.archive.dto;

import com.fasterxml.jackson.annotation.JsonAlias;
import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.constraints.NotBlank;

import java.time.OffsetDateTime;
import java.util.List;

public final class ArchiveDtos {
    private ArchiveDtos() {
    }

    public record ArchiveRecordResponse(
            Long id,
            Long taskId,
            String batchId,
            String batchFolder,
            String docId,
            String archiveNo,
            String docNo,
            String responsible,
            String title,
            String date,
            String preservationPeriod,
            String pages,
            String classification,
            String remarks,
            String storagePath,
            OffsetDateTime createdAt
    ) {
    }

    public record ArchiveRecordListResponse(long total, List<ArchiveRecordResponse> records) {
    }

    public record ArchiveDocUnitResponse(
            String id,
            String docId,
            String title,
            Integer sortIndex,
            Integer startPage,
            Integer endPage,
            Integer pageCount,
            String status,
            String previewUrl,
            String pdfUrl
    ) {
    }

    public record ArchiveVersionResponse(
            Long id,
            Integer versionNo,
            String versionType,
            OffsetDateTime createdAt
    ) {
    }

    public record ArchiveRecordDetailResponse(
            Long id,
            String recordId,
            Long taskId,
            String batchId,
            String batchFolder,
            String docId,
            String archiveNo,
            String docNo,
            String responsible,
            String title,
            String date,
            String preservationPeriod,
            String classification,
            String remarks,
            String storagePath,
            Integer pageCount,
            String status,
            String previewKind,
            String pdfUrl,
            String fileUrl,
            String lastReworkStatus,
            List<ArchiveDocUnitResponse> docUnits,
            List<ArchiveVersionResponse> versions,
            OffsetDateTime createdAt
    ) {
    }

    public record ImportArchiveRequest(
            @JsonAlias("file_path") String filePath,
            @JsonAlias("batch_id") String batchId
    ) {
    }

    public record EnsureFolderBatchRequest(@NotBlank String folder) {
    }

    public record FolderScanFile(
            String name,
            String path,
            String relPath,
            long size
    ) {
    }

    public record FolderScanResponse(
            String folder,
            int count,
            List<FolderScanFile> files
    ) {
    }

    public record BatchUpdateRequest(
            List<Long> ids,
            String responsible,
            String classification,
            String remarks,
            String date,
            @JsonAlias("storage_path") String storagePath
    ) {
    }

    public record BatchUpdateResponse(int updated) {
    }

    public record FinalRecordSyncRequest(
            @JsonProperty("batch_id") String batchId,
            @JsonProperty("tenant_id") String tenantId,
            @JsonProperty("run_id") String runId,
            List<FinalRecordDoc> docs
    ) {
    }

    public record FinalRecordDoc(
            @JsonProperty("doc_id") String docId,
            @JsonProperty("archive_no") String archiveNo,
            FinalRecordMetadata metadata,
            @JsonProperty("page_count") Integer pageCount
    ) {
    }

    public record FinalRecordMetadata(
            String title,
            String date,
            @JsonProperty("doc_no") String docNo,
            @JsonProperty("preservation_period") String preservationPeriod,
            @JsonProperty("responsible_party") String responsibleParty,
            String classification,
            @JsonProperty("storage_path") String storagePath,
            String remarks
    ) {
    }

    public record FinalRecordSyncResponse(
            boolean accepted,
            @JsonProperty("batch_id") String batchId,
            @JsonProperty("tenant_id") String tenantId,
            int synced
    ) {
    }

    public record MergeWritebackRequest(
            @JsonProperty("batch_id") String batchId,
            @JsonProperty("tenant_id") String tenantId,
            List<MergeWritebackDocument> documents
    ) {
    }

    public record MergeWritebackDocument(
            @JsonProperty("group_id") String groupId,
            @JsonProperty("task_ids") List<Long> taskIds,
            @JsonProperty("archive_no") String archiveNo,
            @JsonProperty("storage_path") String storagePath,
            @JsonProperty("page_count") Integer pageCount,
            @JsonProperty("recommended_fields") java.util.Map<String, String> recommendedFields
    ) {
    }

    public record MergeWritebackResponse(
            boolean accepted,
            @JsonProperty("batch_id") String batchId,
            @JsonProperty("tenant_id") String tenantId,
            int updated
    ) {
    }

    public record PageFile(
            Long taskId,
            String filename,
            String status,
            String fileType
    ) {
    }

    public record StoragePathRecordsResponse(
            int recordCount,
            List<ArchiveRecordResponse> records,
            List<PageFile> pageFiles
    ) {
    }

    public record StorageTreeNode(
            String name,
            String path,
            String type,
            int recordCount,
            List<StorageTreeNode> children
    ) {
    }

    public record StorageTreeResponse(
            List<StorageTreeNode> tree,
            int totalPaths,
            int totalRecords
    ) {
    }
}
