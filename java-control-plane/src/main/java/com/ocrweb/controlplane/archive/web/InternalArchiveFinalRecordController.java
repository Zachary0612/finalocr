package com.ocrweb.controlplane.archive.web;

import com.ocrweb.controlplane.archive.dto.ArchiveDtos;
import com.ocrweb.controlplane.archive.service.ArchiveRecordService;
import com.ocrweb.controlplane.config.InternalApiProperties;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpHeaders;
import org.springframework.util.StringUtils;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

import static org.springframework.http.HttpStatus.UNAUTHORIZED;

@RestController
@RequestMapping("/internal/archive/final-records")
public class InternalArchiveFinalRecordController {
    private final ArchiveRecordService archiveRecordService;
    private final InternalApiProperties internalApiProperties;

    public InternalArchiveFinalRecordController(
            ArchiveRecordService archiveRecordService,
            InternalApiProperties internalApiProperties
    ) {
        this.archiveRecordService = archiveRecordService;
        this.internalApiProperties = internalApiProperties;
    }

    @PostMapping("/sync")
    public ArchiveDtos.FinalRecordSyncResponse sync(
            @RequestBody(required = false) ArchiveDtos.FinalRecordSyncRequest body,
            HttpServletRequest request
    ) {
        verifyInternalToken(request);
        return archiveRecordService.syncFinalRecords(body);
    }

    @PostMapping("/merge-writeback")
    public ArchiveDtos.MergeWritebackResponse mergeWriteback(
            @RequestBody(required = false) ArchiveDtos.MergeWritebackRequest body,
            HttpServletRequest request
    ) {
        verifyInternalToken(request);
        return archiveRecordService.applyMergeWriteback(body);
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
