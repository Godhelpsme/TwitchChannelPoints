import json
import logging
import mimetypes
import os
import re
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs, unquote, urlparse
logger = logging.getLogger(__name__)


ROOT_PATH = Path(__file__).resolve().parents[2]
ASSETS_PATH = ROOT_PATH / "assets"
CONFIG_PATH = ROOT_PATH / "webui_config"
ACCOUNTS_FILE = CONFIG_PATH / "accounts.json"
GENERATED_PATH = ROOT_PATH / "generated_run"

USERNAME_RE = re.compile(r"^[a-zA-Z0-9_]{3,25}$")

PRIORITIES = {
    "ORDER",
    "STREAK",
    "DROPS",
    "SUBSCRIBED",
    "POINTS_ASCENDING",
    "POINTS_DESCENDING",
}
FOLLOWERS_ORDERS = {"ASC", "DESC"}
CHAT_PRESENCES = {"ALWAYS", "NEVER", "ONLINE", "OFFLINE"}
BET_STRATEGIES = {
    "MOST_VOTED",
    "HIGH_ODDS",
    "PERCENTAGE",
    "SMART_MONEY",
    "SMART",
    "NUMBER_1",
    "NUMBER_2",
    "NUMBER_3",
    "NUMBER_4",
    "NUMBER_5",
    "NUMBER_6",
    "NUMBER_7",
    "NUMBER_8",
}
DELAY_MODES = {"FROM_START", "FROM_END", "PERCENTAGE"}
OUTCOME_KEYS = {
    "PERCENTAGE_USERS",
    "ODDS_PERCENTAGE",
    "ODDS",
    "TOP_POINTS",
    "TOTAL_USERS",
    "TOTAL_POINTS",
    "DECISION_USERS",
    "DECISION_POINTS",
}
CONDITIONS = {"GT", "LT", "GTE", "LTE"}
LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}


def _default_account(username=""):
    return {
        "username": username,
        "enabled": True,
        "streamers": [],
        "blacklist": [],
        "followers": False,
        "followers_order": "ASC",
        "claim_drops_startup": False,
        "enable_analytics": True,
        "analytics_host": "127.0.0.1",
        "analytics_port": 5000,
        "analytics_refresh": 5,
        "analytics_days_ago": 7,
        "disable_ssl_cert_verification": False,
        "disable_at_in_nickname": False,
        "priority": ["STREAK", "DROPS", "ORDER"],
        "logger": {
            "save": True,
            "less": False,
            "console_level": "INFO",
            "console_username": True,
            "time_zone": "",
            "file_level": "DEBUG",
            "emoji": True,
            "colored": True,
            "auto_clear": True,
        },
        "streamer_settings": {
            "make_predictions": True,
            "follow_raid": True,
            "claim_drops": True,
            "claim_moments": True,
            "watch_streak": True,
            "community_goals": False,
            "chat": "ONLINE",
            "bet": {
                "strategy": "SMART",
                "percentage": 5,
                "percentage_gap": 20,
                "max_points": 50000,
                "minimum_points": 0,
                "stealth_mode": False,
                "delay": 6,
                "delay_mode": "FROM_END",
                "filter_condition": {
                    "enabled": False,
                    "by": "TOTAL_USERS",
                    "where": "LTE",
                    "value": 800,
                },
            },
        },
    }


def _read_state():
    if ACCOUNTS_FILE.is_file() is False:
        return {"version": 1, "accounts": []}

    try:
        with ACCOUNTS_FILE.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError):
        logger.exception("Unable to read WebUI accounts file")
        return {"version": 1, "accounts": []}

    if isinstance(data, list):
        data = {"version": 1, "accounts": data}
    if not isinstance(data, dict):
        return {"version": 1, "accounts": []}
    data.setdefault("version", 1)
    data.setdefault("accounts", [])
    return data


