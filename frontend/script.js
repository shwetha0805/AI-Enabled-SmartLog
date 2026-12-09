
// =====================================================
// SMARTLOG FRONTEND SCRIPT
// =====================================================

// API CONFIGURATION
const API_BASE = "http://localhost:8080/api";
const API_URL = `${API_BASE}/logs`;
const DASHBOARD_API = `${API_BASE}/dashboard`;
const HEALTH_API = `${API_BASE}/health`;

// GLOBAL STATE
let allLogs = [];
let currentView = "dashboard";
let activeAlerts = [];

const ACKNOWLEDGED_ALERTS_KEY = "smartlog_acknowledged_alert_ids";

let acknowledgedAlerts = (() => {
    try {
        const savedIds = JSON.parse(
            localStorage.getItem(ACKNOWLEDGED_ALERTS_KEY) || "[]"
        );

        return Array.isArray(savedIds)
            ? savedIds.map(id => String(id))
            : [];
    } catch (error) {
        console.warn("Could not load acknowledged alerts:", error);
        return [];
    }
})();

let dismissedAlertIds = [];
let expandedEventGroups = new Set();
let currentlyDisplayedLogs = [];

// EVENT NAMES
const EVENT_NAMES = {
    "4624": "Successful Logon",
    "4625": "Failed Login Attempt",
    "4634": "Logoff",
    "4647": "User Initiated Logoff",
    "4648": "Explicit Credential Logon",
    "4672": "Special Privileges Assigned",
    "4798": "Local Group Membership Enumeration",
    "4799": "Security Group Enumeration",
    "5379": "Credential Manager Access",
    "4104": "PowerShell Script Block",
    "4103": "PowerShell Module Logging",
    "400": "PowerShell Engine Start",
    "403": "PowerShell Engine Stop",
    "600": "PowerShell Provider Event",
    "7040": "Service Configuration Changed",
    "1001": "Windows Error Reporting",
    "1003": "Windows Error Reporting",
    "4907": "Audit Policy Changed"
};

// =====================================================
// COMMON HELPERS
// =====================================================

function sortLogsNewestFirst(logs) {
    return [...(logs || [])].sort((a, b) => {
        const dateA = Date.parse(a.timestamp || a.windowStart || "");
        const dateB = Date.parse(b.timestamp || b.windowStart || "");

        const validA = Number.isFinite(dateA);
        const validB = Number.isFinite(dateB);

        if (validA && validB && dateA !== dateB) {
            return dateB - dateA;
        }

        if (validA !== validB) {
            return validA ? -1 : 1;
        }

        return Number(b.id || 0) - Number(a.id || 0);
    });
}

function formatTimestampIST(value) {
    if (!value) return "-";

    const timestamp = String(value).trim();
    const hasTimezone = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(timestamp);

    const date = new Date(
        hasTimezone ? timestamp : timestamp + "Z"
    );

    if (Number.isNaN(date.getTime())) {
        return timestamp;
    }

    return new Intl.DateTimeFormat("en-IN", {
        timeZone: "Asia/Kolkata",
        day: "2-digit",
        month: "2-digit",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
        fractionalSecondDigits: 3,
        hourCycle: "h23"
    }).format(date);
}

function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, char => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    })[char]);
}

function getEventDisplayName(log) {
    const code = String(log.eventCode || "").trim();

    if (EVENT_NAMES[code]) {
        return EVENT_NAMES[code];
    }

    return log.eventType || "Windows System Event";
}

function getEventGroupKey(log) {
    const code = String(log.eventCode || "").trim();

    if (code) {
        return "EVENT_" + code;
    }

    return "TYPE_" + String(
        log.eventType || "UNKNOWN"
    ).toUpperCase();
}

// Always use severity first, then label as fallback.
function getLogSeverity(log) {
    return String(
        log.label || log.severity || "LOW"
    ).toUpperCase().trim();
}

function getSeverityRank(value) {
    const ranks = {
        LOW: 1,
        MEDIUM: 2,
        HIGH: 3,
        CRITICAL: 4
    };

    return ranks[String(value || "LOW").toUpperCase().trim()] || 1;
}

function getHighestSeverity(logs) {
    return logs.reduce((highest, log) => {
        const current = getLogSeverity(log);

        return getSeverityRank(current) > getSeverityRank(highest)
            ? current
            : highest;
    }, "LOW");
}

