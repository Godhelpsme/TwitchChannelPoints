const PRIORITIES = [
    "STREAK",
    "DROPS",
    "ORDER",
    "SUBSCRIBED",
    "POINTS_ASCENDING",
    "POINTS_DESCENDING",
];

const STRATEGIES = [
    "SMART",
    "MOST_VOTED",
    "HIGH_ODDS",
    "PERCENTAGE",
    "SMART_MONEY",
    "NUMBER_1",
    "NUMBER_2",
    "NUMBER_3",
    "NUMBER_4",
    "NUMBER_5",
    "NUMBER_6",
    "NUMBER_7",
    "NUMBER_8",
];

const DELAY_MODES = ["FROM_END", "FROM_START", "PERCENTAGE"];
const OUTCOME_KEYS = [
    "TOTAL_USERS",
    "TOTAL_POINTS",
    "PERCENTAGE_USERS",
    "ODDS_PERCENTAGE",
    "ODDS",
    "TOP_POINTS",
    "DECISION_USERS",
    "DECISION_POINTS",
];
const CONDITIONS = ["LTE", "GTE", "LT", "GT"];
const LOG_LEVELS = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"];

let state = {
    accounts: [],
    selectedUsername: null,
    configPath: "",
    generatedPath: "",
};

const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => Array.from(document.querySelectorAll(selector));

function defaultAccount() {
    return {
        username: "",
        enabled: true,
        streamers: [],
        blacklist: [],
        followers: false,
        followers_order: "ASC",
        claim_drops_startup: false,
        enable_analytics: true,
        analytics_host: "127.0.0.1",
        analytics_port: nextAnalyticsPort(),
        analytics_refresh: 5,
        analytics_days_ago: 7,
        disable_ssl_cert_verification: false,
        disable_at_in_nickname: false,
        priority: ["STREAK", "DROPS", "ORDER"],
        logger: {
            save: true,
            less: false,
            console_level: "INFO",
            console_username: true,
            time_zone: "",
            file_level: "DEBUG",
            emoji: true,
            colored: true,
            auto_clear: true,
        },
        streamer_settings: {
            make_predictions: true,
            follow_raid: true,
            claim_drops: true,
            claim_moments: true,
            watch_streak: true,
            community_goals: false,
            chat: "ONLINE",
            bet: {
                strategy: "SMART",
                percentage: 5,
                percentage_gap: 20,
                max_points: 50000,
                minimum_points: 0,
                stealth_mode: false,
                delay: 6,
                delay_mode: "FROM_END",
                filter_condition: {
                    enabled: false,
                    by: "TOTAL_USERS",
                    where: "LTE",
                    value: 800,
                },
            },
        },
    };
}

function nextAnalyticsPort() {
    const used = new Set(state.accounts.map((account) => Number(account.analytics_port)));
    let port = 5000;
    while (used.has(port)) port += 1;
    return port;
}

function fillSelect(id, values) {
    const select = $(id);
    select.innerHTML = values
        .map((value) => `<option value="${value}">${value}</option>`)
        .join("");
}

function buildPriorityControls() {
    const group = $("#priorityGroup");
    group.innerHTML = PRIORITIES
        .map((priority) => {
            return `<label><input type="checkbox" name="priority" value="${priority}"> ${priority}</label>`;
        })
        .join("");
}

function toast(message) {
    const element = $("#toast");
    element.textContent = message;
    element.classList.add("show");
    clearTimeout(toast.timer);
    toast.timer = setTimeout(() => element.classList.remove("show"), 2600);
}

async function requestJson(url, options = {}) {
    const response = await fetch(url, {
        headers: { "Content-Type": "application/json" },
        ...options,
    });
    const contentType = response.headers.get("content-type") || "";
    const body = contentType.includes("application/json")
        ? await response.json()
        : await response.text();
    if (!response.ok) {
        const message = typeof body === "object" && body.error ? body.error : String(body);
        throw new Error(message);
    }
    return body;
}

