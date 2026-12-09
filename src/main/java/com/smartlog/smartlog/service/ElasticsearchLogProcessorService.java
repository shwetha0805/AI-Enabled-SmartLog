package com.smartlog.smartlog.service;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartlog.smartlog.model.Log;
import com.smartlog.smartlog.repository.LogRepository;

import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;



import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.URL;
import java.nio.charset.StandardCharsets;

import java.util.Map;

import com.fasterxml.jackson.databind.node.ObjectNode;
import java.net.HttpURLConnection;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;

@Service
public class ElasticsearchLogProcessorService {

    private final LogRepository logRepository;
    private final AIService aiService;
    private final FallbackAIService fallbackAIService;

    private final ObjectMapper objectMapper =
            new ObjectMapper();

    private final String ES_URL =
            "http://localhost:9200/smartlog-windows/_search";


	private static final String HISTORICAL_CUTOFF =
        "2026-11-06T13:23:42Z";

private final AtomicBoolean historicalBackfillRunning =
        new AtomicBoolean(false);

private final AtomicLong backfillProcessed = new AtomicLong(0);
private final AtomicLong backfillSaved = new AtomicLong(0);
private final AtomicLong backfillSkipped = new AtomicLong(0);
private final AtomicLong backfillFailed = new AtomicLong(0);

private volatile String backfillStatus = "NOT_STARTED";
private volatile String backfillError = "";


    public ElasticsearchLogProcessorService(
            LogRepository logRepository,
            AIService aiService,
            FallbackAIService fallbackAIService) {

        this.logRepository = logRepository;
        this.aiService = aiService;
        this.fallbackAIService = fallbackAIService;
    }

    /*
     * Check Elasticsearch every 15 seconds.
     */
    @Scheduled(fixedDelay = 15000)
    public void processNewLogs() {

	if (historicalBackfillRunning.get()) {
    return;
}

        try {

            String response = getRecentLogs();

            JsonNode root =
                    objectMapper.readTree(response);

            JsonNode hits =
                    root.path("hits").path("hits");

            if (!hits.isArray()) {
                return;
            }

            System.out.println(
                    "🔎 Elasticsearch returned "
                            + hits.size()
                            + " recent event(s)."
            );

            for (JsonNode hit : hits) {

                /*
                 * Elasticsearch document ID.
                 * Used to prevent duplicate MySQL entries.
                 */
                String elasticsearchId =
                        hit.path("_id").asText();

                if (elasticsearchId == null ||
                        elasticsearchId.isBlank()) {

                    continue;
                }

                /*
                 * Skip events already stored in MySQL.
                 */
                if (logRepository.existsByElasticsearchId(
                        elasticsearchId)) {

                    continue;
                }

                JsonNode source =
                        hit.path("_source");

                Log log =
                        convertToLog(
                                source,
                                elasticsearchId
                        );

                if (log == null) {
                    continue;
                }

                /*
                 * Send event to AI.
                 */

                try {

                    Map<String, Object> aiResult =
                            aiService.sendLogToAI(log);

                    Boolean anomaly =
                            (Boolean) aiResult.get("anomaly");

                    String risk =
                            (String) aiResult.get("risk");

                    String serviceStatus =
                            (String) aiResult.get("aiStatus");

                    // Save additional AI analysis details
                    Object score = aiResult.get("anomalyScore");

                    if (score instanceof Number) {
                        log.setAnomalyScore(((Number) score).doubleValue());
                    }

                    log.setAiReason((String) aiResult.get("reason"));
                    log.setAiModel((String) aiResult.get("model"));

                    // Keep the log eligible for retry if Python AI is unavailable.
                    if ("FALLBACK".equals(serviceStatus)) {

                        log.setAiStatus("FALLBACK");

                    } else if (Boolean.TRUE.equals(anomaly)) {

                        log.setAiStatus("ANOMALY");

                    } else {

                        log.setAiStatus("NORMAL");
                    }

                    if (risk != null && !risk.isBlank()) {

                        log.setLabel(risk);

                    } else {

                        log.setLabel("LOW");
                    }

                    System.out.println(
                            "AI RESULT | Event: "
                                    + log.getEventCode()
                                    + " | Status: "
                                    + log.getAiStatus()
                                    + " | Risk: "
                                    + log.getLabel()
                    );

                } catch (Exception aiError) {

                    System.out.println(
                            "AI unavailable. Using fallback: "
                                    + aiError.getMessage()
                    );

                    log = fallbackAIService.analyze(log);
                }


                /*
                 * Save processed event to MySQL.
                 */
                logRepository.save(log);

                System.out.println(
                        "✅ NEW WINDOWS LOG SAVED"
                                + " | ES ID: "
                                + elasticsearchId
                                + " | Event: "
                                + log.getEventCode()
                                + " | User: "
                                + log.getUsername()
                                + " | Severity: "
                                + log.getSeverity()
                                + " | AI: "
                                + log.getAiStatus()
                                + " | Risk: "
                                + log.getLabel()
                );
            }

        } catch (Exception e) {

            System.out.println(
                    "⚠️ Automatic Elasticsearch processing error: "
                            + e.getMessage()
            );
        }
    }