def _write_state(state):
    CONFIG_PATH.mkdir(parents=True, exist_ok=True)
    temp_file = ACCOUNTS_FILE.with_suffix(".json.tmp")
    with temp_file.open("w", encoding="utf-8") as handle:
        json.dump(state, handle, indent=2, sort_keys=True)
        handle.write("\n")
    os.replace(temp_file, ACCOUNTS_FILE)


def _as_bool(value, default=False):
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    if isinstance(value, str):
        return value.lower() in {"1", "true", "yes", "on"}
    return bool(value)


def _as_int(value, default, minimum=None, maximum=None):
    try:
        result = int(value)
    except (TypeError, ValueError):
        result = default
    if minimum is not None:
        result = max(result, minimum)
    if maximum is not None:
        result = min(result, maximum)
    return result


def _as_float(value, default, minimum=None, maximum=None):
    try:
        result = float(value)
    except (TypeError, ValueError):
        result = default
    if minimum is not None:
        result = max(result, minimum)
    if maximum is not None:
        result = min(result, maximum)
    return result


def _as_enum(value, allowed, default):
    value = str(value or default).upper()
    return value if value in allowed else default


def _as_list(value):
    if value is None:
        return []
    if isinstance(value, str):
        items = re.split(r"[\n,]+", value)
    elif isinstance(value, list):
        items = value
    else:
        items = []

    result = []
    seen = set()
    for item in items:
        item = str(item).strip().lower()
        if not item or item in seen:
            continue
        seen.add(item)
        result.append(item)
    return result


def _merge_dict(defaults, raw):
    merged = dict(defaults)
    if isinstance(raw, dict):
        merged.update(raw)
    return merged