function isHighRisk(log) {
    return ["HIGH", "CRITICAL"].includes(getLogSeverity(log));
}

// =====================================================
// LOAD LOGS
// =====================================================

async function loadLogs() {
    try {
        const response = await fetch(API_URL);

        if (!response.ok) {
            throw new Error("HTTP Error: " + response.status);
        }

        const data = await response.json();

        if (!Array.isArray(data)) {
            throw new Error("Logs API did not return an array.");
        }

        allLogs = sortLogsNewestFirst(data);

        console.log("Total logs loaded:", allLogs.length);
        console.log(
            "HIGH/CRITICAL logs:",
            allLogs.filter(isHighRisk).length
        );

        await updateDashboard();
        await loadAlerts();

        if (currentView === "dashboard") {
            applyFilters();
        }

        if (currentView === "system") {
            await showSystemStatus();
        }

    } catch (error) {
        console.error("Error loading logs:", error);

        const table = document.getElementById("logTable");

        if (table) {
            table.innerHTML = `
                <tr>
                    <td colspan="6"
                        style="text-align:center;color:#f87171;padding:30px;">
                        Unable to load logs. Check the backend connection.
                    </td>
                </tr>
            `;
        }
    }
}

// =====================================================
// DASHBOARD STATISTICS
// =====================================================

async function updateDashboard() {
    try {
        const response = await fetch(`${DASHBOARD_API}/stats`);

        if (!response.ok) {
            throw new Error("Dashboard API error: " + response.status);
        }

        const stats = await response.json();

        document.getElementById("totalLogs").textContent =
            stats.totalLogs ?? 0;

        document.getElementById("anomalies").textContent =
            stats.anomalies ?? 0;

        document.getElementById("highRisk").textContent =
            stats.highRisk ?? 0;

        document.getElementById("alerts").textContent =
            stats.highRisk ?? 0;

    } catch (error) {
        console.error("Error loading dashboard statistics:", error);
    }
}

// =====================================================
// SECURITY ALERTS
// =====================================================

async function loadAlerts() {
    try {
        const response = await fetch(`${DASHBOARD_API}/alerts`);

        if (!response.ok) {
            throw new Error("Alerts API error: " + response.status);
        }

        const alerts = await response.json();

        activeAlerts = sortLogsNewestFirst(
            Array.isArray(alerts) ? alerts : []
        );

        console.log("Security alerts:", activeAlerts);

        checkCriticalAlerts(activeAlerts);

    } catch (error) {
        console.error("Error loading security alerts:", error);
    }
}

function checkCriticalAlerts(alerts) {
    if (currentView !== "dashboard") return;

    if (document.getElementById("criticalAlertPopup")) return;

    const importantAlerts = alerts.filter(isHighRisk);

    const latestAlert = sortLogsNewestFirst(importantAlerts).find(log =>
        !acknowledgedAlerts.includes(String(log.id)) &&
        !dismissedAlertIds.includes(Number(log.id))
    );

    if (!latestAlert) return;

    showCriticalAlert(latestAlert);
}

// =====================================================
// CRITICAL ALERT POPUP
// =====================================================

function showCriticalAlert(log) {
    if (document.getElementById("criticalAlertPopup")) return;

    const popup = document.createElement("div");

    popup.id = "criticalAlertPopup";
    popup.dataset.alertId = log.id;

    const eventName = getEventDisplayName(log);

    const shortMessage =
        String(log.eventCode) === "4625"
            ? "A failed login attempt was detected. The account credentials were incorrect."
            : `${eventName} detected. This event requires administrator attention.`;

    popup.innerHTML = `
        <div class="critical-alert-box">

            <div class="critical-alert-title">
                🚨 SECURITY ALERT
            </div>

            <div class="critical-alert-event">
                ${escapeHTML(eventName)}
            </div>

            <div class="critical-alert-details">

                <p><strong>User:</strong>
                    ${escapeHTML(log.username || "Unknown")}</p>

                <p><strong>Event ID:</strong>
                    ${escapeHTML(log.eventCode || "Unknown")}</p>

                <p><strong>Severity:</strong>
                    ${escapeHTML(getLogSeverity(log))}</p>

                <p><strong>AI Detection:</strong>
                    ${escapeHTML(log.aiStatus || "Pending")}</p>

                <p><strong>Source:</strong>
                    ${escapeHTML(log.sourceIp || "Unknown")}</p>

                <p><strong>Time:</strong>
                    ${escapeHTML(formatTimestampIST(log.timestamp))}</p>

                <div class="alert-short-message">
                    ${escapeHTML(shortMessage)}
                </div>

            </div>

            <div class="critical-alert-actions">

                <button onclick="viewAlertDetails(${Number(log.id)})">
                    VIEW DETAILS
                </button>

                <button onclick="acknowledgeAlert(${Number(log.id)})">
                    ACKNOWLEDGE
                </button>

                <button onclick="dismissCriticalAlert(${Number(log.id)})">
                    CLOSE
                </button>

            </div>

        </div>
    `;

    document.body.appendChild(popup);
}

