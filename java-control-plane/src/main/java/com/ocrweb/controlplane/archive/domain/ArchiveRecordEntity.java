package com.ocrweb.controlplane.archive.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Index;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;
import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

import java.time.OffsetDateTime;

@Entity
@Table(
        name = "archive_records",
        indexes = {
                @Index(name = "idx_archive_records_doc_id", columnList = "doc_id"),
                @Index(name = "idx_archive_records_tenant_batch_doc", columnList = "tenant_id,batch_id,doc_id")
        },
        uniqueConstraints = {
                @UniqueConstraint(name = "uk_archive_records_tenant_batch_doc", columnNames = {"tenant_id", "batch_id", "doc_id"})
        }
)
public class ArchiveRecordEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "task_id")
    private Long taskId;

    @Column(name = "batch_id", length = 100)
    private String batchId;

    @Column(name = "batch_folder", length = 500)
    private String batchFolder;

    @Column(name = "doc_id", length = 120)
    private String docId;

    @Column(name = "archive_no", length = 200)
    private String archiveNo;

    @Column(name = "doc_no", length = 200)
    private String docNo;

    @Column(length = 500)
    private String responsible;

    @Column(length = 1000)
    private String title;

    @Column(length = 50)
    private String date;

    @Column(length = 20)
    private String pages;

    @Column(name = "preservation_period", length = 100)
    private String preservationPeriod;

    @Column(name = "classification", length = 50)
    private String classification;

    @Column(length = 1000)
    private String remarks;

    @Column(name = "storage_path", length = 1000)
    private String storagePath;

    @Column(name = "tenant_id", nullable = false, length = 64)
    private String tenantId = "default";

    @Column(name = "record_source", length = 30)
    private String recordSource;

    @CreationTimestamp
    @Column(name = "created_at", updatable = false)
    private OffsetDateTime createdAt;

    @UpdateTimestamp
    @Column(name = "updated_at")
    private OffsetDateTime updatedAt;

    public String getTenantId() {
        return tenantId == null || tenantId.isBlank() ? "default" : tenantId;
    }

    public void setTenantId(String tenantId) {
        this.tenantId = tenantId == null || tenantId.isBlank() ? "default" : tenantId;
    }

    public Long getId() {
        return id;
    }

    public Long getTaskId() {
        return taskId;
    }

    public void setTaskId(Long taskId) {
        this.taskId = taskId;
    }

    public String getBatchId() {
        return batchId;
    }

    public void setBatchId(String batchId) {
        this.batchId = batchId;
    }

    public String getBatchFolder() {
        return batchFolder;
    }

    public void setBatchFolder(String batchFolder) {
        this.batchFolder = batchFolder;
    }

    public String getDocId() {
        return docId;
    }

    public void setDocId(String docId) {
        this.docId = docId;
    }

    public String getArchiveNo() {
        return archiveNo;
    }

    public void setArchiveNo(String archiveNo) {
        this.archiveNo = archiveNo;
    }

    public String getDocNo() {
        return docNo;
    }

    public void setDocNo(String docNo) {
        this.docNo = docNo;
    }

    public String getResponsible() {
        return responsible;
    }

    public void setResponsible(String responsible) {
        this.responsible = responsible;
    }

    public String getTitle() {
        return title;
    }

    public void setTitle(String title) {
        this.title = title;
    }

    public String getDate() {
        return date;
    }

    public void setDate(String date) {
        this.date = date;
    }

    public String getPages() {
        return pages;
    }

    public void setPages(String pages) {
        this.pages = pages;
    }

    public String getPreservationPeriod() {
        return preservationPeriod;
    }

    public void setPreservationPeriod(String preservationPeriod) {
        this.preservationPeriod = preservationPeriod;
    }

    public String getClassification() {
        return classification;
    }

    public void setClassification(String classification) {
        this.classification = classification;
    }

    public String getRemarks() {
        return remarks;
    }

    public void setRemarks(String remarks) {
        this.remarks = remarks;
    }

    public String getStoragePath() {
        return storagePath;
    }

    public void setStoragePath(String storagePath) {
        this.storagePath = storagePath;
    }

    public OffsetDateTime getCreatedAt() {
        return createdAt;
    }

    public OffsetDateTime getUpdatedAt() {
        return updatedAt;
    }

    public String getRecordSource() {
        return recordSource;
    }

    public void setRecordSource(String recordSource) {
        this.recordSource = recordSource;
    }
}
