"""
Ship Control panel — full manual control of any individual ship.

Layout:
  Top bar  : ship selector, agent label, manual-mode toggle, refresh
  Left pane: live ship details (stats, mounts, cargo inventory)
  Right pane: action sections (Navigation, Mining, Market, Utility)
  Bottom   : per-ship command log with timestamps

When "Manual Control" is toggled ON the ship's current automated strategy
is replaced with Idle so commands don't race with background automation.
Toggling it OFF restores the previous strategy.
"""
import customtkinter as ctk
from gui.state import CommandType, Command, command_queue

_FLIGHT_MODES = ["CRUISE", "DRIFT", "STEALTH", "BURN"]
_REFINE_GOODS = [
    "IRON", "COPPER", "SILVER", "GOLD", "ALUMINUM",
    "PLATINUM", "URANITE", "MERITIUM", "FUEL",
]


class ControlPanel(ctk.CTkFrame):
    def __init__(self, parent, app_state, **kwargs):
        super().__init__(parent, **kwargs)
        self._state = app_state
        self._selected_ship: str = ""
        self._prev_strategy: str = "idle"

        self.grid_rowconfigure(1, weight=1)
        self.grid_rowconfigure(2, weight=0)
        self.grid_columnconfigure(0, weight=1)

        self._build_header()
        self._build_main()
        self._build_log()

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------

    def _build_header(self):
        hdr = ctk.CTkFrame(self, fg_color=("gray82", "gray17"), corner_radius=0)
        hdr.grid(row=0, column=0, sticky="ew")
        hdr.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(hdr, text="Ship Control",
                     font=ctk.CTkFont(size=14, weight="bold")).grid(
            row=0, column=0, padx=16, pady=10, sticky="w")

        sel_fr = ctk.CTkFrame(hdr, fg_color="transparent")
        sel_fr.grid(row=0, column=1, padx=8, pady=8, sticky="w")

        ctk.CTkLabel(sel_fr, text="Ship:", font=ctk.CTkFont(size=12)).pack(
            side="left", padx=(0, 6))
        self._ship_var = ctk.StringVar(value="— select —")
        self._ship_menu = ctk.CTkOptionMenu(
            sel_fr, values=["— select —"],
            variable=self._ship_var, width=200,
            command=self._on_ship_select,
        )
        self._ship_menu.pack(side="left")

        self._agent_lbl = ctk.CTkLabel(sel_fr, text="",
                                        font=ctk.CTkFont(size=11), text_color="gray55")
        self._agent_lbl.pack(side="left", padx=(14, 0))

        # Manual control toggle
        self._manual_var = ctk.BooleanVar(value=False)
        ctk.CTkSwitch(
            hdr, text="Manual Control",
            variable=self._manual_var,
            font=ctk.CTkFont(size=12),
            onvalue=True, offvalue=False,
            command=self._toggle_manual,
        ).grid(row=0, column=2, padx=12, pady=10)

        self._manual_badge = ctk.CTkLabel(
            hdr, text="AUTOMATION PAUSED",
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color="#e74c3c", fg_color="transparent")
        self._manual_badge.grid(row=0, column=3, padx=4, pady=10)
        self._manual_badge.grid_remove()   # hidden until active

        ctk.CTkButton(hdr, text="Refresh", width=80, height=28,
                      command=self.refresh).grid(
            row=0, column=4, padx=(4, 16), pady=10)

    def _build_main(self):
        main = ctk.CTkFrame(self, fg_color="transparent")
        main.grid(row=1, column=0, sticky="nsew")
        main.grid_rowconfigure(0, weight=1)
        main.grid_columnconfigure(0, minsize=320, weight=2)
        main.grid_columnconfigure(1, weight=3)

        # Left: ship details
        self._detail_scroll = ctk.CTkScrollableFrame(main, label_text="Ship Details",
                                                      corner_radius=6)
        self._detail_scroll.grid(row=0, column=0, sticky="nsew", padx=(8, 4), pady=8)
        self._detail_scroll.grid_columnconfigure(1, weight=1)

        # Right: action sections
        self._action_scroll = ctk.CTkScrollableFrame(main, label_text="Actions",
                                                      corner_radius=6)
        self._action_scroll.grid(row=0, column=1, sticky="nsew", padx=(4, 8), pady=8)
        self._action_scroll.grid_columnconfigure(0, weight=1)

        self._build_actions()
        self._show_placeholder()

    def _build_log(self):
        log_fr = ctk.CTkFrame(self, fg_color=("gray85", "gray18"), corner_radius=6)
        log_fr.grid(row=2, column=0, sticky="ew", padx=8, pady=(0, 8))
        log_fr.grid_columnconfigure(0, weight=1)

        top = ctk.CTkFrame(log_fr, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=8, pady=(4, 0))
        top.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(top, text="Command Log",
                     font=ctk.CTkFont(size=12, weight="bold")).grid(
            row=0, column=0, sticky="w")
        ctk.CTkButton(top, text="Clear", width=60, height=22,
                      fg_color="gray40", hover_color="gray30",
                      command=self._clear_log).grid(row=0, column=1, sticky="e")

        self._log_box = ctk.CTkTextbox(
            log_fr, height=140,
            font=ctk.CTkFont(family="Courier New", size=11),
            state="disabled")
        self._log_box.grid(row=1, column=0, sticky="ew", padx=8, pady=(2, 8))

    # ------------------------------------------------------------------
    # Action panel construction
    # ------------------------------------------------------------------

    def _build_actions(self):
        sc = self._action_scroll
        f12  = ctk.CTkFont(size=12)
        fbld = ctk.CTkFont(size=12, weight="bold")

        def _hdr(text, color=("#3b4a6b", "#2a3a5a")):
            fr = ctk.CTkFrame(sc, fg_color=color, corner_radius=4)
            fr.pack(fill="x", padx=4, pady=(10, 3))
            ctk.CTkLabel(fr, text=f"  {text}", font=fbld, anchor="w").pack(
                fill="x", padx=6, pady=4)

        # ── Navigation ──────────────────────────────────────────────
        _hdr("Navigation")

        row1 = ctk.CTkFrame(sc, fg_color="transparent")
        row1.pack(fill="x", padx=8, pady=3)
        self._orbit_btn = ctk.CTkButton(
            row1, text="Orbit", width=100, height=30, font=f12,
            fg_color="#2980b9", hover_color="#1a6fa5",
            command=lambda: self._send("orbit"))
        self._orbit_btn.pack(side="left", padx=(0, 6))
        self._dock_btn = ctk.CTkButton(
            row1, text="Dock", width=100, height=30, font=f12,
            fg_color="#27ae60", hover_color="#1e8449",
            command=lambda: self._send("dock"))
        self._dock_btn.pack(side="left", padx=(0, 6))
        self._nav_refuel_btn = ctk.CTkButton(
            row1, text="Refuel", width=90, height=30, font=f12,
            fg_color="#27ae60", hover_color="#1e8449",
            command=lambda: self._send("refuel"))
        self._nav_refuel_btn.pack(side="left")

        goto = ctk.CTkFrame(sc, fg_color="transparent")
        goto.pack(fill="x", padx=8, pady=3)
        goto.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(goto, text="Waypoint:", font=f12, width=80, anchor="w").grid(
            row=0, column=0, sticky="w")
        self._nav_wp_var = ctk.StringVar()
        ctk.CTkEntry(goto, textvariable=self._nav_wp_var,
                     placeholder_text="e.g. X1-AA-B1",
                     font=f12).grid(row=0, column=1, sticky="ew", padx=(0, 4))
        self._browse_btn = ctk.CTkButton(
            goto, text="📍", width=34, height=28, font=f12,
            fg_color=("gray70", "gray30"), hover_color=("gray60", "gray25"),
            command=self._open_wp_picker)
        self._browse_btn.grid(row=0, column=2, padx=(0, 4))
        self._nav_btn = ctk.CTkButton(
            goto, text="Navigate", width=90, height=28, font=f12,
            command=self._do_navigate)
        self._nav_btn.grid(row=0, column=3)

        warp_row = ctk.CTkFrame(sc, fg_color="transparent")
        warp_row.pack(fill="x", padx=8, pady=3)
        warp_row.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(warp_row, text="Warp/Jump:", font=f12, width=80, anchor="w").grid(
            row=0, column=0, sticky="w")
        self._warp_wp_var = ctk.StringVar()
        ctk.CTkEntry(warp_row, textvariable=self._warp_wp_var,
                     placeholder_text="cross-system waypoint",
                     font=f12).grid(row=0, column=1, sticky="ew", padx=(0, 6))
        self._warp_btn = ctk.CTkButton(
            warp_row, text="Warp", width=65, height=28, font=f12,
            command=self._do_warp)
        self._warp_btn.grid(row=0, column=2, padx=(0, 4))
        self._jump_btn = ctk.CTkButton(
            warp_row, text="Jump", width=65, height=28, font=f12,
            fg_color="#8e44ad", hover_color="#7d3c98",
            command=self._do_jump)
        self._jump_btn.grid(row=0, column=3)

        mode_row = ctk.CTkFrame(sc, fg_color="transparent")
        mode_row.pack(fill="x", padx=8, pady=3)
        ctk.CTkLabel(mode_row, text="Flight mode:", font=f12).pack(side="left", padx=(0, 8))
        self._mode_var = ctk.StringVar(value="CRUISE")
        ctk.CTkOptionMenu(mode_row, values=_FLIGHT_MODES, variable=self._mode_var,
                          width=110, font=f12).pack(side="left", padx=(0, 6))
        self._mode_btn = ctk.CTkButton(
            mode_row, text="Set Mode", width=90, height=28, font=f12,
            command=self._do_set_mode)
        self._mode_btn.pack(side="left")

        # ── Mining ──────────────────────────────────────────────────
        _hdr("Mining  (needs mining laser mount)")

        mine_row = ctk.CTkFrame(sc, fg_color="transparent")
        mine_row.pack(fill="x", padx=8, pady=3)
        self._extract_btn = ctk.CTkButton(
            mine_row, text="Extract", width=100, height=30, font=f12,
            fg_color="#d35400", hover_color="#ba4a00",
            command=lambda: self._send("extract"))
        self._extract_btn.pack(side="left", padx=(0, 6))
        self._survey_btn = ctk.CTkButton(
            mine_row, text="Survey", width=100, height=30, font=f12,
            command=lambda: self._send("survey"))
        self._survey_btn.pack(side="left", padx=(0, 6))
        self._siphon_btn = ctk.CTkButton(
            mine_row, text="Siphon", width=100, height=30, font=f12,
            fg_color="#1a5276", hover_color="#154360",
            command=lambda: self._send("siphon"))
        self._siphon_btn.pack(side="left")

        refine_row = ctk.CTkFrame(sc, fg_color="transparent")
        refine_row.pack(fill="x", padx=8, pady=3)
        ctk.CTkLabel(refine_row, text="Refine:", font=f12).pack(side="left", padx=(0, 8))
        self._refine_var = ctk.StringVar(value="IRON")
        ctk.CTkOptionMenu(refine_row, values=_REFINE_GOODS, variable=self._refine_var,
                          width=120, font=f12).pack(side="left", padx=(0, 6))
        self._refine_btn = ctk.CTkButton(
            refine_row, text="Refine", width=80, height=28, font=f12,
            command=self._do_refine)
        self._refine_btn.pack(side="left")

        # ── Market ──────────────────────────────────────────────────
        _hdr("Market  (requires docked)")

        mkt_row = ctk.CTkFrame(sc, fg_color="transparent")
        mkt_row.pack(fill="x", padx=8, pady=3)
        self._refuel_btn = ctk.CTkButton(
            mkt_row, text="Refuel", width=90, height=30, font=f12,
            fg_color="#27ae60", hover_color="#1e8449",
            command=lambda: self._send("refuel"))
        self._refuel_btn.pack(side="left", padx=(0, 6))
        self._sell_all_btn = ctk.CTkButton(
            mkt_row, text="Sell All Cargo", width=130, height=30, font=f12,
            fg_color="#c0392b", hover_color="#a93226",
            command=lambda: self._send("sell_all"))
        self._sell_all_btn.pack(side="left")

        sell_fr = ctk.CTkFrame(sc, fg_color="transparent")
        sell_fr.pack(fill="x", padx=8, pady=3)
        sell_fr.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(sell_fr, text="Sell item:", font=f12, anchor="w").grid(
            row=0, column=0, sticky="w", columnspan=4, pady=(0, 2))
        self._sell_item_var = ctk.StringVar()
        self._sell_item_menu = ctk.CTkOptionMenu(
            sell_fr, values=["— empty —"], variable=self._sell_item_var,
            width=160, font=f12)
        self._sell_item_menu.grid(row=1, column=0, sticky="ew", padx=(0, 4))
        ctk.CTkLabel(sell_fr, text="×", font=f12).grid(row=1, column=1, padx=2)
        self._sell_qty_var = ctk.StringVar(value="all")
        ctk.CTkEntry(sell_fr, textvariable=self._sell_qty_var,
                     width=60, font=f12).grid(row=1, column=2, padx=(0, 4))
        self._sell_btn = ctk.CTkButton(
            sell_fr, text="Sell", width=70, height=28, font=f12,
            fg_color="#c0392b", hover_color="#a93226",
            command=self._do_sell)
        self._sell_btn.grid(row=1, column=3)

        buy_fr = ctk.CTkFrame(sc, fg_color="transparent")
        buy_fr.pack(fill="x", padx=8, pady=3)
        buy_fr.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(buy_fr, text="Buy item:", font=f12, anchor="w").grid(
            row=0, column=0, columnspan=5, sticky="w", pady=(0, 2))
        ctk.CTkLabel(buy_fr, text="Symbol:", font=f12).grid(row=1, column=0, padx=(0, 4))
        self._buy_sym_var = ctk.StringVar()
        ctk.CTkEntry(buy_fr, textvariable=self._buy_sym_var,
                     placeholder_text="IRON_ORE", width=140, font=f12).grid(
            row=1, column=1, sticky="ew", padx=(0, 4))
        ctk.CTkLabel(buy_fr, text="×", font=f12).grid(row=1, column=2, padx=2)
        self._buy_qty_var = ctk.StringVar(value="1")
        ctk.CTkEntry(buy_fr, textvariable=self._buy_qty_var,
                     width=60, font=f12).grid(row=1, column=3, padx=(0, 4))
        self._buy_btn = ctk.CTkButton(
            buy_fr, text="Buy", width=70, height=28, font=f12,
            fg_color="#27ae60", hover_color="#1e8449",
            command=self._do_buy)
        self._buy_btn.grid(row=1, column=4)

        # ── Utility ─────────────────────────────────────────────────
        _hdr("Utility")

        util_row = ctk.CTkFrame(sc, fg_color="transparent")
        util_row.pack(fill="x", padx=8, pady=3)
        self._chart_btn = ctk.CTkButton(
            util_row, text="Chart Waypoint", width=130, height=30, font=f12,
            command=lambda: self._send("chart"))
        self._chart_btn.pack(side="left", padx=(0, 6))
        self._scan_btn = ctk.CTkButton(
            util_row, text="Scan Waypoints", width=130, height=30, font=f12,
            command=lambda: self._send("scan"))
        self._scan_btn.pack(side="left")

        jett_fr = ctk.CTkFrame(sc, fg_color="transparent")
        jett_fr.pack(fill="x", padx=8, pady=3)
        jett_fr.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(jett_fr, text="Jettison:", font=f12, anchor="w").grid(
            row=0, column=0, sticky="w", columnspan=4, pady=(0, 2))
        self._jett_item_var = ctk.StringVar()
        self._jett_item_menu = ctk.CTkOptionMenu(
            jett_fr, values=["— empty —"], variable=self._jett_item_var,
            width=160, font=f12)
        self._jett_item_menu.grid(row=1, column=0, sticky="ew", padx=(0, 4))
        ctk.CTkLabel(jett_fr, text="×", font=f12).grid(row=1, column=1, padx=2)
        self._jett_qty_var = ctk.StringVar(value="1")
        ctk.CTkEntry(jett_fr, textvariable=self._jett_qty_var,
                     width=60, font=f12).grid(row=1, column=2, padx=(0, 4))
        self._jett_btn = ctk.CTkButton(
            jett_fr, text="Jettison", width=80, height=28, font=f12,
            fg_color="#922b21", hover_color="#7b241c",
            command=self._do_jettison)
        self._jett_btn.grid(row=1, column=3)

        ctk.CTkLabel(sc, text="",
                     height=16).pack()   # bottom padding

        # Store all buttons that need enable/disable management
        self._all_action_btns = [
            self._orbit_btn, self._dock_btn, self._nav_refuel_btn,
            self._nav_btn, self._browse_btn,
            self._warp_btn, self._jump_btn, self._mode_btn,
            self._extract_btn, self._survey_btn, self._siphon_btn, self._refine_btn,
            self._refuel_btn, self._sell_all_btn, self._sell_btn, self._buy_btn,
            self._chart_btn, self._scan_btn, self._jett_btn,
        ]
        # Disable all initially
        for btn in self._all_action_btns:
            btn.configure(state="disabled")

    # ------------------------------------------------------------------
    # Detail panel
    # ------------------------------------------------------------------

    def _show_placeholder(self):
        for w in self._detail_scroll.winfo_children():
            w.destroy()
        ctk.CTkLabel(self._detail_scroll,
                     text="Select a ship above to view details\nand enable manual control.",
                     font=ctk.CTkFont(size=12), text_color="gray50",
                     justify="center").pack(pady=30, padx=12)

    def _render_details(self, ship):
        sc = self._detail_scroll
        for w in sc.winfo_children():
            w.destroy()

        f11  = ctk.CTkFont(size=11)
        fbld = ctk.CTkFont(size=12, weight="bold")
        gray = "gray55"

        def _row(label: str, value: str, vcolor=None):
            fr = ctk.CTkFrame(sc, fg_color="transparent")
            fr.pack(fill="x", padx=4, pady=1)
            fr.grid_columnconfigure(1, weight=1)
            ctk.CTkLabel(fr, text=label, font=f11, text_color=gray,
                         anchor="e", width=88).grid(row=0, column=0, sticky="e", padx=(0, 8))
            kw = {"font": f11, "anchor": "w"}
            if vcolor:
                kw["text_color"] = vcolor
            ctk.CTkLabel(fr, text=value, **kw).grid(row=0, column=1, sticky="w")

        def _sep():
            ctk.CTkFrame(sc, height=1, fg_color=("gray70", "gray30")).pack(
                fill="x", padx=4, pady=5)

        # Identity
        ctk.CTkLabel(sc, text=ship.symbol,
                     font=ctk.CTkFont(size=14, weight="bold")).pack(
            anchor="w", padx=6, pady=(6, 1))
        sub = "  •  ".join(x for x in [ship.frame_name, ship.role] if x)
        if sub:
            ctk.CTkLabel(sc, text=sub, font=f11, text_color=gray).pack(
                anchor="w", padx=6, pady=(0, 2))

        _sep()

        # Navigation
        ctk.CTkLabel(sc, text="Navigation", font=fbld).pack(anchor="w", padx=6, pady=(2, 2))
        status_color = {"IN_ORBIT": "#3498db", "DOCKED": "#2ecc71",
                        "IN_TRANSIT": "#e67e22"}.get(ship.nav_status)
        _row("Status:", ship.nav_status, status_color)
        _row("Waypoint:", ship.waypoint)
        _row("Flight Mode:", ship.flight_mode)
        _row("Strategy:", ship.strategy)
        _row("Cycles:", str(ship.cycles))
        _row("Action:", ship.current_action)

        _sep()

        # Fuel
        ctk.CTkLabel(sc, text="Fuel", font=fbld).pack(anchor="w", padx=6, pady=(2, 2))
        fc = ("#e74c3c" if ship.fuel_pct < 0.25 else
              "#e67e22" if ship.fuel_pct < 0.5 else "#2ecc71")
        _row("Fuel:", f"{ship.fuel_pct*100:.0f}%", fc)
        bar = ctk.CTkProgressBar(sc, progress_color=fc, height=10)
        bar.set(ship.fuel_pct)
        bar.pack(fill="x", padx=8, pady=(0, 4))

        _sep()

        # Mounts
        ctk.CTkLabel(sc, text="Equipment (Mounts)", font=fbld).pack(
            anchor="w", padx=6, pady=(2, 2))
        if ship.mounts:
            for m in ship.mounts:
                ctk.CTkLabel(sc, text=f"  • {m}", font=f11, text_color=gray).pack(
                    anchor="w", padx=6, pady=1)
        else:
            ctk.CTkLabel(sc, text="  — not yet synced —", font=f11, text_color=gray).pack(
                anchor="w", padx=6)

        _sep()

        # Cargo
        used, cap = ship.cargo_units, ship.cargo_capacity
        pct = used / cap if cap else 0.0
        cc = ("#e74c3c" if pct > 0.9 else "#e67e22" if pct > 0.7 else "#3498db")
        ctk.CTkLabel(sc, text=f"Cargo  ({used} / {cap})", font=fbld).pack(
            anchor="w", padx=6, pady=(2, 2))
        cbar = ctk.CTkProgressBar(sc, progress_color=cc, height=10)
        cbar.set(pct)
        cbar.pack(fill="x", padx=8, pady=(0, 4))

        if ship.cargo_inventory:
            for item in sorted(ship.cargo_inventory,
                               key=lambda x: x.get("units", 0), reverse=True):
                rf = ctk.CTkFrame(sc, fg_color=("gray83", "gray22"), corner_radius=3)
                rf.pack(fill="x", padx=6, pady=1)
                rf.grid_columnconfigure(0, weight=1)
                name  = item.get("name") or item.get("symbol", "?")
                units = item.get("units", 0)
                share = units / cap * 100 if cap else 0
                ctk.CTkLabel(rf, text=name, font=f11, anchor="w").grid(
                    row=0, column=0, sticky="w", padx=6, pady=2)
                ctk.CTkLabel(rf, text=f"×{units:,}",
                             font=f11, text_color=gray, anchor="e").grid(
                    row=0, column=1, sticky="e", padx=2, pady=2)
                ctk.CTkLabel(rf, text=f"{share:.0f}%",
                             font=ctk.CTkFont(size=10), text_color="gray40", anchor="e",
                             width=36).grid(row=0, column=2, sticky="e", padx=6, pady=2)
        else:
            ctk.CTkLabel(sc, text="  Cargo hold is empty.", font=f11, text_color=gray).pack(
                anchor="w", padx=6)

    # ------------------------------------------------------------------
    # Refresh
    # ------------------------------------------------------------------

    def refresh(self):
        ships = self._state.get_ships()
        syms  = [s.symbol for s in ships]
        if not syms:
            self._ship_menu.configure(values=["— no ships —"])
            return

        self._ship_menu.configure(values=syms)
        if self._selected_ship not in syms:
            self._selected_ship = syms[0]
            self._ship_var.set(self._selected_ship)

        ship = next((s for s in ships if s.symbol == self._selected_ship), None)
        if not ship:
            return

        self._render_details(ship)
        self._update_action_states(ship)
        self._update_log()

    def _update_action_states(self, ship):
        manual     = self._manual_var.get()
        is_docked  = ship.nav_status == "DOCKED"
        in_orbit   = ship.nav_status == "IN_ORBIT"
        in_transit = ship.nav_status == "IN_TRANSIT"

        has_laser    = any("MINING_LASER" in m for m in ship.mounts)
        has_surveyor = any("SURVEYOR"     in m for m in ship.mounts)
        has_scanner  = any("SENSOR_ARRAY" in m for m in ship.mounts)
        has_siphon   = any("GAS_SIPHON"   in m for m in ship.mounts)
        has_refinery = any("MINING_LASER" in m for m in ship.mounts)  # proxy

        def s(enabled: bool) -> str:
            return "normal" if (manual and enabled) else "disabled"

        self._orbit_btn.configure(state=s(is_docked))
        self._dock_btn.configure(state=s(in_orbit))
        self._nav_refuel_btn.configure(state=s(is_docked))
        self._nav_btn.configure(state=s(not in_transit))
        self._browse_btn.configure(state=s(True))
        self._warp_btn.configure(state=s(not in_transit))
        self._jump_btn.configure(state=s(not in_transit))
        self._mode_btn.configure(state=s(True))

        self._extract_btn.configure(state=s(in_orbit and has_laser))
        self._survey_btn.configure(state=s(in_orbit and has_surveyor))
        self._siphon_btn.configure(state=s(in_orbit and has_siphon))
        self._refine_btn.configure(state=s(True))  # cooldown handled server-side

        self._refuel_btn.configure(state=s(is_docked))
        self._sell_all_btn.configure(state=s(is_docked))
        self._sell_btn.configure(state=s(is_docked))
        self._buy_btn.configure(state=s(is_docked))

        self._chart_btn.configure(state=s(in_orbit))
        self._scan_btn.configure(state=s(in_orbit and has_scanner))
        self._jett_btn.configure(state=s(True))  # jettison works in orbit

        # Update cargo dropdowns
        items = [i["symbol"] for i in ship.cargo_inventory] if ship.cargo_inventory else []
        vals  = items or ["— empty —"]
        self._sell_item_menu.configure(values=vals)
        self._jett_item_menu.configure(values=vals)
        if items:
            if not self._sell_item_var.get() or self._sell_item_var.get() not in items:
                self._sell_item_var.set(items[0])
            if not self._jett_item_var.get() or self._jett_item_var.get() not in items:
                self._jett_item_var.set(items[0])

        # Update flight mode dropdown to match current mode
        if ship.flight_mode and ship.flight_mode in _FLIGHT_MODES:
            self._mode_var.set(ship.flight_mode)

        # Badge + agent label
        self._agent_lbl.configure(
            text=f"Agent: {ship.agent_symbol}  •  {ship.nav_status}  •  {ship.waypoint}")
        if manual:
            self._manual_badge.grid()
        else:
            self._manual_badge.grid_remove()

    def _update_log(self):
        if not self._selected_ship:
            return
        lines = self._state.get_ship_log(self._selected_ship)
        self._log_box.configure(state="normal")
        self._log_box.delete("0.0", "end")
        if lines:
            self._log_box.insert("end", "\n".join(lines[-80:]))  # show last 80
            self._log_box.see("end")
        self._log_box.configure(state="disabled")

    # ------------------------------------------------------------------
    # Event handlers
    # ------------------------------------------------------------------

    def _on_ship_select(self, symbol: str):
        if symbol.startswith("—"):
            return
        # If switching ships, turn off manual mode for the old ship
        if self._manual_var.get() and self._selected_ship != symbol:
            self._manual_var.set(False)
            self._toggle_manual()   # restore old ship's strategy
        self._selected_ship = symbol
        self.refresh()

    def _toggle_manual(self):
        if not self._selected_ship:
            self._manual_var.set(False)
            return
        ship = next((s for s in self._state.get_ships()
                     if s.symbol == self._selected_ship), None)
        if not ship:
            self._manual_var.set(False)
            return

        if self._manual_var.get():
            self._prev_strategy = ship.strategy
            command_queue.put(Command(
                type=CommandType.CHANGE_STRATEGY,
                payload={"ship_symbol": self._selected_ship, "strategy": "idle"},
            ))
            self._state.append_ship_log(
                self._selected_ship,
                f"▶ Manual control ON — strategy '{self._prev_strategy}' paused")
        else:
            restore = self._prev_strategy if self._prev_strategy != "idle" else "idle"
            command_queue.put(Command(
                type=CommandType.CHANGE_STRATEGY,
                payload={"ship_symbol": self._selected_ship, "strategy": restore},
            ))
            self._state.append_ship_log(
                self._selected_ship,
                f"▶ Manual control OFF — resuming '{restore}'")

    def _clear_log(self):
        if self._selected_ship:
            self._state.clear_ship_log(self._selected_ship)
            self._update_log()

    # ------------------------------------------------------------------
    # Command senders
    # ------------------------------------------------------------------

    def _send(self, action: str, params: dict = None):
        if not self._selected_ship:
            return
        command_queue.put(Command(
            type=CommandType.SHIP_ACTION,
            payload={"ship_symbol": self._selected_ship,
                     "action": action, "params": params or {}},
        ))

    def _do_navigate(self):
        wp = self._nav_wp_var.get().strip().upper()
        if wp:
            self._send("navigate", {"waypoint": wp})

    def _do_warp(self):
        wp = self._warp_wp_var.get().strip().upper()
        if wp:
            self._send("warp", {"waypoint": wp})

    def _do_jump(self):
        wp = self._warp_wp_var.get().strip().upper()
        if wp:
            self._send("jump", {"waypoint": wp})

    def _do_set_mode(self):
        self._send("set_flight_mode", {"mode": self._mode_var.get()})

    def _do_refine(self):
        self._send("refine", {"produce": self._refine_var.get()})

    def _do_sell(self):
        sym = self._sell_item_var.get()
        if not sym or sym.startswith("—"):
            return
        raw = self._sell_qty_var.get().strip().lower()
        if raw == "all":
            # resolve "all" to actual units in cargo
            ship = next((s for s in self._state.get_ships()
                         if s.symbol == self._selected_ship), None)
            if ship:
                item = next((i for i in ship.cargo_inventory
                             if i.get("symbol") == sym), None)
                qty = item["units"] if item else 1
            else:
                qty = 1
        else:
            try:
                qty = int(raw)
            except ValueError:
                return
        self._send("sell_cargo", {"symbol": sym, "units": qty})

    def _do_buy(self):
        sym = self._buy_sym_var.get().strip().upper()
        if not sym:
            return
        try:
            qty = int(self._buy_qty_var.get())
        except ValueError:
            return
        self._send("buy_cargo", {"symbol": sym, "units": qty})

    def _do_jettison(self):
        sym = self._jett_item_var.get()
        if not sym or sym.startswith("—"):
            return
        try:
            qty = int(self._jett_qty_var.get())
        except ValueError:
            return
        self._send("jettison", {"symbol": sym, "units": qty})

    def _open_wp_picker(self):
        ship = next((s for s in self._state.get_ships()
                     if s.symbol == self._selected_ship), None)
        current_wp = ship.waypoint if ship else ""
        # Derive current system from waypoint symbol (e.g. "X1-AA-B1" → "X1-AA")
        parts = current_wp.split("-")
        current_system = "-".join(parts[:2]) if len(parts) >= 2 else ""
        WaypointPickerDialog(self, current_wp, current_system, self._on_wp_picked)

    def _on_wp_picked(self, destination: str, same_system: bool):
        """Called by WaypointPickerDialog when user clicks Go Here."""
        if same_system:
            self._nav_wp_var.set(destination)
            self._do_navigate()
        else:
            self._warp_wp_var.set(destination)
            self._do_warp()


