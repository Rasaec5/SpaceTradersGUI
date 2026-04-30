"""
Strategy configuration dialog.
Opens as a modal CTkToplevel and emits a CONFIGURE_STRATEGY command on save.
"""
import customtkinter as ctk
from gui.state import CommandType, Command, command_queue

# ---------------------------------------------------------------------------
# Field descriptors
# (param_key, label, widget_type, default, extra_options)
#
# widget types:
#   entry       — free-text CTkEntry
#   entry_int   — integer CTkEntry
#   switch      — CTkSwitch (bool)
#   slider      — CTkSlider with live % label
#   dropdown    — CTkOptionMenu  (extra: {"values": [...]})
# ---------------------------------------------------------------------------

_STRATEGY_FIELDS: dict[str, list[tuple]] = {
    "mining": [
        ("asteroid_waypoint",  "Asteroid Waypoint",           "entry",      "",     {}),
        ("sell_waypoint",      "Sell Waypoint",               "entry",      "",     {}),
        ("desired_minerals",   "Desired Minerals\n(comma-separated, blank = all)",
                                                               "entry",      "",     {}),
        ("keep_symbols",       "Always Keep\n(comma-separated, e.g. contract items)",
                                                               "entry",      "",     {}),
        ("use_surveys",        "Use Surveys",                 "switch",     True,   {}),
        ("fill_threshold",     "Fill Threshold (%)",          "slider",     85,     {"min": 10, "max": 100}),
    ],
    "trading": [
        ("min_profit_per_unit","Min Profit / Unit (cr)",      "entry_int",  100,    {}),
        ("max_buy_price",      "Max Buy Price (cr, 0 = any)", "entry_int",  0,      {}),
        ("max_fill",           "Max Cargo Fill (%)",          "slider",     90,     {"min": 10, "max": 100}),
        ("rescan_interval",    "Rescan Every N Cycles",       "entry_int",  5,      {}),
        ("trade_volume_limit", "Max Units / Trip\n(0 = no limit)",
                                                               "entry_int",  0,      {}),
        ("min_trade_volume",   "Min Route Volume\n(skip routes below this)",
                                                               "entry_int",  1,      {}),
        ("preferred_symbols",  "Preferred Goods\n(comma-separated, blank = all)",
                                                               "entry",      "",     {}),
        ("blacklist_symbols",  "Blacklisted Goods\n(comma-separated)",
                                                               "entry",      "",     {}),
    ],
    "contract": [
        ("preferred_contract_type", "Preferred Contract Type",
                                                               "dropdown",   "Any",
                                {"values": ["Any", "PROCUREMENT", "TRANSPORT", "TRANSFER"]}),
        ("asteroid_waypoint",  "Asteroid Waypoint\n(optional override)",
                                                               "entry",      "",     {}),
        ("contract_id",        "Target Contract ID\n(optional, leave blank for auto)",
                                                               "entry",      "",     {}),
        ("sell_extras",        "Sell Non-Contract Cargo",     "switch",     True,   {}),
        ("auto_accept_next",   "Auto-Accept Next Contract\n(after fulfilling current)",
                                                               "switch",     True,   {}),
    ],
    "exploration": [
        ("scan_interval",      "Scan Interval (seconds)",     "entry_int",  600,    {}),
        ("market_priority",    "Marketplaces First\n(visit markets before other waypoints)",
                                                               "switch",     True,   {}),
        ("survey_asteroids",   "Survey Asteroids",            "switch",     True,   {}),
        ("chart_uncharted",    "Chart Uncharted Waypoints",   "switch",     True,   {}),
        ("visit_shipyards",    "Scan Shipyards",              "switch",     True,   {}),
        ("deep_scan",          "Active Scanner\n(sensor array mount required)",
                                                               "switch",     True,   {}),
        ("target_systems",     "Extra Systems to Explore\n(comma-separated symbols)",
                                                               "entry",      "",     {}),
    ],
    "expansion": [
        ("target_ship_count",  "Target Ship Count",          "entry_int",  5,      {}),
        ("reserve_credits",    "Reserve Credits (cr)",       "entry_int",  50000,  {}),
        ("check_interval",     "Check Interval (sec)",       "entry_int",  120,    {}),
        ("preferred_ship_types","Preferred Ship Types\n(comma-separated, priority order)",
                                                               "entry",      "",     {}),
        ("auto_assign_strategy","Strategy for New Ships",    "dropdown",   "mining",
                                {"values": ["mining", "trading", "contract",
                                            "exploration", "expansion", "idle"]}),
    ],
    "idle": [],
}