def _normalize_account(raw, existing=None):
    base = _merge_dict(_default_account(), existing or {})
    raw = _merge_dict(base, raw or {})

    username = str(raw.get("username", "")).strip().lower()
    if USERNAME_RE.match(username) is None:
        raise ValueError("Username must be 3-25 letters, numbers, or underscores.")

    account = _default_account(username)
    account["enabled"] = _as_bool(raw.get("enabled"), True)
    account["streamers"] = _as_list(raw.get("streamers"))
    account["blacklist"] = _as_list(raw.get("blacklist"))
    account["followers"] = _as_bool(raw.get("followers"), False)
    account["followers_order"] = _as_enum(
        raw.get("followers_order"), FOLLOWERS_ORDERS, "ASC"
    )
    account["claim_drops_startup"] = _as_bool(
        raw.get("claim_drops_startup"), False
    )
    account["enable_analytics"] = _as_bool(raw.get("enable_analytics"), True)
    account["analytics_host"] = str(raw.get("analytics_host") or "127.0.0.1").strip()
    account["analytics_port"] = _as_int(raw.get("analytics_port"), 5000, 1, 65535)
    account["analytics_refresh"] = _as_int(raw.get("analytics_refresh"), 5, 1, 1440)
    account["analytics_days_ago"] = _as_int(raw.get("analytics_days_ago"), 7, 1, 5475)
    account["disable_ssl_cert_verification"] = _as_bool(
        raw.get("disable_ssl_cert_verification"), False
    )
    account["disable_at_in_nickname"] = _as_bool(
        raw.get("disable_at_in_nickname"), False
    )

    priority = [
        _as_enum(value, PRIORITIES, "ORDER") for value in _as_list(raw.get("priority"))
    ]
    account["priority"] = priority or ["STREAK", "DROPS", "ORDER"]

    logger_raw = _merge_dict(base.get("logger", {}), raw.get("logger", {}))
    account["logger"] = {
        "save": _as_bool(logger_raw.get("save"), True),
        "less": _as_bool(logger_raw.get("less"), False),
        "console_level": _as_enum(logger_raw.get("console_level"), LOG_LEVELS, "INFO"),
        "console_username": _as_bool(logger_raw.get("console_username"), True),
        "time_zone": str(logger_raw.get("time_zone") or "").strip(),
        "file_level": _as_enum(logger_raw.get("file_level"), LOG_LEVELS, "DEBUG"),
        "emoji": _as_bool(logger_raw.get("emoji"), True),
        "colored": _as_bool(logger_raw.get("colored"), True),
        "auto_clear": _as_bool(logger_raw.get("auto_clear"), True),
    }

    streamer_raw = _merge_dict(
        base.get("streamer_settings", {}), raw.get("streamer_settings", {})
    )
    bet_raw = _merge_dict(streamer_raw.get("bet", {}), raw.get("bet", {}))
    bet_raw = _merge_dict(
        _default_account()["streamer_settings"]["bet"],
        streamer_raw.get("bet", bet_raw),
    )
    filter_raw = _merge_dict(
        _default_account()["streamer_settings"]["bet"]["filter_condition"],
        bet_raw.get("filter_condition", {}),
    )
    account["streamer_settings"] = {
        "make_predictions": _as_bool(streamer_raw.get("make_predictions"), True),
        "follow_raid": _as_bool(streamer_raw.get("follow_raid"), True),
        "claim_drops": _as_bool(streamer_raw.get("claim_drops"), True),
        "claim_moments": _as_bool(streamer_raw.get("claim_moments"), True),
        "watch_streak": _as_bool(streamer_raw.get("watch_streak"), True),
        "community_goals": _as_bool(streamer_raw.get("community_goals"), False),
        "chat": _as_enum(streamer_raw.get("chat"), CHAT_PRESENCES, "ONLINE"),
        "bet": {
            "strategy": _as_enum(bet_raw.get("strategy"), BET_STRATEGIES, "SMART"),
            "percentage": _as_int(bet_raw.get("percentage"), 5, 0, 100),
            "percentage_gap": _as_int(bet_raw.get("percentage_gap"), 20, 0, 100),
            "max_points": _as_int(bet_raw.get("max_points"), 50000, 0),
            "minimum_points": _as_int(bet_raw.get("minimum_points"), 0, 0),
            "stealth_mode": _as_bool(bet_raw.get("stealth_mode"), False),
            "delay": _as_float(bet_raw.get("delay"), 6, 0),
            "delay_mode": _as_enum(bet_raw.get("delay_mode"), DELAY_MODES, "FROM_END"),
            "filter_condition": {
                "enabled": _as_bool(filter_raw.get("enabled"), False),
                "by": _as_enum(filter_raw.get("by"), OUTCOME_KEYS, "TOTAL_USERS"),
                "where": _as_enum(filter_raw.get("where"), CONDITIONS, "LTE"),
                "value": _as_float(filter_raw.get("value"), 800),
            },
        },
    }
    return account


def _account_index(accounts, username):
    username = username.lower()
    for index, account in enumerate(accounts):
        if account.get("username") == username:
            return index
    return -1


def _path_summary(path):
    result = {"exists": path.exists(), "path": str(path)}
    if path.exists():
        stat = path.stat()
        result["size"] = stat.st_size
        result["updated_at"] = datetime.fromtimestamp(stat.st_mtime).isoformat(
            timespec="seconds"
        )
    return result


def _latest_matching_file(folder, pattern):
    if folder.is_dir() is False:
        return None
    files = list(folder.glob(pattern))
    if not files:
        return None
    return max(files, key=lambda item: item.stat().st_mtime)