function dismissCriticalAlert(id) {
    const numericId = Number(id);

    if (!dismissedAlertIds.includes(numericId)) {
        dismissedAlertIds.push(numericId);
    }

    const popup = document.getElementById("criticalAlertPopup");

    if (popup) popup.remove();

    console.log("Alert dismissed:", id);
}

function acknowledgeAlert(id) {
    const alertId = String(id);

    if (!acknowledgedAlerts.includes(alertId)) {
        acknowledgedAlerts.push(alertId);

        try {
            localStorage.setItem(
                ACKNOWLEDGED_ALERTS_KEY,
                JSON.stringify(acknowledgedAlerts)
            );
        } catch (error) {
            console.error("Could not save acknowledged alerts:", error);
        }
    }

    const popup = document.getElementById("criticalAlertPopup");

    if (popup) popup.remove();

    console.log("Alert acknowledged:", id);
}

function viewAlertDetails(id) {
    const numericId = Number(id);

    if (!dismissedAlertIds.includes(numericId)) {
        dismissedAlertIds.push(numericId);
    }

    const log = allLogs.find(
        item => String(item.id) === String(id)
    );

    if (!log) {
        console.error("Alert details not found for ID:", id);
        return;
    }

    const popup = document.getElementById("criticalAlertPopup");

    if (popup) popup.remove();

    showThreats();
    showLogDetails(log);
}

function dismissPopupOnNavigation() {
    const popup = document.getElementById("criticalAlertPopup");

    if (!popup) return;

    const id = Number(popup.dataset.alertId);

    if (!dismissedAlertIds.includes(id)) {
        dismissedAlertIds.push(id);
    }

    popup.remove();
}

// =====================================================
// DASHBOARD FILTERS
// =====================================================

function applyFilters() {
    const searchInput = document.getElementById("searchInput");
    const severityFilter = document.getElementById("severityFilter");

    if (!searchInput || !severityFilter) return;

    const searchText = String(
        searchInput.value || ""
    ).toLowerCase().trim();

    const selectedSeverity = String(
        severityFilter.value || "ALL"
    ).toUpperCase().trim();

    const filteredLogs = allLogs.filter(log => {

        const actualSeverity = getLogSeverity(log);

        const severityMatch =
            selectedSeverity === "ALL" ||
            actualSeverity === selectedSeverity;

        const searchableText = [
            log.id,
            log.eventCode,
            log.eventType,
            getEventDisplayName(log),
            log.username,
            log.sourceIp,
            log.message,
            log.aiStatus,
            log.aiReason,
            log.aiModel,
            log.label,
            log.severity,
            log.outcome,
            log.channel,
            log.logonType
        ].join(" ").toLowerCase();

        const searchMatch =
            searchText === "" ||
            searchableText.includes(searchText);

        return severityMatch && searchMatch;
    });

    console.log("Selected severity:", selectedSeverity);
    console.log("Filtered log count:", filteredLogs.length);

    displayLogs(filteredLogs);
}

// =====================================================
// GROUPED EVENT DISPLAY
// =====================================================