async function loadAccounts() {
    const payload = await requestJson("/api/accounts");
    state.accounts = payload.accounts || [];
    state.configPath = payload.config_path || "";
    state.generatedPath = payload.generated_path || "";

    if (
        state.selectedUsername &&
        !state.accounts.some((account) => account.username === state.selectedUsername)
    ) {
        state.selectedUsername = null;
    }
    if (!state.selectedUsername && state.accounts.length > 0) {
        state.selectedUsername = state.accounts[0].username;
    }

    renderAccountList();
    renderSelectedAccount();
}

function renderAccountList() {
    const list = $("#accountList");
    if (state.accounts.length === 0) {
        list.innerHTML = `<div class="empty-state">No accounts</div>`;
        return;
    }

    list.innerHTML = state.accounts
        .map((account) => {
            const status = account.status || {};
            const warnings = status.warnings || [];
            const classes = ["account-item"];
            if (account.username === state.selectedUsername) classes.push("active");
            const runner = status.runner && status.runner.exists ? "Runner" : "No runner";
            const cookie = status.cookie && status.cookie.exists ? "Cookie" : "No cookie";
            const enabled = account.enabled ? "Enabled" : "Paused";
            const warn = warnings.length > 0 ? `<span class="status-chip warn">Check</span>` : "";
            return `
                <button type="button" class="${classes.join(" ")}" data-username="${account.username}">
                    <strong>${account.username}</strong>
                    <div class="account-meta">
                        <span class="status-chip ${account.enabled ? "good" : ""}">${enabled}</span>
                        <span class="status-chip ${status.runner && status.runner.exists ? "good" : "warn"}">${runner}</span>
                        <span class="status-chip ${status.cookie && status.cookie.exists ? "good" : ""}">${cookie}</span>
                        ${warn}
                    </div>
                </button>`;
        })
        .join("");

    $$(".account-item").forEach((button) => {
        button.addEventListener("click", () => {
            state.selectedUsername = button.dataset.username;
            renderAccountList();
            renderSelectedAccount();
        });
    });
}

function currentAccount() {
    return (
        state.accounts.find((account) => account.username === state.selectedUsername) ||
        defaultAccount()
    );
}

function setChecked(id, value) {
    $(id).checked = Boolean(value);
}

function setValue(id, value) {
    $(id).value = value == null ? "" : value;
}

function listToText(values) {
    return (values || []).join("\n");
}

function textToList(value) {
    const seen = new Set();
    return String(value || "")
        .split(/[\n,]+/)
        .map((item) => item.trim().toLowerCase())
        .filter((item) => {
            if (!item || seen.has(item)) return false;
            seen.add(item);
            return true;
        });
}

function renderSelectedAccount() {
    const account = currentAccount();
    const isExisting = Boolean(account.username);
    $("#editorTitle").textContent = isExisting ? account.username : "New account";
    $("#deleteButton").disabled = !isExisting;
    $("#generateButton").disabled = !isExisting;

    setValue("#username", account.username);
    $("#username").disabled = isExisting;
    setChecked("#enabled", account.enabled);
    setValue("#analytics_host", account.analytics_host);
    setValue("#analytics_port", account.analytics_port);
    setValue("#analytics_refresh", account.analytics_refresh);
    setValue("#analytics_days_ago", account.analytics_days_ago);
    setChecked("#enable_analytics", account.enable_analytics);
    setChecked("#claim_drops_startup", account.claim_drops_startup);
    setChecked("#disable_ssl_cert_verification", account.disable_ssl_cert_verification);
    setChecked("#disable_at_in_nickname", account.disable_at_in_nickname);
    setValue("#streamers", listToText(account.streamers));
    setValue("#blacklist", listToText(account.blacklist));
    setChecked("#followers", account.followers);
    setValue("#followers_order", account.followers_order);

    $$("input[name='priority']").forEach((input) => {
        input.checked = account.priority.includes(input.value);
    });

    const streamer = account.streamer_settings;
    setChecked("#make_predictions", streamer.make_predictions);
    setChecked("#follow_raid", streamer.follow_raid);
    setChecked("#claim_drops", streamer.claim_drops);
    setChecked("#claim_moments", streamer.claim_moments);
    setChecked("#watch_streak", streamer.watch_streak);
    setChecked("#community_goals", streamer.community_goals);
    setValue("#chat", streamer.chat);

    const bet = streamer.bet;
    setValue("#strategy", bet.strategy);
    setValue("#percentage", bet.percentage);
    setValue("#percentage_gap", bet.percentage_gap);
    setValue("#max_points", bet.max_points);
    setValue("#minimum_points", bet.minimum_points);
    setChecked("#stealth_mode", bet.stealth_mode);
    setValue("#delay", bet.delay);
    setValue("#delay_mode", bet.delay_mode);
    setChecked("#filter_enabled", bet.filter_condition.enabled);
    setValue("#filter_by", bet.filter_condition.by);
    setValue("#filter_where", bet.filter_condition.where);
    setValue("#filter_value", bet.filter_condition.value);

    const logger = account.logger;
    setChecked("#save_logs", logger.save);
    setChecked("#less_logs", logger.less);
    setValue("#console_level", logger.console_level);
    setChecked("#console_username", logger.console_username);
    setValue("#time_zone", logger.time_zone);
    setValue("#file_level", logger.file_level);
    setChecked("#emoji_logs", logger.emoji);
    setChecked("#colored_logs", logger.colored);
    setChecked("#auto_clear_logs", logger.auto_clear);

    renderStatus(account);
    refreshLog();
}