    /*
     * Convert a real Elasticsearch event into
     * the SmartLog Log entity.
     */


	/*
 * Start historical import manually.
 */
public Map<String, Object> startHistoricalBackfill() {

    if (!historicalBackfillRunning.compareAndSet(false, true)) {
        return getHistoricalBackfillStatus();
    }

    backfillProcessed.set(0);
    backfillSaved.set(0);
    backfillSkipped.set(0);
    backfillFailed.set(0);
    backfillError = "";
    backfillStatus = "RUNNING";

    Thread worker = new Thread(
            this::runHistoricalBackfill,
            "smartlog-historical-backfill"
    );

    worker.setDaemon(true);
    worker.start();

    return getHistoricalBackfillStatus();
}


/*
 * Progress information for the frontend or PowerShell.
 */
public Map<String, Object> getHistoricalBackfillStatus() {

    Map<String, Object> result = new java.util.LinkedHashMap<>();

    result.put("status", backfillStatus);
    result.put("processed", backfillProcessed.get());
    result.put("saved", backfillSaved.get());
    result.put("skipped", backfillSkipped.get());
    result.put("failed", backfillFailed.get());
    result.put("error", backfillError);

    return result;
}


/*
 * Fetch all Elasticsearch records older than the cutoff
 * using scroll pagination.
 */
private void runHistoricalBackfill() {

    String scrollId = null;

    try {

        System.out.println("Starting SmartLog historical backfill...");

        ObjectNode searchBody = objectMapper.createObjectNode();

        searchBody.put("size", 250);
        searchBody.put("sort", "_doc");

        ObjectNode range = searchBody
                .putObject("query")
                .putObject("range")
                .putObject("@timestamp");

        range.put("lt", HISTORICAL_CUTOFF);

        String response = postJson(
                ES_URL + "?scroll=2m",
                objectMapper.writeValueAsString(searchBody)
        );

        JsonNode root = objectMapper.readTree(response);

        scrollId = root.path("_scroll_id").asText("");

        while (true) {

            JsonNode hits = root.path("hits").path("hits");

            if (!hits.isArray() || hits.isEmpty()) {
                break;
            }

            for (JsonNode hit : hits) {

                backfillProcessed.incrementAndGet();

                String result = processHistoricalHit(hit);

                if ("SAVED".equals(result)) {
                    backfillSaved.incrementAndGet();
                } else if ("SKIPPED".equals(result)) {
                    backfillSkipped.incrementAndGet();
                } else {
                    backfillFailed.incrementAndGet();
                }
            }

            System.out.println(
                    "HISTORICAL BACKFILL | Processed: "
                            + backfillProcessed.get()
                            + " | Saved: "
                            + backfillSaved.get()
                            + " | Skipped: "
                            + backfillSkipped.get()
                            + " | Failed: "
                            + backfillFailed.get()
            );

            if (scrollId == null || scrollId.isBlank()) {
                break;
            }

            ObjectNode scrollBody = objectMapper.createObjectNode();
            scrollBody.put("scroll", "2m");
            scrollBody.put("scroll_id", scrollId);

            response = postJson(
                    "http://localhost:9200/_search/scroll",
                    objectMapper.writeValueAsString(scrollBody)
            );

            root = objectMapper.readTree(response);

            String updatedScrollId =
                    root.path("_scroll_id").asText("");

            if (!updatedScrollId.isBlank()) {
                scrollId = updatedScrollId;
            }
        }

        backfillStatus = "COMPLETED";

        System.out.println("Historical backfill completed.");

    } catch (Exception e) {

        backfillStatus = "FAILED";
        backfillError = e.getMessage() == null
                ? e.toString()
                : e.getMessage();

        System.out.println(
                "Historical backfill failed: " + backfillError
        );

    } finally {

        if (scrollId != null && !scrollId.isBlank()) {

            try {
                ObjectNode clearBody = objectMapper.createObjectNode();
                clearBody.putArray("scroll_id").add(scrollId);

                postJson(
                        "http://localhost:9200/_search/scroll",
                        objectMapper.writeValueAsString(clearBody)
                );

            } catch (Exception ignored) {
                System.out.println("Could not clear Elasticsearch scroll.");
            }
        }

        historicalBackfillRunning.set(false);
    }
}


/*
 * Process one historical Elasticsearch record
 * using the existing SmartLog conversion and AI services.
 */
private String processHistoricalHit(JsonNode hit) {

    try {

        String elasticsearchId = hit.path("_id").asText("");

        if (elasticsearchId.isBlank()) {
            return "SKIPPED";
        }

        if (logRepository.existsByElasticsearchId(elasticsearchId)) {
            return "SKIPPED";
        }

        Log log = convertToLog(
                hit.path("_source"),
                elasticsearchId
        );

        if (log == null) {
            return "SKIPPED";
        }

        Map<String, Object> aiResult =
                aiService.sendLogToAI(log);

        Boolean anomaly = aiResult.get("anomaly") instanceof Boolean
                ? (Boolean) aiResult.get("anomaly")
                : false;

        String risk = aiResult.get("risk") instanceof String
                ? (String) aiResult.get("risk")
                : "LOW";

        String serviceStatus =
                aiResult.get("aiStatus") instanceof String
                        ? (String) aiResult.get("aiStatus")
                        : "FALLBACK";

        Object score = aiResult.get("anomalyScore");

        if (score instanceof Number) {
            log.setAnomalyScore(((Number) score).doubleValue());
        }

        log.setAiReason(
                aiResult.get("reason") instanceof String
                        ? (String) aiResult.get("reason")
                        : "No AI reason available"
        );

        log.setAiModel(
                aiResult.get("model") instanceof String
                        ? (String) aiResult.get("model")
                        : "Unknown"
        );

        if ("FALLBACK".equals(serviceStatus)) {
            log.setAiStatus("FALLBACK");
        } else if (Boolean.TRUE.equals(anomaly)) {
            log.setAiStatus("ANOMALY");
        } else {
            log.setAiStatus("NORMAL");
        }

        log.setLabel(
                risk == null || risk.isBlank()
                        ? "LOW"
                        : risk
        );

        logRepository.save(log);

        return "SAVED";

    } catch (Exception e) {

        System.out.println(
                "Historical event processing failed: "
                        + e.getMessage()
        );

        return "FAILED";
    }
}


/*
 * Elasticsearch HTTP helper for scroll requests.
 */
private String postJson(String targetUrl, String requestBody)
        throws Exception {

    URL url = new URL(targetUrl);

    HttpURLConnection connection =
            (HttpURLConnection) url.openConnection();

    connection.setRequestMethod("POST");
    connection.setDoOutput(true);

    connection.setRequestProperty(
            "Content-Type",
            "application/json"
    );

    connection.setRequestProperty(
            "Accept",
            "application/json"
    );

    connection.setConnectTimeout(10000);
    connection.setReadTimeout(60000);

    try (OutputStream output = connection.getOutputStream()) {
        output.write(requestBody.getBytes(StandardCharsets.UTF_8));
    }

    int responseCode = connection.getResponseCode();

    java.io.InputStream input =
            responseCode >= 200 && responseCode < 300
                    ? connection.getInputStream()
                    : connection.getErrorStream();

    StringBuilder response = new StringBuilder();

    if (input != null) {
        try (BufferedReader reader = new BufferedReader(
                new InputStreamReader(input, StandardCharsets.UTF_8))) {

            String line;

            while ((line = reader.readLine()) != null) {
                response.append(line);
            }
        }
    }

    connection.disconnect();

    if (responseCode < 200 || responseCode >= 300) {
        throw new RuntimeException(
                "Elasticsearch HTTP " + responseCode
                        + ": " + response
        );
    }

    return response.toString();
}	