function displayLogs(logs) {
    const tableBody = document.getElementById("logTable");

    if (!tableBody) return;

    currentlyDisplayedLogs = sortLogsNewestFirst(logs || []);

    if (currentlyDisplayedLogs.length === 0) {
        tableBody.innerHTML = `
            <tr>
                <td colspan="6"
                    style="text-align:center;padding:30px;color:#64748b;">
                    No matching logs found
                </td>
            </tr>
        `;
        return;
    }

    const groups = new Map();

    currentlyDisplayedLogs.forEach(log => {
        const key = getEventGroupKey(log);

        if (!groups.has(key)) {
            groups.set(key, []);
        }

        groups.get(key).push(log);
    });

    const sortedGroups = [...groups.entries()].sort((a, b) => {
        const latestA = sortLogsNewestFirst(a[1])[0];
        const latestB = sortLogsNewestFirst(b[1])[0];

        return sortLogsNewestFirst([latestA, latestB])[0] === latestA
            ? -1
            : 1;
    });

    let html = "";

    sortedGroups.forEach(([key, groupLogs]) => {
        const sorted = sortLogsNewestFirst(groupLogs);
        const latest = sorted[0];

        const eventName = getEventDisplayName(latest);
        const eventCode = latest.eventCode || "-";
        const count = sorted.length;

        const severity = getHighestSeverity(sorted);
        const severityClass = "severity-" + severity.toLowerCase();

        const hasAnomaly = sorted.some(log =>
            String(log.aiStatus || "").toUpperCase() === "ANOMALY"
        );

        const aiStatus = hasAnomaly ? "ANOMALY" : "NORMAL";
        const aiClass = hasAnomaly ? "ai-anomaly" : "ai-normal";

        const expanded = expandedEventGroups.has(key);

        html += `
            <tr class="event-group-row"
                onclick="toggleEventGroup('${encodeURIComponent(key)}')"
                title="Click to view individual events">

                <td class="timestamp">
                    ${escapeHTML(formatTimestampIST(latest.timestamp))}
                </td>

                <td>
                    ${escapeHTML(latest.username || "-")}
                </td>

                <td class="event-name">
                    <span class="group-arrow">
                        ${expanded ? "▼" : "▶"}
                    </span>
                    ${escapeHTML(eventName)}
                    <small class="event-code">
                        ID: ${escapeHTML(eventCode)}
                    </small>
                </td>

                <td>
                    <span class="badge ${severityClass}">
                        ${escapeHTML(severity)}
                    </span>
                </td>

                <td>
                    <span class="badge ${aiClass}">
                        ${aiStatus}
                    </span>
                </td>

                <td>
                    <span class="occurrence-count">
                        ${count} occurrence${count === 1 ? "" : "s"}
                    </span>
                </td>

            </tr>
        `;

        if (expanded) {
            html += `
                <tr class="expanded-event-row">
                    <td colspan="6">
                        <div class="expanded-event-content">

                            <div class="expanded-event-heading">
                                Individual Records —” ${count} occurrence(s)
                            </div>

                            <table class="individual-event-table">

                                <thead>
                                    <tr>
                                        <th>Timestamp (IST)</th>
                                        <th>User</th>
                                        <th>Severity</th>
                                        <th>AI Status</th>
                                        <th>Risk</th>
                                    </tr>
                                </thead>

                                <tbody>

                                    ${sorted.map(log => {
                                        const sev = getLogSeverity(log).toLowerCase();

                                        const ai = String(
                                            log.aiStatus || "PENDING"
                                        ).toUpperCase();

                                        const aiCls = ai === "ANOMALY"
                                            ? "ai-anomaly"
                                            : "ai-normal";

                                        return `
                                            <tr>
                                                <td>
                                                    ${escapeHTML(formatTimestampIST(log.timestamp))}
                                                </td>

                                                <td>
                                                    ${escapeHTML(log.username || "-")}
                                                </td>

                                                <td>
                                                    <span class="badge severity-${escapeHTML(sev)}">
                                                        ${escapeHTML(getLogSeverity(log))}
                                                    </span>
                                                </td>

                                                <td>
                                                    <span class="badge ${aiCls}">
                                                        ${escapeHTML(ai)}
                                                    </span>
                                                </td>

                                                <td>
                                                    ${escapeHTML(log.label || "LOW")}
                                                </td>
                                            </tr>
                                        `;
                                    }).join("")}

                                </tbody>
                            </table>

                        </div>
                    </td>
                </tr>
            `;
        }
    });

    tableBody.innerHTML = html;
}

