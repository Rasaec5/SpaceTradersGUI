"""
Shipyard panel — browse all ships known from the exploration database
and issue purchase orders.

The panel reads from the local SQLite DB (populated by ExplorationStrategy).
Clicking Buy opens a dialog where the user selects:
  - which agent will make the purchase
  - which of that agent's ships will travel to the shipyard
  - what strategy to run on the new ship after purchase
"""
import datetime
import customtkinter as ctk
from gui.state import CommandType, Command, command_queue

STRATEGIES = ["mining", "trading", "contract", "exploration", "expansion", "idle"]

_COLS = [
    ("Shipyard Waypoint", 180),
    ("Ship Type",         200),
    ("Price (cr)",        110),
    ("Last Seen",         130),
]


class ShipyardPanel(ctk.CTkFrame):
    def __init__(self, parent, app_state, **kwargs):
        super().__init__(parent, **kwargs)
        self._state = app_state
        self.grid_rowconfigure(3, weight=1)
        self.grid_columnconfigure(0, weight=1)

        # ---- Header ----
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 4))
        header.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(header, text="Shipyard — Available Ships",
                     font=ctk.CTkFont(size=14, weight="bold")).grid(row=0, column=0, sticky="w")
        ctk.CTkButton(header, text="Refresh", width=80, height=26,
                      command=self.refresh).grid(row=0, column=1, sticky="e")

        self._info_lbl = ctk.CTkLabel(self, text="No data — run ExplorationStrategy to discover shipyards",
                                       font=ctk.CTkFont(size=11), text_color="gray55")
        self._info_lbl.grid(row=1, column=0, sticky="w", padx=14, pady=(0, 4))

        # ---- Column headers ----
        col_hdr = ctk.CTkFrame(self, fg_color=("gray80", "gray18"))
        col_hdr.grid(row=2, column=0, sticky="ew", padx=8, pady=(0, 2))
        for c, (label, width) in enumerate(_COLS):
            ctk.CTkLabel(col_hdr, text=label,
                         font=ctk.CTkFont(size=11, weight="bold"),
                         width=width, anchor="w").grid(row=0, column=c, padx=8, pady=4, sticky="w")
        ctk.CTkLabel(col_hdr, text="",
                     width=90).grid(row=0, column=len(_COLS), padx=8, pady=4)

        # ---- Scroll area ----
        self._scroll = ctk.CTkScrollableFrame(self)
        self._scroll.grid(row=3, column=0, sticky="nsew", padx=8, pady=(0, 8))
        self._scroll.grid_columnconfigure(0, weight=1)

    def refresh(self):
        for w in self._scroll.winfo_children():
            w.destroy()

        try:
            from database import db
            ships = db.get_shipyard_ships()
        except Exception:
            ships = []

        if not ships:
            self._info_lbl.configure(
                text="No shipyard data — run ExplorationStrategy to discover ships for sale")
            return

        yards = len({s["waypoint_symbol"] for s in ships})
        self._info_lbl.configure(
            text=f"{len(ships)} ship type(s) known across {yards} shipyard(s)  "
                 f"— prices may be outdated, re-run Exploration to refresh")

        for row_idx, ship in enumerate(ships):
            color = ("gray85", "gray20") if row_idx % 2 == 0 else ("gray90", "gray17")
            row_fr = ctk.CTkFrame(self._scroll, fg_color=color, corner_radius=4)
            row_fr.grid(row=row_idx, column=0, sticky="ew", padx=4, pady=2)

            ts = ship.get("recorded_at")
            recorded_str = (datetime.datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")
                            if ts else "?")
            price = ship.get("purchase_price") or 0

            values = [
                ship["waypoint_symbol"],
                ship["ship_type"],
                f"{price:,}",
                recorded_str,
            ]
            for c, (val, (_, width)) in enumerate(zip(values, _COLS)):
                ctk.CTkLabel(row_fr, text=val, width=width,
                             font=ctk.CTkFont(size=11), anchor="w").grid(
                    row=0, column=c, padx=8, pady=5, sticky="w")

            ctk.CTkButton(
                row_fr, text="Buy →", width=80, height=26,
                fg_color="#27ae60", hover_color="#1e8449",
                command=lambda s=ship: self._open_buy_dialog(s),
            ).grid(row=0, column=len(_COLS), padx=8, pady=5)

    def _open_buy_dialog(self, ship_data: dict):
        BuyShipDialog(self, self._state, ship_data)


# ---------------------------------------------------------------------------
# Buy dialog
# ---------------------------------------------------------------------------