def _status_for_account(account):
    username = account["username"]
    logs_path = ROOT_PATH / "logs"
    analytics_path = ROOT_PATH / "analytics" / username
    latest_log = _latest_matching_file(logs_path, f"{username}*.log")
    analytics_files = []
    if analytics_path.is_dir():
        analytics_files = sorted(str(path) for path in analytics_path.glob("*.json"))

    warnings = []
    if not account["followers"] and not account["streamers"]:
        warnings.append("Add streamers or enable followers before generating.")
    if account["enable_analytics"]:
        ports = [
            other["analytics_port"]
            for other in _read_state().get("accounts", [])
            if other.get("username") != username and other.get("enable_analytics")
        ]
        if account["analytics_port"] in ports:
            warnings.append("Analytics port is also used by another account.")

    return {
        "runner": _path_summary(GENERATED_PATH / f"run_{username}.py"),
        "cookie": _path_summary(ROOT_PATH / "cookies" / f"{username}.pkl"),
        "latest_log": _path_summary(latest_log) if latest_log else None,
        "analytics_path": str(analytics_path),
        "analytics_files": analytics_files,
        "warnings": warnings,
    }


def _account_response(account):
    result = dict(account)
    result["status"] = _status_for_account(account)
    return result


def _py_bool(value):
    return "True" if value else "False"


def _py_string(value):
    return repr(value)


def _py_list(values):
    return "[" + ", ".join(_py_string(value) for value in values) + "]"


def _level_expr(value):
    return f"logging.{value}"


def _enum_expr(enum_name, value):
    return f"{enum_name}.{value}"


def _filter_condition_expr(filter_condition):
    if not filter_condition.get("enabled"):
        return "None"
    return (
        "FilterCondition("
        f"by=OutcomeKeys.{filter_condition['by']}, "
        f"where=Condition.{filter_condition['where']}, "
        f"value={repr(filter_condition['value'])}"
        ")"
    )


def _runner_text(account):
    logger_settings = account["logger"]
    streamer_settings = account["streamer_settings"]
    bet = streamer_settings["bet"]
    filter_condition = _filter_condition_expr(bet["filter_condition"])
    priority = ", ".join(_enum_expr("Priority", item) for item in account["priority"])

    lines = [
        "# -*- coding: utf-8 -*-",
        "# Generated by TwitchChannelPointsMiner WebUI.",
        "",
        "import logging",
        "",
        "from TwitchChannelPointsMiner import TwitchChannelPointsMiner",
        "from TwitchChannelPointsMiner.logger import LoggerSettings",
        "from TwitchChannelPointsMiner.classes.Chat import ChatPresence",
        "from TwitchChannelPointsMiner.classes.Settings import FollowersOrder, Priority",
        "from TwitchChannelPointsMiner.classes.entities.Bet import (",
        "    BetSettings,",
        "    Condition,",
        "    DelayMode,",
        "    FilterCondition,",
        "    OutcomeKeys,",
        "    Strategy,",
        ")",
        "from TwitchChannelPointsMiner.classes.entities.Streamer import StreamerSettings",
        "",
        "",
        "twitch_miner = TwitchChannelPointsMiner(",
        f"    username={_py_string(account['username'])},",
        "    password=None,",
        f"    claim_drops_startup={_py_bool(account['claim_drops_startup'])},",
        f"    enable_analytics={_py_bool(account['enable_analytics'])},",
        "    disable_ssl_cert_verification="
        f"{_py_bool(account['disable_ssl_cert_verification'])},",
        f"    disable_at_in_nickname={_py_bool(account['disable_at_in_nickname'])},",
        f"    priority=[{priority}],",
        "    logger_settings=LoggerSettings(",
        f"        save={_py_bool(logger_settings['save'])},",
        f"        less={_py_bool(logger_settings['less'])},",
        f"        console_level={_level_expr(logger_settings['console_level'])},",
        f"        console_username={_py_bool(logger_settings['console_username'])},",
        f"        time_zone={_py_string(logger_settings['time_zone'])},",
        f"        file_level={_level_expr(logger_settings['file_level'])},",
        f"        emoji={_py_bool(logger_settings['emoji'])},",
        f"        colored={_py_bool(logger_settings['colored'])},",
        f"        auto_clear={_py_bool(logger_settings['auto_clear'])},",
        "    ),",
        "    streamer_settings=StreamerSettings(",
        f"        make_predictions={_py_bool(streamer_settings['make_predictions'])},",
        f"        follow_raid={_py_bool(streamer_settings['follow_raid'])},",
        f"        claim_drops={_py_bool(streamer_settings['claim_drops'])},",
        f"        claim_moments={_py_bool(streamer_settings['claim_moments'])},",
        f"        watch_streak={_py_bool(streamer_settings['watch_streak'])},",
        f"        community_goals={_py_bool(streamer_settings['community_goals'])},",
        f"        chat={_enum_expr('ChatPresence', streamer_settings['chat'])},",
        "        bet=BetSettings(",
        f"            strategy={_enum_expr('Strategy', bet['strategy'])},",
        f"            percentage={repr(bet['percentage'])},",
        f"            percentage_gap={repr(bet['percentage_gap'])},",
        f"            max_points={repr(bet['max_points'])},",
        f"            minimum_points={repr(bet['minimum_points'])},",
        f"            stealth_mode={_py_bool(bet['stealth_mode'])},",
        f"            delay={repr(bet['delay'])},",
        f"            delay_mode={_enum_expr('DelayMode', bet['delay_mode'])},",
        f"            filter_condition={filter_condition},",
        "        ),",
        "    ),",
        ")",
        "",
    ]

    if account["enable_analytics"]:
        lines.extend(
            [
                "twitch_miner.analytics(",
                f"    host={_py_string(account['analytics_host'])},",
                f"    port={repr(account['analytics_port'])},",
                f"    refresh={repr(account['analytics_refresh'])},",
                f"    days_ago={repr(account['analytics_days_ago'])},",
                ")",
                "",
            ]
        )

    lines.extend(
        [
            "twitch_miner.mine(",
            f"    {_py_list(account['streamers'])},",
            f"    blacklist={_py_list(account['blacklist'])},",
            f"    followers={_py_bool(account['followers'])},",
            f"    followers_order={_enum_expr('FollowersOrder', account['followers_order'])},",
            ")",
            "",
        ]
    )
    return "\n".join(lines)