function renderStatus(account) {
    const status = account.status || {};
    const chips = [];
    chips.push(`<span class="status-chip ${account.enabled ? "good" : ""}">${account.enabled ? "Enabled" : "Paused"}</span>`);
    chips.push(`<span class="status-chip ${status.runner && status.runner.exists ? "good" : "warn"}">${status.runner && status.runner.exists ? "Runner ready" : "Runner missing"}</span>`);
    chips.push(`<span class="status-chip ${status.cookie && status.cookie.exists ? "good" : ""}">${status.cookie && status.cookie.exists ? "Cookie ready" : "Login needed"}</span>`);
    (status.warnings || []).forEach((warning) => {
        chips.push(`<span class="status-chip warn">${warning}</span>`);
    });
    $("#statusStrip").innerHTML = chips.join("");

    $("#configPath").textContent = state.configPath || "-";
    $("#generatedPath").textContent = state.generatedPath || "-";
    $("#runnerPath").textContent = status.runner ? status.runner.path : "-";
    $("#cookiePath").textContent = status.cookie ? status.cookie.path : "-";
    $("#analyticsCount").textContent = status.analytics_files ? status.analytics_files.length : "0";
}

function selectedPriorities() {
    const priorities = $$("input[name='priority']:checked").map((input) => input.value);
    return priorities.length > 0 ? priorities : ["ORDER"];
}

function numberValue(id) {
    const value = Number($(id).value);
    return Number.isFinite(value) ? value : 0;
}

function formToAccount() {
    return {
        username: $("#username").value.trim().toLowerCase(),
        enabled: $("#enabled").checked,
        streamers: textToList($("#streamers").value),
        blacklist: textToList($("#blacklist").value),
        followers: $("#followers").checked,
        followers_order: $("#followers_order").value,
        claim_drops_startup: $("#claim_drops_startup").checked,
        enable_analytics: $("#enable_analytics").checked,
        analytics_host: $("#analytics_host").value.trim() || "127.0.0.1",
        analytics_port: numberValue("#analytics_port"),
        analytics_refresh: numberValue("#analytics_refresh"),
        analytics_days_ago: numberValue("#analytics_days_ago"),
        disable_ssl_cert_verification: $("#disable_ssl_cert_verification").checked,
        disable_at_in_nickname: $("#disable_at_in_nickname").checked,
        priority: selectedPriorities(),
        logger: {
            save: $("#save_logs").checked,
            less: $("#less_logs").checked,
            console_level: $("#console_level").value,
            console_username: $("#console_username").checked,
            time_zone: $("#time_zone").value.trim(),
            file_level: $("#file_level").value,
            emoji: $("#emoji_logs").checked,
            colored: $("#colored_logs").checked,
            auto_clear: $("#auto_clear_logs").checked,
        },
        streamer_settings: {
            make_predictions: $("#make_predictions").checked,
            follow_raid: $("#follow_raid").checked,
            claim_drops: $("#claim_drops").checked,
            claim_moments: $("#claim_moments").checked,
            watch_streak: $("#watch_streak").checked,
            community_goals: $("#community_goals").checked,
            chat: $("#chat").value,
            bet: {
                strategy: $("#strategy").value,
                percentage: numberValue("#percentage"),
                percentage_gap: numberValue("#percentage_gap"),
                max_points: numberValue("#max_points"),
                minimum_points: numberValue("#minimum_points"),
                stealth_mode: $("#stealth_mode").checked,
                delay: numberValue("#delay"),
                delay_mode: $("#delay_mode").value,
                filter_condition: {
                    enabled: $("#filter_enabled").checked,
                    by: $("#filter_by").value,
                    where: $("#filter_where").value,
                    value: numberValue("#filter_value"),
                },
            },
        },
    };
}

