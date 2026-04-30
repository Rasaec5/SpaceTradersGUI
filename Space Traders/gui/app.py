"""
Main GUI window — tabbed layout with Agents, Fleet, Contracts, and Log panels.
Polls AppState every 2 seconds and processes commands from the queue.
"""
import customtkinter as ctk

from gui.state import AppState, command_queue
from gui.panels.agents_panel import AgentsPanel
from gui.panels.fleet_panel import FleetPanel
from gui.panels.contracts_panel import ContractsPanel
from gui.panels.log_panel import LogPanel
from gui.panels.map_panel import MapPanel
from gui.panels.shipyard_panel import ShipyardPanel
from gui.panels.control_panel import ControlPanel

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

_REFRESH_MS = 2000   # poll interval


class SpaceTradersApp(ctk.CTk):
    def __init__(self, app_state: AppState, command_handler=None, on_close=None):
        super().__init__()
        self._state = app_state
        self._command_handler = command_handler   # callable(Command) — set by AgentManager
        self._on_close = on_close                 # called before window destroys

        self.title("SpaceTraders Automation")
        self.geometry("1200x700")
        self.minsize(950, 560)
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.protocol("WM_DELETE_WINDOW", self._handle_close)
        self._build_header()
        self._build_tabs()
        self._schedule_refresh()

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------

    def _build_header(self):
        header = ctk.CTkFrame(self, height=48, corner_radius=0,
                               fg_color=("gray85", "gray15"))
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(header, text="SpaceTraders Automation",
                     font=ctk.CTkFont(size=16, weight="bold")).grid(
            row=0, column=0, padx=16, pady=10, sticky="w")

        self._status_lbl = ctk.CTkLabel(header, text="Starting...",
                                         font=ctk.CTkFont(size=12),
                                         text_color="gray60")
        self._status_lbl.grid(row=0, column=1, padx=16, sticky="e")

    def _build_tabs(self):
        tabs = ctk.CTkTabview(self)
        tabs.grid(row=1, column=0, sticky="nsew", padx=8, pady=8)

        for name in ("Agents", "Fleet", "Contracts", "Shipyard", "Map", "Control", "Log"):
            tabs.add(name)

        for name in ("Agents", "Fleet", "Contracts", "Shipyard", "Map", "Control", "Log"):
            tabs.tab(name).grid_rowconfigure(0, weight=1)
            tabs.tab(name).grid_columnconfigure(0, weight=1)

        self._agents_panel = AgentsPanel(tabs.tab("Agents"), self._state)
        self._agents_panel.grid(row=0, column=0, sticky="nsew")

        self._fleet_panel = FleetPanel(tabs.tab("Fleet"), self._state)
        self._fleet_panel.grid(row=0, column=0, sticky="nsew")

        self._contracts_panel = ContractsPanel(tabs.tab("Contracts"), self._state)
        self._contracts_panel.grid(row=0, column=0, sticky="nsew")

        self._shipyard_panel = ShipyardPanel(tabs.tab("Shipyard"), self._state)
        self._shipyard_panel.grid(row=0, column=0, sticky="nsew")

        self._map_panel = MapPanel(tabs.tab("Map"))
        self._map_panel.grid(row=0, column=0, sticky="nsew")

        self._control_panel = ControlPanel(tabs.tab("Control"), self._state)
        self._control_panel.grid(row=0, column=0, sticky="nsew")

        self._log_panel = LogPanel(tabs.tab("Log"), self._state)
        self._log_panel.grid(row=0, column=0, sticky="nsew")

    # ------------------------------------------------------------------
    # Refresh loop
    # ------------------------------------------------------------------

    def _schedule_refresh(self):
        self.after(_REFRESH_MS, self._refresh)

    def _handle_close(self):
        if self._on_close:
            try:
                self._on_close()
            except Exception:
                pass
        self.destroy()

    def _refresh(self):
        try:
            self._agents_panel.refresh()
            self._fleet_panel.refresh()
            self._contracts_panel.refresh()
            self._map_panel.refresh()
            self._control_panel.refresh()
            self._log_panel.refresh()

            agents = self._state.get_agents()
            online = sum(1 for a in agents if a.online)
            ships = self._state.get_ships()
            self._status_lbl.configure(
                text=f"{online}/{len(agents)} agents online  •  {len(ships)} ship(s) active"
            )

            # Drain and dispatch commands
            self._process_commands()
        except Exception:
            pass
        self._schedule_refresh()

    def _process_commands(self):
        """Hand queued GUI commands off to the AgentManager handler."""
        if not self._command_handler:
            return
        while not command_queue.empty():
            try:
                cmd = command_queue.get_nowait()
                self._command_handler(cmd)
            except Exception:
                break