    private Log convertToLog(
            JsonNode source,
            String elasticsearchId) {

        try {

            Log log = new Log();

            /*
             * Store Elasticsearch document ID.
             */
            log.setElasticsearchId(
                    elasticsearchId
            );

            /*
             * Timestamp.
             */
            String timestamp =
                    getText(
                            source,
                            "@timestamp"
                    );

            if (timestamp != null) {

                try {

                    log.setTimestamp(
                            java.time.OffsetDateTime
                                    .parse(timestamp)
                                    .toLocalDateTime()
                    );

                } catch (Exception e) {

                    log.setTimestamp(
                            java.time.LocalDateTime.now()
                    );
                }

            } else {

                log.setTimestamp(
                        java.time.LocalDateTime.now()
                );
            }

            /*
             * Username.
             */
            String username =
                    getNestedText(
                            source,
                            "winlog",
                            "event_data",
                            "TargetUserName"
                    );

            if (isBlank(username)) {

                username =
                        getNestedText(
                                source,
                                "user",
                                "name"
                        );
            }

            if (isBlank(username)) {

                username = "UNKNOWN";
            }

            log.setUsername(username);

            /*
             * Event code.
             *
             * Example:
             * 4625 = failed logon
             * 4624 = successful logon
             * 4798 = user account group enumeration
             */
            String eventCode =
                    getNestedText(
                            source,
                            "event",
                            "code"
                    );

            if (isBlank(eventCode)) {

                eventCode =
                        getNestedText(
                                source,
                                "winlog",
                                "event_id"
                        );
            }

            if (isBlank(eventCode)) {

                eventCode = "UNKNOWN";
            }

            log.setEventCode(eventCode);
            /*
             * Additional Windows event details.
             */
            String channel = getNestedText(source, "winlog", "channel");
            log.setChannel(channel);

            String outcome = getNestedText(source, "event", "outcome");
            log.setOutcome(outcome);

            String logonType = getNestedText(source, "winlog", "event_data", "LogonType");
            log.setLogonType(logonType);

            /*
             * Event type/action.
             */
            String eventType =
                    getNestedText(
                            source,
                            "event",
                            "action"
                    );

            if (isBlank(eventType)) {

                eventType =
                        getNestedText(
                                source,
                                "event",
                                "kind"
                        );
            }

            if (isBlank(eventType)) {

                eventType =
                        "WINDOWS_EVENT_"
                                + eventCode;
            }

            log.setEventType(eventType);

            /*
             * Message.
             */
            String message =
                    getText(
                            source,
                            "message"
                    );

            if (isBlank(message)) {

                message =
                        "No event message available";
            }

            log.setMessage(message);

            /*
             * Source IP.
             */
            String sourceIp =
                    getNestedText(
                            source,
                            "source",
                            "ip"
                    );

            if (isBlank(sourceIp)) {

                sourceIp =
                        getNestedText(
                                source,
                                "source",
                                "address"
                        );
            }

            /*
             * Windows Security events such as
             * 4625 store the IP here.
             */
            if (isBlank(sourceIp)) {

                sourceIp =
                        getNestedText(
                                source,
                                "winlog",
                                "event_data",
                                "IpAddress"
                        );
            }

            if (isBlank(sourceIp)) {

                sourceIp = "UNKNOWN";
            }

            log.setSourceIp(sourceIp);

            /*
             * Determine severity.
             */
            String severity =
                    determineSeverity(
                            eventCode,
                            eventType,
                            message
                    );

            log.setSeverity(severity);

            return log;

        } catch (Exception e) {

            System.out.println(
                    "⚠️ Could not convert Elasticsearch event: "
                            + e.getMessage()
            );

            return null;
        }
    }