function toggleEventGroup(encodedKey) {
    const key = decodeURIComponent(encodedKey);

    if (expandedEventGroups.has(key)) {
        expandedEventGroups.delete(key);
    } else {
        expandedEventGroups.add(key);
    }

    displayLogs(currentlyDisplayedLogs);
}

// =====================================================
// MANUAL REFRESH
// =====================================================

async function refreshDashboard() {
    const button = document.getElementById("refreshButton");

    if (!button) return;

    const originalText = button.innerHTML;

    button.innerHTML = "↻ Refreshing...";
    button.disabled = true;

    try {
        await loadLogs();
    } finally {
        button.innerHTML = originalText;
        button.disabled = false;
    }
}

// =====================================================
// DASHBOARD NAVIGATION
// =====================================================

function showDashboard() {
    dismissPopupOnNavigation();

    currentView = "dashboard";

    document.getElementById("dashboardView").style.display = "block";
    document.getElementById("analyticsView").style.display = "none";
    document.getElementById("threatView").style.display = "none";
    document.getElementById("systemView").style.display = "none";
    document.getElementById("windowAiView").style.display = "none";

    setActiveNav("navDashboard");

    applyFilters();
}

// =====================================================
// AI MONITORING
// =====================================================

function showWindowAI() {
    dismissPopupOnNavigation();

    currentView = "windowAI";

    document.getElementById("dashboardView").style.display = "none";
    document.getElementById("analyticsView").style.display = "none";
    document.getElementById("threatView").style.display = "none";
    document.getElementById("systemView").style.display = "none";
    document.getElementById("windowAiView").style.display = "block";

    setActiveNav("navWindowAI");

    loadWindowPredictions();
}

// =====================================================
// LOG ANALYTICS
// =====================================================

function showAnalytics() {
    dismissPopupOnNavigation();

    currentView = "analytics";

    document.getElementById("dashboardView").style.display = "none";
    document.getElementById("analyticsView").style.display = "block";
    document.getElementById("threatView").style.display = "none";
    document.getElementById("systemView").style.display = "none";
    document.getElementById("windowAiView").style.display = "none";

    setActiveNav("navAnalytics");

    const categories = [
        {
            title: "PowerShell Script Block Events",
            type: "PS_SCRIPT",
            codes: ["4104"]
        },
        {
            title: "PowerShell Provider / Engine Events",
            type: "PS_PROVIDER",
            codes: ["400", "600"]
        },
        {
            title: "Credential Manager Events",
            type: "CREDENTIAL",
            codes: ["5379"]
        },
        {
            title: "Windows Logon Events",
            type: "LOGON",
            codes: ["4624", "4625", "4634", "4647", "4648"]
        }
    ];

    const cards = categories.map(category => {
        const count = allLogs.filter(log =>
            category.codes.includes(String(log.eventCode || ""))
        ).length;

        return `
            <div class="analysis-box"
                 onclick="showLogDetails('${category.title}', '${category.type}')">

                <h4>${category.title}</h4>
                <strong>${count}</strong>
                <p>Matching events</p>

            </div>
        `;
    }).join("");

    document.getElementById("analyticsView").innerHTML = `
        <div class="view-card">
            <h3>Log Analytics</h3>

            <p>
                Explore Windows security and system events
                collected by SmartLog. Select a category
                to inspect its matching records.
            </p>

            <div class="analysis-grid">
                ${cards}
            </div>

            <div id="analyticsDetailsArea"></div>
        </div>
    `;
}

// =====================================================
// THREAT DETECTION
// =====================================================

