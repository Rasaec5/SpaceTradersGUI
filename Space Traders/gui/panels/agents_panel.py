import customtkinter as ctk
from gui.state import CommandType, Command, command_queue


class AgentsPanel(ctk.CTkFrame):
    def __init__(self, parent, app_state, **kwargs):
        super().__init__(parent, **kwargs)
        self._state = app_state
        self._cards: dict[str, ctk.CTkFrame] = {}

        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(self, text="Agents",
                     font=ctk.CTkFont(size=14, weight="bold")).grid(
            row=0, column=0, sticky="w", padx=12, pady=(10, 4))

        self._inner = ctk.CTkScrollableFrame(self)
        self._inner.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 8))
        self._inner.grid_columnconfigure(0, weight=1)

    def refresh(self):
        for idx, agent in enumerate(self._state.get_agents()):
            if agent.symbol not in self._cards:
                self._cards[agent.symbol] = self._build_card(agent, idx)
            else:
                self._update_card(agent)

    def _build_card(self, agent, idx) -> ctk.CTkFrame:
        card = ctk.CTkFrame(self._inner, corner_radius=8)
        card.grid(row=idx, column=0, sticky="ew", padx=6, pady=6)
        card.grid_columnconfigure(1, weight=1)

        dot_color = "#2ecc71" if agent.online else "#e74c3c"
        dot = ctk.CTkLabel(card, text="●", text_color=dot_color,
                            font=ctk.CTkFont(size=16))
        dot.grid(row=0, column=0, padx=(10, 6), pady=10)
        card._dot = dot

        info = ctk.CTkFrame(card, fg_color="transparent")
        info.grid(row=0, column=1, sticky="w", pady=8)

        ctk.CTkLabel(info, text=agent.symbol,
                     font=ctk.CTkFont(size=14, weight="bold")).grid(
            row=0, column=0, sticky="w")

        credits_lbl = ctk.CTkLabel(info,
                                    text=f"{agent.credits:,} cr  |  {agent.ship_count} ship(s)",
                                    font=ctk.CTkFont(size=12))
        credits_lbl.grid(row=1, column=0, sticky="w")
        card._credits_lbl = credits_lbl

        ctk.CTkButton(card, text="Refresh", width=80, height=28,
                      command=lambda s=agent.symbol: self._refresh_agent(s)).grid(
            row=0, column=2, padx=10)

        return card

    def _update_card(self, agent):
        card = self._cards[agent.symbol]
        dot_color = "#2ecc71" if agent.online else "#e74c3c"
        card._dot.configure(text_color=dot_color)
        card._credits_lbl.configure(
            text=f"{agent.credits:,} cr  |  {agent.ship_count} ship(s)")

    def _refresh_agent(self, agent_symbol: str):
        command_queue.put(Command(
            type=CommandType.REFRESH_AGENT,
            payload={"agent_symbol": agent_symbol},
        ))
