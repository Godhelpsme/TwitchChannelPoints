# -*- coding: utf-8 -*-

import argparse
import importlib.util
from pathlib import Path


def load_webui_module():
    module_path = (
        Path(__file__).resolve().parent
        / "TwitchChannelPointsMiner"
        / "classes"
        / "WebUI.py"
    )
    spec = importlib.util.spec_from_file_location("twitch_miner_webui", module_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser(description="Run the local WebUI.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=5050, type=int)
    args = parser.parse_args()

    load_webui_module().run_webui(host=args.host, port=args.port)


if __name__ == "__main__":
    main()
