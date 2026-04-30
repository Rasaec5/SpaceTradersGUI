import customtkinter as ctk
from gui.state import CommandType, Command, command_queue


class ContractsPanel(ctk.CTkFrame):
    def __init__(self, parent, app_state, **kwargs):
        super().__init__(parent, **kwargs)
        self._state = app_state
        self._contract_frames: dict[str, ctk.CTkFrame] = {}

        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.grid_rowconfigure(2, weight=1)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 4))
        header.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(header, text="Contracts",
                     font=ctk.CTkFont(size=14, weight="bold")).grid(
            row=0, column=0, sticky="w")
        ctk.CTkButton(header, text="Refresh", width=80, height=26,
                      command=self._refresh_all_agents).grid(
            row=0, column=1, sticky="e")

        # Filter bar
        fbar = ctk.CTkFrame(self, fg_color="transparent")
        fbar.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 4))
        ctk.CTkLabel(fbar, text="Show:", font=ctk.CTkFont(size=12)).pack(side="left", padx=(0, 6))
        self._filter_var = ctk.StringVar(value="All")
        for label in ("All", "Available", "Active", "Fulfilled"):
            ctk.CTkRadioButton(
                fbar, text=label, value=label, variable=self._filter_var,
                command=self.refresh, font=ctk.CTkFont(size=12),
            ).pack(side="left", padx=6)

        self._scroll = ctk.CTkScrollableFrame(self)
        self._scroll.grid(row=2, column=0, sticky="nsew", padx=8, pady=(0, 8))
        self._scroll.grid_columnconfigure(0, weight=1)

    def refresh(self):
        all_contracts = self._state.get_contracts()
        ships = self._state.get_ships()
        ship_symbols = [s.symbol for s in ships]

        # Apply filter
        flt = self._filter_var.get()
        if flt == "Available":
            contracts = [c for c in all_contracts if not c.accepted and not c.fulfilled]
        elif flt == "Active":
            contracts = [c for c in all_contracts if c.accepted and not c.fulfilled]
        elif flt == "Fulfilled":
            contracts = [c for c in all_contracts if c.fulfilled]
        else:
            # All: show Active first, then Available, then Fulfilled
            contracts = (
                [c for c in all_contracts if c.accepted and not c.fulfilled] +
                [c for c in all_contracts if not c.accepted and not c.fulfilled] +
                [c for c in all_contracts if c.fulfilled]
            )

        # Remove cards no longer in filtered view
        visible_ids = {c.id for c in contracts}
        for cid in list(self._contract_frames):
            if cid not in visible_ids:
                self._contract_frames[cid].grid_forget()
                self._contract_frames[cid].destroy()
                del self._contract_frames[cid]

        for idx, contract in enumerate(contracts):
            if contract.id not in self._contract_frames:
                card = self._build_card(contract, ship_symbols, idx)
                self._contract_frames[contract.id] = card
            else:
                self._contract_frames[contract.id].grid(
                    row=idx, column=0, sticky="ew", padx=4, pady=4)
                self._refresh_card(contract, ship_symbols)

    def _build_card(self, contract, ship_symbols, idx) -> ctk.CTkFrame:
        color = ("gray85", "gray20") if idx % 2 == 0 else ("gray90", "gray17")
        card = ctk.CTkFrame(self._scroll, corner_radius=6, fg_color=color)
        card.grid(row=idx, column=0, sticky="ew", padx=4, pady=4)
        card.grid_columnconfigure(1, weight=1)
        card._contract_id = contract.id

        # Left info block
        info = ctk.CTkFrame(card, fg_color="transparent")
        info.grid(row=0, column=0, sticky="nw", padx=10, pady=8)

        status_color = "#2ecc71" if contract.accepted else "#e67e22"
        if contract.fulfilled:
            status_color = "#95a5a6"

        ctk.CTkLabel(info, text=f"{contract.type}  •  {contract.faction}",
                     font=ctk.CTkFont(size=13, weight="bold")).grid(
            row=0, column=0, columnspan=2, sticky="w")

        ctk.CTkLabel(info, text="Status:", font=ctk.CTkFont(size=11)).grid(
            row=1, column=0, sticky="w", pady=1)
        status_lbl = ctk.CTkLabel(info,
                                   text=self._status_text(contract),
                                   text_color=status_color,
                                   font=ctk.CTkFont(size=11, weight="bold"))
        status_lbl.grid(row=1, column=1, sticky="w", padx=(4, 0))
        card._status_lbl = status_lbl

        ctk.CTkLabel(info, text="Payout:", font=ctk.CTkFont(size=11)).grid(
            row=2, column=0, sticky="w", pady=1)
        ctk.CTkLabel(info,
                     text=f"+{contract.on_accepted:,} cr  /  +{contract.on_fulfilled:,} cr on fulfill",
                     font=ctk.CTkFont(size=11)).grid(row=2, column=1, sticky="w", padx=(4, 0))

        ctk.CTkLabel(info, text="Deadline:", font=ctk.CTkFont(size=11)).grid(
            row=3, column=0, sticky="w", pady=1)
        deadline_short = contract.deadline[:10] if contract.deadline else "?"
        ctk.CTkLabel(info, text=deadline_short, font=ctk.CTkFont(size=11)).grid(
            row=3, column=1, sticky="w", padx=(4, 0))

        # Deliver items
        if contract.deliver_items:
            ctk.CTkLabel(info, text="Deliver:", font=ctk.CTkFont(size=11)).grid(
                row=4, column=0, sticky="nw", pady=(4, 1))
            deliver_frame = ctk.CTkFrame(info, fg_color="transparent")
            deliver_frame.grid(row=4, column=1, sticky="w", padx=(4, 0))
            card._deliver_frame = deliver_frame
            self._build_deliver_items(deliver_frame, contract.deliver_items)

        # Right action block
        actions = ctk.CTkFrame(card, fg_color="transparent")
        actions.grid(row=0, column=1, sticky="ne", padx=10, pady=8)

        if not contract.accepted and not contract.fulfilled:
            agent_symbols = [a.symbol for a in self._state.get_agents()]
            agent_var = ctk.StringVar(
                value=contract.agent_symbol if contract.agent_symbol in agent_symbols
                else (agent_symbols[0] if agent_symbols else "")
            )
            card._agent_var = agent_var
            ctk.CTkOptionMenu(
                actions, values=agent_symbols or ["No agents"],
                variable=agent_var, width=140,
            ).grid(row=0, column=0, padx=4, pady=2)
            ctk.CTkButton(
                actions, text="Accept", width=90, height=30,
                fg_color="#27ae60", hover_color="#1e8449",
                command=lambda c=contract, v=agent_var: self._accept(c, v.get()),
            ).grid(row=1, column=0, padx=4, pady=2)

        if contract.accepted and not contract.fulfilled:
            ship_var = ctk.StringVar(value=ship_symbols[0] if ship_symbols else "")
            card._ship_var = ship_var
            ctk.CTkOptionMenu(actions, values=ship_symbols or ["No ships"],
                               variable=ship_var, width=160).grid(
                row=1, column=0, padx=4, pady=2)
            ctk.CTkButton(
                actions, text="Assign Ship", width=90, height=30,
                command=lambda: self._assign(contract, ship_var.get()),
            ).grid(row=2, column=0, padx=4, pady=2)

        return card

    def _refresh_card(self, contract, ship_symbols):
        card = self._contract_frames[contract.id]
        if hasattr(card, "_status_lbl"):
            status_color = "#2ecc71" if contract.accepted else "#e67e22"
            if contract.fulfilled:
                status_color = "#95a5a6"
            card._status_lbl.configure(
                text=self._status_text(contract),
                text_color=status_color,
            )
        if hasattr(card, "_deliver_frame"):
            for w in card._deliver_frame.winfo_children():
                w.destroy()
            self._build_deliver_items(card._deliver_frame, contract.deliver_items)

    def _build_deliver_items(self, parent, items):
        for i, item in enumerate(items):
            done = item.get("fulfilled", 0)
            req = item.get("required", 0)
            pct = done / req if req else 1.0
            color = "#2ecc71" if pct >= 1.0 else "#3498db"
            text = (f"{item.get('symbol','?')}  "
                    f"{done}/{req}  → {item.get('destination','?')}")
            ctk.CTkLabel(parent, text=text, text_color=color,
                         font=ctk.CTkFont(size=11)).grid(
                row=i, column=0, sticky="w")

    def _status_text(self, contract) -> str:
        if contract.fulfilled:
            return "Fulfilled"
        if contract.accepted:
            return "Active"
        return "Available"

    def _refresh_all_agents(self):
        """Send a REFRESH_AGENT command for every known agent."""
        for agent in self._state.get_agents():
            command_queue.put(Command(
                type=CommandType.REFRESH_AGENT,
                payload={"agent_symbol": agent.symbol},
            ))

    def _accept(self, contract, agent_symbol: str = None):
        command_queue.put(Command(
            type=CommandType.ACCEPT_CONTRACT,
            payload={
                "agent_symbol": agent_symbol or contract.agent_symbol,
                "contract_id": contract.id,
            },
        ))

    def _assign(self, contract, ship_symbol: str):
        if not ship_symbol or ship_symbol == "No ships":
            return
        command_queue.put(Command(
            type=CommandType.ASSIGN_CONTRACT,
            payload={"ship_symbol": ship_symbol, "contract_id": contract.id},
        ))