def _generate_runner(account):
    if not account["followers"] and not account["streamers"]:
        raise ValueError("Add streamers or enable followers before generating.")
    GENERATED_PATH.mkdir(parents=True, exist_ok=True)
    runner_path = GENERATED_PATH / f"run_{account['username']}.py"
    runner_path.write_text(_runner_text(account), encoding="utf-8")
    return runner_path


def _generate_all_runner(accounts):
    enabled_accounts = [
        account for account in accounts if account.get("enabled") is True
    ]
    runner_paths = [_generate_runner(account) for account in enabled_accounts]
    GENERATED_PATH.mkdir(parents=True, exist_ok=True)
    run_all = GENERATED_PATH / "run_all.py"
    runners = ",\n    ".join(repr(path.name) for path in runner_paths)
    run_all.write_text(
        "\n".join(
            [
                "# -*- coding: utf-8 -*-",
                "# Generated by TwitchChannelPointsMiner WebUI.",
                "",
                "import subprocess",
                "import sys",
                "import time",
                "from pathlib import Path",
                "",
                f"RUNNERS = [\n    {runners}\n]",
                "",
                "",
                "def main():",
                "    base_path = Path(__file__).resolve().parent",
                "    processes = []",
                "    try:",
                "        for runner in RUNNERS:",
                "            processes.append(",
                "                subprocess.Popen([sys.executable, str(base_path / runner)])",
                "            )",
                "        while processes:",
                "            for process in list(processes):",
                "                if process.poll() is not None:",
                "                    processes.remove(process)",
                "            time.sleep(2)",
                "    except KeyboardInterrupt:",
                "        for process in processes:",
                "            process.terminate()",
                "        for process in processes:",
                "            try:",
                "                process.wait(timeout=10)",
                "            except subprocess.TimeoutExpired:",
                "                process.kill()",
                "",
                "",
                "if __name__ == '__main__':",
                "    main()",
                "",
            ]
        ),
        encoding="utf-8",
    )
    return run_all