    /*
     * SmartLog severity classification.
     */
    private String determineSeverity(
            String eventCode,
            String eventType,
            String message) {

        eventCode =
                eventCode == null
                        ? ""
                        : eventCode.toUpperCase();

        eventType =
                eventType == null
                        ? ""
                        : eventType.toUpperCase();

        message =
                message == null
                        ? ""
                        : message.toUpperCase();

        /*
         * Windows failed login.
         */
        if ("4625".equals(eventCode)) {

            return "HIGH";
        }

        /*
         * Other failed authentication.
         */
        if (eventType.contains("FAILED")) {

            return "HIGH";
        }

        /*
         * Unauthorized activity.
         */
        if (eventType.contains("UNAUTHORIZED")) {

            return "CRITICAL";
        }

        /*
         * Suspicious activity.
         */
        if (eventType.contains("SUSPICIOUS") ||
                message.contains("SUSPICIOUS")) {

            return "MEDIUM";
        }

        return "LOW";
    }

    /*
     * Read direct Elasticsearch field.
     */
    private String getText(
            JsonNode node,
            String field) {

        if (node == null ||
                node.isMissingNode() ||
                node.isNull()) {

            return null;
        }

        JsonNode value =
                node.path(field);

        if (value.isMissingNode() ||
                value.isNull()) {

            return null;
        }

        String text =
                value.asText("");

        return isBlank(text)
                ? null
                : text.trim();
    }