class BuyShipDialog(ctk.CTkToplevel):
    def __init__(self, parent, app_state, ship_data: dict):
        super().__init__(parent)
        self._state = app_state
        self._ship_data = ship_data
        self.title("Purchase Ship")
        self.resizable(False, False)
        self.grab_set()

        ship_type = ship_data["ship_type"]
        waypoint  = ship_data["waypoint_symbol"]
        price     = ship_data.get("purchase_price") or 0

        ctk.CTkLabel(self, text=ship_type,
                     font=ctk.CTkFont(size=15, weight="bold")).pack(padx=24, pady=(16, 2))
        ctk.CTkLabel(self, text=f"Shipyard: {waypoint}  •  {price:,} cr",
                     font=ctk.CTkFont(size=11), text_color="gray55").pack(padx=24, pady=(0, 10))

        ctk.CTkFrame(self, height=2, fg_color=("gray70", "gray30")).pack(fill="x", padx=16)

        form = ctk.CTkFrame(self, fg_color="transparent")
        form.pack(fill="x", padx=20, pady=12)
        form.grid_columnconfigure(1, weight=1)

        font12 = ctk.CTkFont(size=12)

        # Agent
        agents = [a.symbol for a in app_state.get_agents()]
        ctk.CTkLabel(form, text="Agent:", font=font12).grid(
            row=0, column=0, sticky="w", padx=(0, 14), pady=5)
        self._agent_var = ctk.StringVar(value=agents[0] if agents else "")
        ctk.CTkOptionMenu(form, values=agents or ["—"],
                          variable=self._agent_var, width=200,
                          command=self._on_agent_change).grid(row=0, column=1, sticky="w", pady=5)

        # Traveling ship (the one that will fly to the shipyard)
        ctk.CTkLabel(form, text="Traveling ship:", font=font12).grid(
            row=1, column=0, sticky="w", padx=(0, 14), pady=5)
        self._ship_var = ctk.StringVar()
        self._ship_menu = ctk.CTkOptionMenu(form, values=["—"],
                                             variable=self._ship_var, width=200)
        self._ship_menu.grid(row=1, column=1, sticky="w", pady=5)

        # Strategy for the newly purchased ship
        ctk.CTkLabel(form, text="New ship strategy:", font=font12).grid(
            row=2, column=0, sticky="w", padx=(0, 14), pady=5)
        self._strategy_var = ctk.StringVar(value="mining")
        ctk.CTkOptionMenu(form, values=STRATEGIES,
                          variable=self._strategy_var, width=200).grid(
            row=2, column=1, sticky="w", pady=5)

        self._update_ships(self._agent_var.get())

        ctk.CTkLabel(self,
                     text="The selected ship will navigate to the shipyard,\n"
                          "dock, and make the purchase. The new ship will start\n"
                          "with the chosen strategy automatically.",
                     font=ctk.CTkFont(size=10), text_color="gray50",
                     justify="left").pack(padx=24, pady=(0, 10))

        ctk.CTkFrame(self, height=2, fg_color=("gray70", "gray30")).pack(fill="x", padx=16)
        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(fill="x", padx=20, pady=12)
        ctk.CTkButton(btn_row, text="Cancel", width=90,
                      fg_color="gray40", hover_color="gray30",
                      command=self.destroy).pack(side="right", padx=(8, 0))
        ctk.CTkButton(btn_row, text="Confirm Purchase", width=130,
                      fg_color="#27ae60", hover_color="#1e8449",
                      command=self._confirm).pack(side="right")

        self._center()

    def _on_agent_change(self, agent_symbol: str):
        self._update_ships(agent_symbol)

    def _update_ships(self, agent_symbol: str):
        ships = [s.symbol for s in self._state.get_ships()
                 if s.agent_symbol == agent_symbol]
        vals = ships or ["— no ships —"]
        self._ship_var.set(vals[0])
        self._ship_menu.configure(values=vals)

    def _confirm(self):
        agent = self._agent_var.get()
        traveling = self._ship_var.get()
        if not agent or not traveling or traveling.startswith("—"):
            return
        command_queue.put(Command(
            type=CommandType.BUY_SHIP,
            payload={
                "agent_symbol":           agent,
                "traveling_ship_symbol":  traveling,
                "ship_type":              self._ship_data["ship_type"],
                "shipyard_waypoint":      self._ship_data["waypoint_symbol"],
                "new_ship_strategy":      self._strategy_var.get(),
            },
        ))
        self.destroy()

    def _center(self):
        self.update_idletasks()
        w, h = self.winfo_width(), self.winfo_height()
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"+{(sw - w) // 2}+{(sh - h) // 2}")