def _tail_file(path, lines):
    if path is None or path.is_file() is False:
        return ""
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        return "".join(handle.readlines()[-lines:])


def accounts_payload():
    state = _read_state()
    return {
        "accounts": [
            _account_response(_normalize_account(account))
            for account in state.get("accounts", [])
        ],
        "config_path": str(ACCOUNTS_FILE),
        "generated_path": str(GENERATED_PATH),
        "run_all": _path_summary(GENERATED_PATH / "run_all.py"),
    }


def save_account_payload(payload):
    state = _read_state()
    accounts = state.get("accounts", [])
    username = str(payload.get("username", "")).strip().lower()
    existing_index = _account_index(accounts, username)
    existing = accounts[existing_index] if existing_index != -1 else None
    account = _normalize_account(payload, existing)

    index = _account_index(accounts, account["username"])
    if index == -1:
        accounts.append(account)
    else:
        accounts[index] = account
    state["accounts"] = sorted(accounts, key=lambda item: item["username"])
    _write_state(state)
    return {"account": _account_response(account)}


def delete_account_payload(username):
    username = username.lower()
    state = _read_state()
    accounts = state.get("accounts", [])
    index = _account_index(accounts, username)
    if index == -1:
        raise KeyError("Account not found.")
    deleted = accounts.pop(index)
    state["accounts"] = accounts
    _write_state(state)
    return {"deleted": deleted["username"]}


def generate_account_payload(username):
    username = username.lower()
    state = _read_state()
    accounts = state.get("accounts", [])
    index = _account_index(accounts, username)
    if index == -1:
        raise KeyError("Account not found.")
    runner_path = _generate_runner(_normalize_account(accounts[index]))
    return {"runner": _path_summary(runner_path)}


def generate_all_payload():
    state = _read_state()
    accounts = [_normalize_account(account) for account in state.get("accounts", [])]
    run_all = _generate_all_runner(accounts)
    return {"run_all": _path_summary(run_all)}


def account_logs_payload(username, lines=160):
    username = username.lower()
    latest_log = _latest_matching_file(ROOT_PATH / "logs", f"{username}*.log")
    return _tail_file(latest_log, lines)


def create_app():
    from flask import Flask, Response, jsonify, render_template, request
    from flask import cli

    cli.show_server_banner = lambda *_: None

    app = Flask(
        __name__,
        template_folder=str(ASSETS_PATH),
        static_folder=str(ASSETS_PATH),
        static_url_path="/assets",
    )

    @app.route("/", methods=["GET"])
    def index():
        return render_template("webui.html")

    @app.route("/api/accounts", methods=["GET"])
    def get_accounts():
        return jsonify(accounts_payload())

    @app.route("/api/accounts", methods=["POST"])
    def save_account():
        payload = request.get_json(force=True, silent=True) or {}
        try:
            return jsonify(save_account_payload(payload))
        except ValueError as error:
            return jsonify({"error": str(error)}), 400

    @app.route("/api/accounts/<username>", methods=["DELETE"])
    def delete_account(username):
        try:
            return jsonify(delete_account_payload(username))
        except KeyError:
            return jsonify({"error": "Account not found."}), 404

    @app.route("/api/accounts/<username>/generate", methods=["POST"])
    def generate_account(username):
        try:
            return jsonify(generate_account_payload(username))
        except KeyError:
            return jsonify({"error": "Account not found."}), 404
        except ValueError as error:
            return jsonify({"error": str(error)}), 400

    @app.route("/api/generate", methods=["POST"])
    def generate_all():
        try:
            return jsonify(generate_all_payload())
        except ValueError as error:
            return jsonify({"error": str(error)}), 400

    @app.route("/api/accounts/<username>/logs", methods=["GET"])
    def get_account_logs(username):
        lines = _as_int(request.args.get("lines"), 160, 1, 2000)
        return Response(
            account_logs_payload(username, lines), status=200, mimetype="text/plain"
        )

    return app


