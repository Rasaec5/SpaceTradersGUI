"""
Map / Database panel — browse all explored waypoints, market prices,
trade routes, shipyards, and surveys stored in the SQLite database.
"""
import customtkinter as ctk
from datetime import datetime, timezone


def _ts(unix: float) -> str:
    if not unix:
        return "—"
    return datetime.fromtimestamp(unix).strftime("%m/%d %H:%M")


class MapPanel(ctk.CTkFrame):
    def __init__(self, parent, **kwargs):
        super().__init__(parent, **kwargs)
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self._build_toolbar()

        self._tabs = ctk.CTkTabview(self)
        self._tabs.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 8))
        for name in ("Waypoints", "Market Prices", "Trade Routes", "Shipyards", "Surveys"):
            self._tabs.add(name)
            self._tabs.tab(name).grid_rowconfigure(0, weight=1)
            self._tabs.tab(name).grid_columnconfigure(0, weight=1)

        self._build_waypoints_tab()
        self._build_market_tab()
        self._build_routes_tab()
        self._build_shipyards_tab()
        self._build_surveys_tab()

    # ------------------------------------------------------------------
    # Toolbar
    # ------------------------------------------------------------------

    def _build_toolbar(self):
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 4))
        bar.grid_columnconfigure(3, weight=1)

        ctk.CTkLabel(bar, text="Database Explorer",
                     font=ctk.CTkFont(size=14, weight="bold")).grid(
            row=0, column=0, sticky="w", padx=(0, 16))

        ctk.CTkLabel(bar, text="System filter:").grid(row=0, column=1, padx=(0, 4))
        self._system_var = ctk.StringVar(value="")
        ctk.CTkEntry(bar, textvariable=self._system_var, width=140,
                     placeholder_text="e.g. X1-AB12").grid(row=0, column=2, padx=(0, 8))

        ctk.CTkButton(bar, text="Refresh", width=80, height=28,
                      command=self.refresh).grid(row=0, column=3, sticky="w")

        self._stats_lbl = ctk.CTkLabel(bar, text="", font=ctk.CTkFont(size=11),
                                        text_color="gray60")
        self._stats_lbl.grid(row=0, column=4, sticky="e", padx=(16, 0))

    # ------------------------------------------------------------------
    # Waypoints tab
    # ------------------------------------------------------------------

    def _build_waypoints_tab(self):
        tab = self._tabs.tab("Waypoints")
        tab.grid_rowconfigure(1, weight=1)
        tab.grid_columnconfigure(0, weight=1)

        fbar = ctk.CTkFrame(tab, fg_color="transparent")
        fbar.grid(row=0, column=0, sticky="ew", padx=6, pady=(6, 2))
        ctk.CTkLabel(fbar, text="Type:").pack(side="left", padx=(0, 4))
        self._wp_type_var = ctk.StringVar(value="All")
        ctk.CTkOptionMenu(fbar, variable=self._wp_type_var, width=160,
                          values=["All", "ASTEROID", "PLANET", "MOON", "GAS_GIANT",
                                  "JUMP_GATE", "ORBITAL_STATION", "ENGINEERED_ASTEROID"],
                          command=lambda _: self._load_waypoints()).pack(side="left", padx=(0, 12))
        ctk.CTkLabel(fbar, text="Trait:").pack(side="left", padx=(0, 4))
        self._wp_trait_var = ctk.StringVar(value="All")
        ctk.CTkOptionMenu(fbar, variable=self._wp_trait_var, width=160,
                          values=["All", "MARKETPLACE", "SHIPYARD", "ASTEROID_BASE",
                                  "JUMP_GATE", "UNCHARTED"],
                          command=lambda _: self._load_waypoints()).pack(side="left")

        self._wp_box = ctk.CTkTextbox(tab, state="disabled",
                                       font=ctk.CTkFont(family="Courier New", size=11))
        self._wp_box.grid(row=1, column=0, sticky="nsew", padx=6, pady=(2, 6))

    def _load_waypoints(self):
        from database import db
        system = self._system_var.get().strip() or None
        wtype  = self._wp_type_var.get()
        trait  = self._wp_trait_var.get()
        rows = db.get_waypoints(
            system_symbol=system,
            wtype=wtype if wtype != "All" else None,
            trait=trait if trait != "All" else None,
        )
        lines = [f"{'Symbol':<22} {'Type':<22} {'System':<14} {'X':>6} {'Y':>6}  Traits"]
        lines.append("-" * 90)
        for r in rows:
            import json
            traits = ", ".join(json.loads(r["traits"] or "[]"))
            lines.append(f"{r['symbol']:<22} {r['type']:<22} {r['system_symbol']:<14} "
                         f"{r['x']:>6} {r['y']:>6}  {traits}")
        self._set_text(self._wp_box, "\n".join(lines) if rows else "No waypoints recorded yet.")

    # ------------------------------------------------------------------
    # Market prices tab
    # ------------------------------------------------------------------

    def _build_market_tab(self):
        tab = self._tabs.tab("Market Prices")
        tab.grid_rowconfigure(1, weight=1)
        tab.grid_columnconfigure(0, weight=1)

        fbar = ctk.CTkFrame(tab, fg_color="transparent")
        fbar.grid(row=0, column=0, sticky="ew", padx=6, pady=(6, 2))
        ctk.CTkLabel(fbar, text="Good:").pack(side="left", padx=(0, 4))
        self._good_var = ctk.StringVar(value="")
        ctk.CTkEntry(fbar, textvariable=self._good_var, width=160,
                     placeholder_text="e.g. IRON_ORE").pack(side="left", padx=(0, 8))
        ctk.CTkLabel(fbar, text="Waypoint:").pack(side="left", padx=(0, 4))
        self._mkt_wp_var = ctk.StringVar(value="")
        ctk.CTkEntry(fbar, textvariable=self._mkt_wp_var, width=160,
                     placeholder_text="or leave blank").pack(side="left", padx=(0, 8))
        ctk.CTkButton(fbar, text="Search", width=70, height=26,
                      command=self._load_market).pack(side="left")

        self._mkt_box = ctk.CTkTextbox(tab, state="disabled",
                                        font=ctk.CTkFont(family="Courier New", size=11))
        self._mkt_box.grid(row=1, column=0, sticky="nsew", padx=6, pady=(2, 6))

    def _load_market(self):
        from database import db
        rows = db.get_market_goods(
            waypoint_symbol=self._mkt_wp_var.get().strip() or None,
            trade_symbol=self._good_var.get().strip().upper() or None,
        )
        lines = [f"{'Waypoint':<22} {'Good':<24} {'Type':<10} {'Buy':>7} {'Sell':>7} "
                 f"{'Supply':<12} {'Vol':>5}  {'Recorded'}"]
        lines.append("-" * 105)
        for r in rows:
            lines.append(
                f"{r['waypoint_symbol']:<22} {r['trade_symbol']:<24} {r['good_type']:<10} "
                f"{r['purchase_price']:>7} {r['sell_price']:>7} "
                f"{r['supply']:<12} {r['trade_volume']:>5}  {_ts(r['recorded_at'])}"
            )
        self._set_text(self._mkt_box, "\n".join(lines) if rows else "No market data recorded yet.")

    # ------------------------------------------------------------------
    # Trade routes tab
    # ------------------------------------------------------------------

    def _build_routes_tab(self):
        tab = self._tabs.tab("Trade Routes")
        tab.grid_rowconfigure(1, weight=1)
        tab.grid_columnconfigure(0, weight=1)

        fbar = ctk.CTkFrame(tab, fg_color="transparent")
        fbar.grid(row=0, column=0, sticky="ew", padx=6, pady=(6, 2))
        ctk.CTkLabel(fbar, text="Min profit/unit:").pack(side="left", padx=(0, 4))
        self._min_profit_var = ctk.StringVar(value="50")
        ctk.CTkEntry(fbar, textvariable=self._min_profit_var, width=80).pack(side="left", padx=(0, 12))
        ctk.CTkButton(fbar, text="Calculate", width=90, height=26,
                      command=self._load_routes).pack(side="left")

        self._routes_box = ctk.CTkTextbox(tab, state="disabled",
                                           font=ctk.CTkFont(family="Courier New", size=11))
        self._routes_box.grid(row=1, column=0, sticky="nsew", padx=6, pady=(2, 6))

    def _load_routes(self):
        from database import db
        try:
            min_p = int(self._min_profit_var.get())
        except ValueError:
            min_p = 50
        system = self._system_var.get().strip() or None
        rows = db.get_trade_routes(min_profit=min_p, system_symbol=system)
        lines = [f"{'Good':<24} {'Buy Waypoint':<22} {'Buy':>7} {'Sell Waypoint':<22} "
                 f"{'Sell':>7} {'Profit':>7} {'Vol':>5}"]
        lines.append("-" * 105)
        for r in rows:
            lines.append(
                f"{r['trade_symbol']:<24} {r['buy_waypoint']:<22} {r['buy_price']:>7} "
                f"{r['sell_waypoint']:<22} {r['sell_price']:>7} "
                f"{r['profit_per_unit']:>7} {r['trade_volume']:>5}"
            )
        self._set_text(self._routes_box,
                       "\n".join(lines) if rows else
                       "No trade routes found.\nRun an Exploration ship first to populate market data.")

    # ------------------------------------------------------------------
    # Shipyards tab
    # ------------------------------------------------------------------

    def _build_shipyards_tab(self):
        tab = self._tabs.tab("Shipyards")
        tab.grid_rowconfigure(0, weight=1)
        tab.grid_columnconfigure(0, weight=1)
        self._yard_box = ctk.CTkTextbox(tab, state="disabled",
                                         font=ctk.CTkFont(family="Courier New", size=11))
        self._yard_box.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)

    def _load_shipyards(self):
        from database import db
        rows = db.get_shipyard_ships()
        lines = [f"{'Waypoint':<22} {'Ship Type':<30} {'Price':>10}  {'Recorded'}"]
        lines.append("-" * 75)
        for r in rows:
            lines.append(f"{r['waypoint_symbol']:<22} {r['ship_type']:<30} "
                         f"{r['purchase_price']:>10,}  {_ts(r['recorded_at'])}")
        self._set_text(self._yard_box,
                       "\n".join(lines) if rows else "No shipyard data recorded yet.")

    # ------------------------------------------------------------------
    # Surveys tab
    # ------------------------------------------------------------------

    def _build_surveys_tab(self):
        tab = self._tabs.tab("Surveys")
        tab.grid_rowconfigure(1, weight=1)
        tab.grid_columnconfigure(0, weight=1)

        fbar = ctk.CTkFrame(tab, fg_color="transparent")
        fbar.grid(row=0, column=0, sticky="ew", padx=6, pady=(6, 2))
        self._active_only_var = ctk.BooleanVar(value=True)
        ctk.CTkSwitch(fbar, text="Active only", variable=self._active_only_var,
                      command=self._load_surveys).pack(side="left", padx=4)

        self._survey_box = ctk.CTkTextbox(tab, state="disabled",
                                           font=ctk.CTkFont(family="Courier New", size=11))
        self._survey_box.grid(row=1, column=0, sticky="nsew", padx=6, pady=(2, 6))

    def _load_surveys(self):
        from database import db
        rows = db.get_surveys(active_only=self._active_only_var.get())
        lines = [f"{'Waypoint':<22} {'Size':<10} {'Deposits':<50} {'Expires'}"]
        lines.append("-" * 95)
        for r in rows:
            deps = ", ".join(r["deposits"])
            exp = r["expiration"][:16].replace("T", " ") if r["expiration"] else "—"
            lines.append(f"{r['waypoint_symbol']:<22} {r['size']:<10} {deps:<50} {exp}")
        self._set_text(self._survey_box,
                       "\n".join(lines) if rows else "No survey data recorded yet.")

    # ------------------------------------------------------------------
    # Refresh (called by app refresh loop)
    # ------------------------------------------------------------------

    def refresh(self):
        try:
            from database import db
            stats = db.get_stats()
            self._stats_lbl.configure(
                text=f"WPs: {stats['waypoints']}  |  "
                     f"Markets: {stats['market_goods']}  |  "
                     f"Shipyards: {stats['shipyards']}  |  "
                     f"Surveys: {stats['surveys']}"
            )
            self._load_waypoints()
            self._load_market()
            self._load_routes()
            self._load_shipyards()
            self._load_surveys()
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _set_text(box: ctk.CTkTextbox, text: str):
        box.configure(state="normal")
        box.delete("1.0", "end")
        box.insert("1.0", text)
        box.configure(state="disabled")
