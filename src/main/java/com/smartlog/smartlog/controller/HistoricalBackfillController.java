package com.smartlog.smartlog.controller;

import com.smartlog.smartlog.service.ElasticsearchLogProcessorService;
import org.springframework.web.bind.annotation.*;

import java.util.Map;

@RestController
@RequestMapping("/api/admin/backfill")
public class HistoricalBackfillController {

    private final ElasticsearchLogProcessorService processorService;

    public HistoricalBackfillController(
            ElasticsearchLogProcessorService processorService) {

        this.processorService = processorService;
    }

    @PostMapping("/start")
    public Map<String, Object> start() {
        return processorService.startHistoricalBackfill();
    }

    @GetMapping("/status")
    public Map<String, Object> status() {
        return processorService.getHistoricalBackfillStatus();
    }
}