function showThreats() {
    dismissPopupOnNavigation();

    currentView = "threats";

    document.getElementById("dashboardView").style.display = "none";
    document.getElementById("analyticsView").style.display = "none";
    document.getElementById("threatView").style.display = "block";
    document.getElementById("systemView").style.display = "none";
    document.getElementById("windowAiView").style.display = "none";

    setActiveNav("navThreats");

    const anomalies = allLogs.filter(log =>
        String(log.aiStatus || "").toUpperCase() === "ANOMALY"
    );

    const highRisk = allLogs.filter(isHighRisk);

    const critical = allLogs.filter(log =>
        getLogSeverity(log) === "CRITICAL"
    );

    document.getElementById("threatView").innerHTML = `
        <div class="view-card">

            <h3>Threat Detection</h3>

            <p>
                Security events identified as anomalous
                or high risk. Click a category to view the corresponding logs.
            </p>

            <div class="analysis-grid">

                <div class="analysis-box"
                     onclick="showLogDetails('AI Anomalies', 'ANOMALY')">
                    <h4>AI ANOMALIES</h4>
                    <strong class="status-info">${anomalies.length}</strong>
                </div>

                <div class="analysis-box"
                     onclick="showLogDetails('High Risk Events', 'HIGH_RISK')">
                    <h4>HIGH RISK EVENTS</h4>
                    <strong>${highRisk.length}</strong>
                </div>

                <div class="analysis-box"
                     onclick="showLogDetails('Critical Events', 'CRITICAL')">
                    <h4>CRITICAL EVENTS</h4>
                    <strong style="color:#f87171">${critical.length}</strong>
                </div>

            </div>

            <div id="detailsArea"></div>

        </div>
    `;
}

// =====================================================
// SYSTEM STATUS
// =====================================================

async function showSystemStatus() {
    dismissPopupOnNavigation();

    currentView = "system";

    document.getElementById("dashboardView").style.display = "none";
    document.getElementById("analyticsView").style.display = "none";
    document.getElementById("threatView").style.display = "none";
    document.getElementById("windowAiView").style.display = "none";

    const systemView = document.getElementById("systemView");

    systemView.style.display = "block";

    setActiveNav("navSystem");

    try {
        const response = await fetch(HEALTH_API);

        if (!response.ok) {
            throw new Error("Health API error: " + response.status);
        }

        const health = await response.json();

        systemView.innerHTML = `
            <div class="section-header">
                <h2>System Status</h2>
                <p>Live SmartLog service health</p>
            </div>

            <div class="health-grid">
                ${createHealthCard("Spring Boot", health.springBoot)}
                ${createHealthCard("MySQL", health.mysql)}
                ${createHealthCard("AI Service", health.aiService)}
                ${createHealthCard("Elasticsearch", health.elasticsearch)}
                ${createHealthCard("Logstash", health.logstash)}
            </div>
        `;

    } catch (error) {
        console.error("Error loading system health:", error);

        systemView.innerHTML = `
            <div class="section-header">
                <h2>System Status</h2>
                <p style="color:#f87171;">
                    Unable to retrieve system health
                </p>
            </div>
        `;
    }
}

function createHealthCard(name, status) {
    const online = String(status || "").toUpperCase() === "ONLINE";

    const statusClass = online ? "online" : "offline";

    return `
        <div class="health-card">
            <div class="health-card-name">${escapeHTML(name)}</div>

            <div class="health-status ${statusClass}">
                ● ${escapeHTML(status || "UNKNOWN")}
            </div>
        </div>
    `;
}

// =====================================================
// LOG DETAILS
// =====================================================