    /*
     * Read nested Elasticsearch field.
     */
    private String getNestedText(
            JsonNode node,
            String... fields) {

        JsonNode current = node;

        for (String field : fields) {

            if (current == null ||
                    current.isMissingNode() ||
                    current.isNull()) {

                return null;
            }

            current =
                    current.path(field);
        }

        if (current == null ||
                current.isMissingNode() ||
                current.isNull()) {

            return null;
        }

        String value =
                current.asText("");

        return isBlank(value)
                ? null
                : value.trim();
    }

    private boolean isBlank(
            String value) {

        return value == null ||
                value.trim().isEmpty();
    }

    /*
     * Query Elasticsearch using POST.
     *
     * IMPORTANT:
     * Only events from the last 2 minutes are requested.
     *
     * Events are returned oldest → newest.
     */
    private String getRecentLogs() throws Exception {

        URL url = new URL(ES_URL);

        java.net.HttpURLConnection connection =
                (java.net.HttpURLConnection) url.openConnection();

        connection.setRequestMethod("POST");
        connection.setDoOutput(true);

        connection.setRequestProperty(
                "Content-Type",
                "application/json"
        );

        connection.setRequestProperty(
                "Accept",
                "application/json"
        );

        connection.setConnectTimeout(10000);
        connection.setReadTimeout(15000);

        String requestBody = """
            {
              "size": 100,
              "sort": [
                {
                  "@timestamp": "asc"
                }
              ],
              "query": {
                "range": {
                  "@timestamp": {
                    "gte": "now-2m"
                  }
                }
              }
            }
            """;

        try (OutputStream outputStream = connection.getOutputStream()) {
            outputStream.write(
                    requestBody.getBytes(StandardCharsets.UTF_8)
            );
        }

        int responseCode = connection.getResponseCode();

        java.io.InputStream responseStream;

        if (responseCode >= 200 && responseCode < 300) {
            responseStream = connection.getInputStream();
        } else {
            responseStream = connection.getErrorStream();
        }

        StringBuilder response = new StringBuilder();

        if (responseStream != null) {
            try (BufferedReader reader = new BufferedReader(
                    new InputStreamReader(
                            responseStream,
                            StandardCharsets.UTF_8
                    ))) {

                String line;

                while ((line = reader.readLine()) != null) {
                    response.append(line).append("\n");
                }
            }
        }

        connection.disconnect();

        if (responseCode != 200) {
            throw new RuntimeException(
                    "Elasticsearch returned HTTP "
                            + responseCode
                            + ": "
                            + response
            );
        }

        return response.toString();
    }
}