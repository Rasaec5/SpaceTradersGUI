import customtkinter as ctk
from gui.state import CommandType, Command, command_queue
from gui.panels.strategy_config_dialog import StrategyConfigDialog

STRATEGIES = ["mining", "trading", "contract", "exploration", "expansion", "idle"]

# Column headers and widths
_COLS = [
    ("Agent",    120),
    ("Ship",     140),
    ("Status",    90),
    ("Waypoint", 160),
    ("Cargo",     70),
    ("Fuel",      70),
    ("Action",   200),
    ("Strategy", 140),
    ("",          36),   # config button column
    ("Cycles",    60),
    ("",          36),   # detail/inventory button column
]


class FleetPanel(ctk.CTkScrollableFrame):
    def __init__(self, parent, app_state, **kwargs):
        super().__init__(parent, **kwargs)
        self._state = app_state
        self._rows: dict[str, dict] = {}   # ship_symbol → widget dict
        # Cache current params per ship so the dialog can pre-populate them
        self._params: dict[str, dict] = {}

        self._build_header()

    def _build_header(self):
        for col, (label, width) in enumerate(_COLS):
            ctk.CTkLabel(
                self, text=label,
                font=ctk.CTkFont(weight="bold"),
                width=width, anchor="w",
            ).grid(row=0, column=col, padx=(4, 2), pady=(4, 2), sticky="w")

        sep = ctk.CTkFrame(self, height=2, fg_color=("gray70", "gray30"))
        sep.grid(row=1, column=0, columnspan=len(_COLS), sticky="ew", padx=4, pady=2)

    def refresh(self):
        ships = self._state.get_ships()
        for idx, ship in enumerate(ships, start=2):
            if ship.symbol not in self._rows:
                self._add_row(ship.symbol, idx)
            self._update_row(ship)

    def _add_row(self, ship_symbol: str, row: int):
        widgets = {}

        # Plain label columns (indices 0–6)
        for col, (_, width) in enumerate(_COLS[:7]):
            lbl = ctk.CTkLabel(self, text="", width=width, anchor="w")
            lbl.grid(row=row, column=col, padx=(4, 2), pady=2, sticky="w")
            widgets[col] = lbl

        # Strategy dropdown (col 7)
        var = ctk.StringVar(value="mining")
        dropdown = ctk.CTkOptionMenu(
            self, values=STRATEGIES, variable=var, width=130,
            command=lambda val, s=ship_symbol: self._on_strategy_change(s, val),
        )
        dropdown.grid(row=row, column=7, padx=(4, 2), pady=2)
        widgets["strategy_var"] = var
        widgets["strategy_menu"] = dropdown

        # Config button (col 8)
        cfg_btn = ctk.CTkButton(
            self, text="⚙", width=32, height=28,
            fg_color=("gray75", "gray25"), hover_color=("gray60", "gray35"),
            command=lambda s=ship_symbol: self._open_config(s),
        )
        cfg_btn.grid(row=row, column=8, padx=(2, 4), pady=2)
        widgets["cfg_btn"] = cfg_btn

        # Cycles label (col 9)
        cyc = ctk.CTkLabel(self, text="0", width=60, anchor="center")
        cyc.grid(row=row, column=9, padx=(4, 2), pady=2)
        widgets["cycles"] = cyc

        # Detail / inventory button (col 10)
        det_btn = ctk.CTkButton(
            self, text="📦", width=32, height=28,
            fg_color=("gray75", "gray25"), hover_color=("gray60", "gray35"),
            command=lambda s=ship_symbol: self._open_detail(s),
        )
        det_btn.grid(row=row, column=10, padx=(2, 4), pady=2)
        widgets["det_btn"] = det_btn

        self._rows[ship_symbol] = widgets

    def _update_row(self, ship):
        w = self._rows[ship.symbol]
        values = [
            ship.agent_symbol,
            ship.symbol,
            ship.nav_status,
            ship.waypoint,
            f"{ship.cargo_pct*100:.0f}%",
            f"{ship.fuel_pct*100:.0f}%",
            ship.current_action,
        ]
        for col, val in enumerate(values):
            w[col].configure(text=val)

        if w["strategy_var"].get() != ship.strategy:
            w["strategy_var"].set(ship.strategy)

        w["cycles"].configure(text=str(ship.cycles))

    def _on_strategy_change(self, ship_symbol: str, strategy: str):
        # Clear cached params when strategy type changes
        self._params.pop(ship_symbol, None)
        command_queue.put(Command(
            type=CommandType.CHANGE_STRATEGY,
            payload={"ship_symbol": ship_symbol, "strategy": strategy},
        ))

    def _open_config(self, ship_symbol: str):
        row = self._rows.get(ship_symbol)
        if not row:
            return
        strategy = row["strategy_var"].get()
        current_params = self._params.get(ship_symbol, {})
        dialog = StrategyConfigDialog(self, ship_symbol, strategy, current_params)
        self.wait_window(dialog)

    def _open_detail(self, ship_symbol: str):
        ship_state = next(
            (s for s in self._state.get_ships() if s.symbol == ship_symbol), None
        )
        if not ship_state:
            return
        from gui.panels.ship_detail_dialog import ShipDetailDialog
        dialog = ShipDetailDialog(self, ship_state)
        self.wait_window(dialog)