def _json_bytes(payload):
    return json.dumps(payload).encode("utf-8")


class SimpleWebUIHandler(BaseHTTPRequestHandler):
    server_version = "TwitchMinerWebUI/1.0"

    def log_message(self, fmt, *args):
        logger.debug(fmt, *args)

    def _send(self, body, status=200, content_type="application/octet-stream"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, payload, status=200):
        self._send(_json_bytes(payload), status, "application/json")

    def _send_text(self, text, status=200):
        self._send(text.encode("utf-8"), status, "text/plain; charset=utf-8")

    def _read_json(self):
        length = _as_int(self.headers.get("Content-Length"), 0, 0)
        if length == 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw) if raw.strip() else {}

    def _serve_file(self, path, content_type=None):
        if path.is_file() is False:
            self._send_text("Not found.", 404)
            return
        content_type = content_type or mimetypes.guess_type(path.name)[0]
        content_type = content_type or "application/octet-stream"
        self._send(path.read_bytes(), 200, content_type)

    def _serve_asset(self, url_path):
        name = unquote(url_path[len("/assets/"):])
        asset_path = ASSETS_PATH / Path(name).name
        self._serve_file(asset_path)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self._serve_file(ASSETS_PATH / "webui.html", "text/html; charset=utf-8")
        elif parsed.path.startswith("/assets/"):
            self._serve_asset(parsed.path)
        elif parsed.path == "/api/accounts":
            self._send_json(accounts_payload())
        else:
            match = re.match(r"^/api/accounts/([^/]+)/logs$", parsed.path)
            if match:
                query = parse_qs(parsed.query)
                lines = _as_int((query.get("lines") or [160])[0], 160, 1, 2000)
                self._send_text(account_logs_payload(match.group(1), lines))
            else:
                self._send_text("Not found.", 404)

    def do_POST(self):
        parsed = urlparse(self.path)
        try:
            if parsed.path == "/api/accounts":
                self._send_json(save_account_payload(self._read_json()))
            elif parsed.path == "/api/generate":
                self._send_json(generate_all_payload())
            else:
                match = re.match(r"^/api/accounts/([^/]+)/generate$", parsed.path)
                if match:
                    self._send_json(generate_account_payload(match.group(1)))
                else:
                    self._send_text("Not found.", 404)
        except ValueError as error:
            self._send_json({"error": str(error)}, 400)
        except KeyError:
            self._send_json({"error": "Account not found."}, 404)
        except json.JSONDecodeError:
            self._send_json({"error": "Invalid JSON."}, 400)

    def do_DELETE(self):
        parsed = urlparse(self.path)
        match = re.match(r"^/api/accounts/([^/]+)$", parsed.path)
        if not match:
            self._send_text("Not found.", 404)
            return
        try:
            self._send_json(delete_account_payload(match.group(1)))
        except KeyError:
            self._send_json({"error": "Account not found."}, 404)


def run_simple_server(host="127.0.0.1", port=5050):
    server = ThreadingHTTPServer((host, port), SimpleWebUIHandler)
    logger.info(f"WebUI running on http://{host}:{port}/")
    server.serve_forever()


def run_webui(host="127.0.0.1", port=5050):
    try:
        app = create_app()
    except ModuleNotFoundError as error:
        if error.name != "flask":
            raise
        logger.warning("Flask is not installed; using the standard library server.")
        run_simple_server(host, port)
    else:
        app.run(host=host, port=port, threaded=True, debug=False)


class WebUI(Thread):
    def __init__(self, host="127.0.0.1", port=5050):
        super(WebUI, self).__init__()
        self.host = host
        self.port = port

    def run(self):
        run_webui(self.host, self.port)