# ---------------------------------------------------------------------------
# Waypoint Picker Dialog
# ---------------------------------------------------------------------------

class WaypointPickerDialog(ctk.CTkToplevel):
    """
    Browse all known waypoints from the DB and pick a travel destination.
    Same-system destinations use navigate; cross-system destinations use warp.
    """

    _WAYPOINT_TYPES = [
        "ALL",
        "PLANET", "GAS_GIANT", "MOON", "ORBITAL_STATION",
        "JUMP_GATE", "ASTEROID_FIELD", "ASTEROID", "ENGINEERED_ASTEROID",
        "ASTEROID_BASE", "NEBULA", "DEBRIS_FIELD", "GRAVITY_WELL",
        "ARTIFICIAL_GRAVITY_WELL", "FUEL_STATION",
    ]

    def __init__(self, parent, current_wp: str, current_system: str, callback):
        super().__init__(parent)
        self._current_wp = current_wp
        self._current_system = current_system
        self._callback = callback
        self._rows: list[dict] = []

        self.title("Select Destination Waypoint")
        self.geometry("700x520")
        self.minsize(560, 380)
        self.grab_set()
        self.transient(parent)

        self._build()
        self._load_waypoints()

    def _build(self):
        f11 = ctk.CTkFont(size=11)
        f12 = ctk.CTkFont(size=12)

        # ── Filter bar ──────────────────────────────────────────────
        fbar = ctk.CTkFrame(self, fg_color=("gray82", "gray17"), corner_radius=0)
        fbar.pack(fill="x", padx=0, pady=0)
        fbar.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(fbar, text="Search:", font=f12).grid(
            row=0, column=0, padx=(12, 4), pady=10)
        self._search_var = ctk.StringVar()
        self._search_var.trace_add("write", lambda *_: self._apply_filter())
        ctk.CTkEntry(fbar, textvariable=self._search_var,
                     placeholder_text="symbol or type…",
                     width=200, font=f12).grid(row=0, column=1, sticky="ew",
                                               padx=(0, 8), pady=10)

        ctk.CTkLabel(fbar, text="Type:", font=f12).grid(row=0, column=2, padx=(0, 4))
        self._type_var = ctk.StringVar(value="ALL")
        ctk.CTkOptionMenu(fbar, values=self._WAYPOINT_TYPES,
                          variable=self._type_var, width=160, font=f11,
                          command=lambda _: self._apply_filter()).grid(
            row=0, column=3, padx=(0, 8), pady=10)

        self._sys_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(fbar, text="Current system only",
                        variable=self._sys_var, font=f12,
                        command=self._apply_filter).grid(
            row=0, column=4, padx=(0, 12), pady=10)

        # ── Waypoint list ────────────────────────────────────────────
        cols = ("Symbol", "Type", "System", "Traits")
        col_w = (170, 130, 110, 220)

        hdr = ctk.CTkFrame(self, fg_color=("gray78", "gray22"), corner_radius=0)
        hdr.pack(fill="x", padx=8, pady=(6, 0))
        for i, (col, w) in enumerate(zip(cols, col_w)):
            ctk.CTkLabel(hdr, text=col, font=ctk.CTkFont(size=11, weight="bold"),
                         width=w, anchor="w").pack(side="left", padx=(4, 0), pady=3)

        self._list_frame = ctk.CTkScrollableFrame(self, corner_radius=4)
        self._list_frame.pack(fill="both", expand=True, padx=8, pady=4)

        self._row_widgets: list[ctk.CTkFrame] = []

        # ── Status + action bar ──────────────────────────────────────
        bot = ctk.CTkFrame(self, fg_color=("gray82", "gray17"), corner_radius=0)
        bot.pack(fill="x", padx=0, pady=0)
        bot.grid_columnconfigure(0, weight=1)

        self._status_lbl = ctk.CTkLabel(bot, text="Loading…", font=f11,
                                         text_color="gray55")
        self._status_lbl.grid(row=0, column=0, sticky="w", padx=12, pady=8)

        self._sel_lbl = ctk.CTkLabel(bot, text="", font=f12)
        self._sel_lbl.grid(row=0, column=1, padx=8, pady=8)

        self._go_btn = ctk.CTkButton(bot, text="Go Here", width=100, height=32,
                                      font=ctk.CTkFont(size=12, weight="bold"),
                                      state="disabled",
                                      command=self._on_go)
        self._go_btn.grid(row=0, column=2, padx=(0, 8), pady=8)
        ctk.CTkButton(bot, text="Cancel", width=80, height=32,
                      fg_color="gray40", hover_color="gray30",
                      command=self.destroy).grid(row=0, column=3, padx=(0, 12), pady=8)

        self._selected_symbol: str = ""
        self._col_widths = col_w

    def _load_waypoints(self):
        from database import db
        try:
            self._rows = db.get_waypoints()
        except Exception:
            self._rows = []
        self._apply_filter()

    def _apply_filter(self):
        import json
        search = self._search_var.get().strip().upper()
        wtype  = self._type_var.get()
        sys_only = self._sys_var.get()

        filtered = []
        for r in self._rows:
            sym = r.get("symbol", "")
            rtype = r.get("type", "")
            rsys  = r.get("system_symbol", "")
            if search and search not in sym.upper() and search not in rtype.upper():
                continue
            if wtype != "ALL" and rtype != wtype:
                continue
            if sys_only and rsys != self._current_system:
                continue
            filtered.append(r)

        # Clear existing rows
        for w in self._row_widgets:
            w.destroy()
        self._row_widgets.clear()

        f11 = ctk.CTkFont(size=11)
        for r in filtered:
            sym   = r.get("symbol", "?")
            rtype = r.get("type", "")
            rsys  = r.get("system_symbol", "")
            traits_raw = r.get("traits") or "[]"
            try:
                import json as _json
                traits_list = _json.loads(traits_raw)
                traits_str = ", ".join(traits_list[:3])
            except Exception:
                traits_str = str(traits_raw)[:40]

            is_current = sym == self._current_wp
            is_same_sys = rsys == self._current_system

            bg_base = ("gray84", "gray21")
            bg_hi   = ("#1a4a6e", "#1a3a5e")   # current location
            bg = bg_hi if is_current else bg_base

            row_fr = ctk.CTkFrame(self._list_frame, fg_color=bg, corner_radius=3)
            row_fr.pack(fill="x", pady=1)

            sym_text = ("▶ " if is_current else "   ") + sym
            ctk.CTkLabel(row_fr, text=sym_text, font=f11, anchor="w",
                         width=self._col_widths[0]).pack(side="left", padx=(4, 0), pady=3)

            type_color = "gray55" if not is_same_sys else None
            ctk.CTkLabel(row_fr, text=rtype, font=f11, anchor="w",
                         width=self._col_widths[1],
                         **({"text_color": type_color} if type_color else {})).pack(
                side="left")

            sys_color = "#3498db" if is_same_sys else "#e67e22"
            ctk.CTkLabel(row_fr, text=rsys, font=f11, anchor="w",
                         text_color=sys_color,
                         width=self._col_widths[2]).pack(side="left")

            ctk.CTkLabel(row_fr, text=traits_str, font=ctk.CTkFont(size=10),
                         text_color="gray50", anchor="w",
                         width=self._col_widths[3]).pack(side="left", padx=(0, 4))

            action_label = "(here)" if is_current else ("navigate" if is_same_sys else "warp")
            ctk.CTkLabel(row_fr, text=action_label,
                         font=ctk.CTkFont(size=10, weight="bold"),
                         text_color=("#2ecc71" if is_same_sys else "#e67e22"),
                         width=60, anchor="e").pack(side="right", padx=6)

            row_fr.bind("<Button-1>", lambda e, s=sym: self._select(s))
            for child in row_fr.winfo_children():
                child.bind("<Button-1>", lambda e, s=sym: self._select(s))
            self._row_widgets.append(row_fr)

        total = len(self._rows)
        shown = len(filtered)
        self._status_lbl.configure(
            text=f"Showing {shown} of {total} known waypoints"
        )

    def _select(self, symbol: str):
        self._selected_symbol = symbol
        row = next((r for r in self._rows if r.get("symbol") == symbol), None)
        if row:
            rsys = row.get("system_symbol", "")
            same = rsys == self._current_system
            action = "navigate" if same else "warp to"
            self._sel_lbl.configure(
                text=f"→  {symbol}  ({action})",
                text_color="#2ecc71" if same else "#e67e22"
            )
        self._go_btn.configure(state="normal")

    def _on_go(self):
        if not self._selected_symbol:
            return
        row = next((r for r in self._rows
                    if r.get("symbol") == self._selected_symbol), None)
        same = (row.get("system_symbol") == self._current_system) if row else True
        self._callback(self._selected_symbol, same)
        self.destroy()