function showLogDetails(titleOrLog, type) {
    const area = document.getElementById(
        currentView === "analytics"
            ? "analyticsDetailsArea"
            : "detailsArea"
    );

    if (!area) {
        console.error("Log details container not found.");
        return;
    }

    // CASE 1: A specific log object was selected.

    if (typeof titleOrLog === "object" && titleOrLog !== null) {
        const log = titleOrLog;

        area.innerHTML = `
            <div class="content-card">

                <div class="content-header">

                    <div class="content-title">
                        <h3>Security Alert Details</h3>
                        <p>Selected security event</p>
                    </div>

                    <button class="refresh-btn" onclick="closeDetails()">
                        Close
                    </button>

                </div>

                <div style="padding:25px;line-height:1.8;">

                    <p><strong>Timestamp:</strong>
                        ${escapeHTML(formatTimestampIST(log.timestamp))}</p>

                    <p><strong>User:</strong>
                        ${escapeHTML(log.username || "Unknown")}</p>

                    <p><strong>Event:</strong>
                        ${escapeHTML(log.eventType || "Unknown")}</p>

                    <p><strong>Event Code:</strong>
                        ${escapeHTML(log.eventCode || "Unknown")}</p>

                    <p><strong>Severity:</strong>
                        ${escapeHTML(getLogSeverity(log))}</p>

                    <p><strong>AI Status:</strong>
                        ${escapeHTML(log.aiStatus || "Unknown")}</p>

                    <p><strong>Risk:</strong>
                        ${escapeHTML(log.label || "Unknown")}</p>

                    <p><strong>Source IP:</strong>
                        ${escapeHTML(log.sourceIp || "Unknown")}</p>

                    <p><strong>Elasticsearch ID:</strong>
                        ${escapeHTML(log.elasticsearchId || "Unknown")}</p>

                    <p><strong>Message:</strong>
                        ${escapeHTML(log.message || "No message available")}</p>

                </div>
            </div>
        `;

        return;
    }

    // CASE 2: Analytics or Threat category selected.

    const title = titleOrLog;

    let logs = [];

    const eventCode = log =>
        String(log.eventCode || "").trim();

    const eventType = log =>
        String(log.eventType || "").toUpperCase();

    const severity = log =>
        getLogSeverity(log);

    const risk = log =>
        String(log.label || "").toUpperCase();

    const aiStatus = log =>
        String(log.aiStatus || "").toUpperCase();

    if (type === "PS_SCRIPT") {
        logs = allLogs.filter(log => eventCode(log) === "4104");
    }

    else if (type === "PS_PROVIDER") {
        logs = allLogs.filter(log =>
            ["400", "600"].includes(eventCode(log))
        );
    }

    else if (type === "CREDENTIAL") {
        logs = allLogs.filter(log => eventCode(log) === "5379");
    }

    else if (type === "LOGON") {
        logs = allLogs.filter(log =>
            ["4624", "4625", "4634", "4647", "4648"].includes(eventCode(log)) ||
            eventType(log).includes("LOGON") ||
            eventType(log).includes("LOGIN")
        );
    }

    else if (type === "LOGIN") {
        logs = allLogs.filter(log =>
            eventType(log).includes("LOGIN") ||
            eventType(log).includes("LOGON")
        );
    }

    else if (type === "FILE") {
        logs = allLogs.filter(log => eventType(log).includes("FILE"));
    }

    else if (type === "SUSPICIOUS") {
        logs = allLogs.filter(log => eventType(log).includes("SUSPICIOUS"));
    }

    else if (type === "ANOMALY") {
        logs = allLogs.filter(log => aiStatus(log) === "ANOMALY");
    }

    else if (type === "HIGH_AI_RISK" || type === "HIGH_RISK") {
        logs = allLogs.filter(log =>
            ["HIGH", "CRITICAL"].includes(severity(log))
        );
    }

    else if (type === "CRITICAL_AI_RISK") {
        logs = allLogs.filter(log => severity(log) === "CRITICAL");
    }

    else if (type === "HIGH_SEVERITY") {
        logs = allLogs.filter(log =>
            ["HIGH", "CRITICAL"].includes(severity(log))
        );
    }

    else if (type === "CRITICAL") {
        logs = allLogs.filter(log => severity(log) === "CRITICAL");
    }

    logs = sortLogsNewestFirst(logs);

    console.log("Selected category:", title);
    console.log("Matching logs:", logs);

    if (logs.length === 0) {
        area.innerHTML = `
            <div class="content-card" style="margin-top:25px;">
                <div style="padding:30px;text-align:center;color:#64748b;">
                    <h3>No matching logs found</h3>
                    <p>No records were found for ${escapeHTML(title)}.</p>
                </div>
            </div>
        `;
        return;
    }

    let rows = "";

    logs.forEach(log => {
        const severityValue = getLogSeverity(log).toLowerCase();

        const aiValue = String(
            log.aiStatus || "PENDING"
        ).toUpperCase();

        const aiClass = aiValue === "ANOMALY"
            ? "ai-anomaly"
            : "ai-normal";

        const riskValue = String(
            log.label || "LOW"
        ).toLowerCase();

        rows += `
            <tr>

                <td class="timestamp">
                    ${escapeHTML(formatTimestampIST(log.timestamp))}
                </td>

                <td>${escapeHTML(log.username || "-")}</td>

                <td class="event-name">
                    ${escapeHTML(log.eventType || "-")}
                </td>

                <td>
                    <span class="badge severity-${escapeHTML(severityValue)}">
                        ${escapeHTML(getLogSeverity(log))}
                    </span>
                </td>

                <td>
                    <span class="badge ${aiClass}">
                        ${escapeHTML(aiValue)}
                    </span>
                </td>

                <td>
                    <span class="risk-${escapeHTML(riskValue)}">
                        ${escapeHTML(log.label || "LOW")}
                    </span>
                </td>

            </tr>
        `;
    });

    area.innerHTML = `
        <div class="content-card">

            <div class="content-header">

                <div class="content-title">
                    <h3>${escapeHTML(title)}</h3>
                    <p>${logs.length} matching log(s)</p>
                </div>

                <button class="refresh-btn" onclick="closeDetails()">
                    Close
                </button>

            </div>

            <div class="table-wrapper">
                <table>

                    <thead>
                        <tr>
                            <th>Timestamp (IST)</th>
                            <th>User</th>
                            <th>Event</th>
                            <th>Severity</th>
                            <th>AI Status</th>
                            <th>Risk</th>
                        </tr>
                    </thead>

                    <tbody>
                        ${rows}
                    </tbody>

                </table>
            </div>

        </div>
    `;
}