class StrategyConfigDialog(ctk.CTkToplevel):
    def __init__(self, parent, ship_symbol: str, strategy: str, current_params: dict):
        super().__init__(parent)
        self.ship_symbol = ship_symbol
        self.strategy = strategy
        self.title(f"Configure — {ship_symbol} / {strategy}")
        self.resizable(False, False)
        self.grab_set()

        self._widgets: dict[str, tuple] = {}
        fields = _STRATEGY_FIELDS.get(strategy, [])

        if not fields:
            ctk.CTkLabel(self, text="No configurable parameters for this strategy.",
                         font=ctk.CTkFont(size=13)).pack(padx=24, pady=24)
            ctk.CTkButton(self, text="Close", command=self.destroy).pack(pady=(0, 16))
            self._center()
            return

        ctk.CTkLabel(self, text=f"{strategy.capitalize()} Strategy — Parameters",
                     font=ctk.CTkFont(size=14, weight="bold")).pack(padx=20, pady=(16, 8))
        ctk.CTkFrame(self, height=2, fg_color=("gray70", "gray30")).pack(fill="x", padx=16, pady=(0, 12))

        form = ctk.CTkScrollableFrame(self, height=min(len(fields) * 52, 420))
        form.pack(fill="both", expand=True, padx=20, pady=4)
        form.grid_columnconfigure(1, weight=1)

        for row, (key, label, ftype, default, extra) in enumerate(fields):
            val = current_params.get(key, default)

            ctk.CTkLabel(form, text=label, anchor="w",
                         font=ctk.CTkFont(size=12), justify="left").grid(
                row=row, column=0, sticky="w", padx=(0, 16), pady=6)

            if ftype == "entry":
                var = ctk.StringVar(value=str(val) if val else "")
                w = ctk.CTkEntry(form, textvariable=var, width=240)
                w.grid(row=row, column=1, sticky="ew", pady=6)
                self._widgets[key] = ("entry", var)

            elif ftype == "entry_int":
                var = ctk.StringVar(value=str(int(val) if val else 0))
                w = ctk.CTkEntry(form, textvariable=var, width=120)
                w.grid(row=row, column=1, sticky="w", pady=6)
                self._widgets[key] = ("entry_int", var)

            elif ftype == "switch":
                var = ctk.BooleanVar(value=bool(val))
                w = ctk.CTkSwitch(form, text="", variable=var, onvalue=True, offvalue=False)
                w.grid(row=row, column=1, sticky="w", pady=6)
                self._widgets[key] = ("switch", var)

            elif ftype == "slider":
                frame = ctk.CTkFrame(form, fg_color="transparent")
                frame.grid(row=row, column=1, sticky="ew", pady=6)
                frame.grid_columnconfigure(0, weight=1)
                fval = float(val)
                display = fval * 100 if fval <= 1.0 else fval
                lbl = ctk.CTkLabel(frame, text=f"{display:.0f}%", width=44)
                lbl.grid(row=0, column=1, padx=(8, 0))

                def _cb(v, l=lbl): l.configure(text=f"{float(v):.0f}%")

                slider = ctk.CTkSlider(
                    frame,
                    from_=extra.get("min", 0), to=extra.get("max", 100),
                    number_of_steps=extra.get("max", 100) - extra.get("min", 0),
                    command=_cb,
                )
                slider.set(display)
                slider.grid(row=0, column=0, sticky="ew")
                self._widgets[key] = ("slider", slider)

            elif ftype == "dropdown":
                values = extra.get("values", [str(default)])
                current = str(val) if val else str(default)
                if current not in values:
                    current = values[0]
                var = ctk.StringVar(value=current)
                w = ctk.CTkOptionMenu(form, values=values, variable=var, width=200)
                w.grid(row=row, column=1, sticky="w", pady=6)
                self._widgets[key] = ("dropdown", var)

        ctk.CTkFrame(self, height=2, fg_color=("gray70", "gray30")).pack(fill="x", padx=16, pady=(12, 0))
        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(fill="x", padx=20, pady=12)
        ctk.CTkButton(btn_row, text="Cancel", width=90,
                      fg_color="gray40", hover_color="gray30",
                      command=self.destroy).pack(side="right", padx=(8, 0))
        ctk.CTkButton(btn_row, text="Save & Apply", width=120,
                      command=self._save).pack(side="right")

        self._center()

    def _save(self):
        params: dict = {}
        for key, (ftype, widget) in self._widgets.items():
            if ftype in ("entry", "dropdown"):
                raw = widget.get().strip()
                params[key] = raw
            elif ftype == "entry_int":
                try:
                    v = int(widget.get().strip())
                    params[key] = v if v != 0 else None
                except ValueError:
                    pass
            elif ftype == "switch":
                params[key] = widget.get()
            elif ftype == "slider":
                v = widget.get()
                params[key] = round(v / 100.0, 2) if key in ("fill_threshold", "max_fill") else int(v)

        command_queue.put(Command(
            type=CommandType.CONFIGURE_STRATEGY,
            payload={"ship_symbol": self.ship_symbol, "strategy": self.strategy, "params": params},
        ))
        self.destroy()

    def _center(self):
        self.update_idletasks()
        w, h = self.winfo_width(), self.winfo_height()
        self.geometry(f"+{(self.winfo_screenwidth()-w)//2}+{(self.winfo_screenheight()-h)//2}")
