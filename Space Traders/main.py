"""
SpaceTraders Automation — entry point.

Usage:
    python main.py              # headless mode
    python main.py --gui        # GUI mode (default if no flag given)
    python main.py --headless   # force headless / no window
    python main.py --strategy mining --headless
    python main.py --verbose
"""
import argparse
import logging
import sys

from config import load_agent_configs, TOKEN_FILE
from agent_manager import AgentManager


def setup_logging(verbose: bool = False):
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)-8s %(message)s",
        datefmt="%H:%M:%S",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler("spacetraders.log", encoding="utf-8"),
        ],
    )
    logging.getLogger("urllib3").setLevel(logging.WARNING)


def parse_args():
    parser = argparse.ArgumentParser(description="SpaceTraders multi-agent automation")
    parser.add_argument("--token-file", default=TOKEN_FILE,
                        help="Path to token list CSV (default: TokenList.csv)")
    parser.add_argument("--strategy",
                        choices=["mining", "trading", "contract", "expansion"],
                        help="Override strategy for all agents (headless mode)")
    parser.add_argument("--headless", action="store_true",
                        help="Run without GUI")
    parser.add_argument("--verbose", action="store_true",
                        help="Enable debug logging")
    return parser.parse_args()


def main():
    args = parse_args()
    setup_logging(args.verbose)
    logger = logging.getLogger(__name__)
    logger.info("SpaceTraders Automation starting up...")

    try:
        configs = load_agent_configs(args.token_file)
    except FileNotFoundError:
        logger.error("Token file not found: %s", args.token_file)
        sys.exit(1)

    if not configs:
        logger.error("No tokens found in %s", args.token_file)
        sys.exit(1)

    if args.strategy:
        for cfg in configs:
            cfg.strategy = args.strategy

    logger.info("Loaded %d agent(s): %s",
                len(configs), ", ".join(c.symbol for c in configs))

    if args.headless:
        manager = AgentManager(configs)
        manager.setup()
        manager.run_all()
    else:
        _run_gui(configs)


def _run_gui(configs):
    from gui.state import app_state
    from gui.app import SpaceTradersApp

    manager = AgentManager(configs, app_state=app_state)
    manager.setup()
    manager.start_background()

    def _on_close():
        manager.stop_all()   # saves session inside stop_all

    app = SpaceTradersApp(app_state, command_handler=manager.handle_command,
                          on_close=_on_close)
    app.mainloop()


if __name__ == "__main__":
    main()