// =====================================================
// CLOSE DETAILS
// =====================================================

function closeDetails() {
    const area = document.getElementById(
        currentView === "analytics"
            ? "analyticsDetailsArea"
            : "detailsArea"
    );

    if (area) {
        area.innerHTML = "";
    }
}

// =====================================================
// NAVIGATION
// =====================================================

function setActiveNav(activeId) {
    document.querySelectorAll(".nav-item").forEach(item => {
        item.classList.remove("active");
    });

    const active = document.getElementById(activeId);

    if (active) {
        active.classList.add("active");
    }
}

// =====================================================
// EVENT LISTENERS
// =====================================================

document.getElementById("navDashboard").addEventListener("click", showDashboard);
document.getElementById("navAnalytics").addEventListener("click", showAnalytics);
document.getElementById("navThreats").addEventListener("click", showThreats);
document.getElementById("navSystem").addEventListener("click", showSystemStatus);
document.getElementById("navWindowAI").addEventListener("click", showWindowAI);

document.getElementById("refreshButton").addEventListener("click", refreshDashboard);

document.getElementById("severityFilter").addEventListener("change", applyFilters);
document.getElementById("searchInput").addEventListener("input", applyFilters);

// =====================================================
// START SMARTLOG
// =====================================================

loadLogs();

setInterval(loadLogs, 5000);

// =====================================================
// MINUTE-WINDOW AI MONITORING
// =====================================================

async function loadWindowPredictions() {
    try {
        const response = await fetch(`${API_BASE}/window-predictions`);

        if (!response.ok) {
            throw new Error("Failed to load window predictions");
        }

        const data = await response.json();

        if (!Array.isArray(data)) {
            throw new Error("Window predictions API did not return an array.");
        }

        const predictions = sortLogsNewestFirst(data);

        const total = predictions.length;

        const normal = predictions.filter(
            p => p.prediction === "NORMAL"
        ).length;

        const anomaly = predictions.filter(
            p => p.prediction === "ANOMALY"
        ).length;

        document.getElementById("windowTotal").textContent = total;
        document.getElementById("windowNormal").textContent = normal;
        document.getElementById("windowAnomaly").textContent = anomaly;

        const table = document.getElementById("windowPredictionTable");

        if (!table) return;

        if (total === 0) {
            table.innerHTML = `
                <tr>
                    <td colspan="5" style="text-align:center;padding:20px;">
                        No predictions available yet.
                    </td>
                </tr>
            `;
            return;
        }

        table.innerHTML = predictions.map(p => {
            const predictionClass =
                p.prediction === "ANOMALY" ? "high" : "low";

            return `
                <tr>
                    <td>${escapeHTML(formatTimestampIST(p.windowStart))}</td>
                    <td>${p.totalEvents ?? 0}</td>
                    <td>
                        <span class="severity-badge ${predictionClass}">
                            ${escapeHTML(p.prediction || "UNKNOWN")}
                        </span>
                    </td>
                    <td>${Number(p.anomalyScore || 0).toFixed(5)}</td>
                    <td>${escapeHTML(p.model || "-")}</td>
                </tr>
            `;
        }).join("");

    } catch (error) {
        console.error("Window AI monitoring error:", error);
    }
}

// AI MONITORING AUTO REFRESH
loadWindowPredictions();

setInterval(loadWindowPredictions, 30000);