async function saveAccount(event) {
    event.preventDefault();
    const account = formToAccount();
    try {
        const payload = await requestJson("/api/accounts", {
            method: "POST",
            body: JSON.stringify(account),
        });
        state.selectedUsername = payload.account.username;
        toast("Saved");
        await loadAccounts();
    } catch (error) {
        toast(error.message);
    }
}

async function deleteAccount() {
    const account = currentAccount();
    if (!account.username) return;
    if (!window.confirm(`Delete ${account.username}?`)) return;
    try {
        await requestJson(`/api/accounts/${account.username}`, { method: "DELETE" });
        state.selectedUsername = null;
        toast("Deleted");
        await loadAccounts();
    } catch (error) {
        toast(error.message);
    }
}

async function generateSelected() {
    const account = currentAccount();
    if (!account.username) return;
    try {
        await requestJson(`/api/accounts/${account.username}/generate`, { method: "POST" });
        toast("Runner generated");
        await loadAccounts();
    } catch (error) {
        toast(error.message);
    }
}

async function generateAll() {
    try {
        await requestJson("/api/generate", { method: "POST" });
        toast("All enabled runners generated");
        await loadAccounts();
    } catch (error) {
        toast(error.message);
    }
}

async function refreshLog() {
    const account = currentAccount();
    if (!account.username) {
        $("#logTail").textContent = "";
        return;
    }
    try {
        const response = await fetch(`/api/accounts/${account.username}/logs?lines=160`);
        $("#logTail").textContent = await response.text();
    } catch (error) {
        $("#logTail").textContent = error.message;
    }
}

function newAccount() {
    state.selectedUsername = null;
    renderAccountList();
    const account = defaultAccount();
    account.analytics_port = nextAnalyticsPort();
    state.accounts = state.accounts.filter((item) => item.username !== "");
    renderSelectedAccount();
    $("#username").focus();
}

function initControls() {
    fillSelect("#strategy", STRATEGIES);
    fillSelect("#delay_mode", DELAY_MODES);
    fillSelect("#filter_by", OUTCOME_KEYS);
    fillSelect("#filter_where", CONDITIONS);
    fillSelect("#console_level", LOG_LEVELS);
    fillSelect("#file_level", LOG_LEVELS);
    buildPriorityControls();
}

function bindEvents() {
    $("#accountForm").addEventListener("submit", saveAccount);
    $("#newAccountButton").addEventListener("click", newAccount);
    $("#reloadButton").addEventListener("click", async () => {
        await loadAccounts();
        toast("Reloaded");
    });
    $("#deleteButton").addEventListener("click", deleteAccount);
    $("#generateButton").addEventListener("click", generateSelected);
    $("#generateAllButton").addEventListener("click", generateAll);
    $("#refreshLogButton").addEventListener("click", refreshLog);
}

document.addEventListener("DOMContentLoaded", async () => {
    initControls();
    bindEvents();
    try {
        await loadAccounts();
    } catch (error) {
        toast(error.message);
        renderSelectedAccount();
    }
});
