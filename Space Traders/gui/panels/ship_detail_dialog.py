"""
Ship detail dialog — shows cargo inventory, fuel, nav info, and frame
for a single ship.  Reads from ShipState (no extra API calls).
"""
import customtkinter as ctk


class ShipDetailDialog(ctk.CTkToplevel):
    def __init__(self, parent, ship_state):
        super().__init__(parent)
        s = ship_state
        self.title(f"Ship Detail — {s.symbol}")
        self.resizable(False, False)
        self.grab_set()

        # ---- Header ----
        ctk.CTkLabel(self, text=s.symbol,
                     font=ctk.CTkFont(size=16, weight="bold")).pack(padx=24, pady=(16, 2))

        sub = []
        if s.frame_name:
            sub.append(s.frame_name)
        if s.role:
            sub.append(s.role)
        ctk.CTkLabel(self, text="  •  ".join(sub) if sub else "Unknown frame",
                     font=ctk.CTkFont(size=11), text_color="gray55").pack(padx=24, pady=(0, 8))

        ctk.CTkFrame(self, height=2, fg_color=("gray70", "gray30")).pack(fill="x", padx=16)

        # ---- Info grid ----
        info = ctk.CTkFrame(self, fg_color="transparent")
        info.pack(fill="x", padx=20, pady=8)
        info.grid_columnconfigure(1, weight=1)
        info.grid_columnconfigure(3, weight=1)

        fuel_color = ("#e74c3c" if s.fuel_pct < 0.25
                      else "#e67e22" if s.fuel_pct < 0.5 else "#2ecc71")
        cargo_color = ("#e74c3c" if s.cargo_pct > 0.9
                       else "#e67e22" if s.cargo_pct > 0.7 else "#3498db")

        rows = [
            ("Agent",     s.agent_symbol,               "Strategy",  s.strategy),
            ("Status",    s.nav_status,                  "Waypoint",  s.waypoint),
            ("Fuel",      f"{s.fuel_pct*100:.0f}%",      "Cycles",    str(s.cycles)),
            ("Action",    s.current_action,              "",          ""),
        ]
        label_font = ctk.CTkFont(size=11)
        key_color  = "gray55"
        for r, (k1, v1, k2, v2) in enumerate(rows):
            ctk.CTkLabel(info, text=k1 + (":" if k1 else ""), font=label_font,
                         text_color=key_color, anchor="e").grid(
                row=r, column=0, sticky="e", padx=(0, 6), pady=2)

            lbl_v1 = ctk.CTkLabel(info, text=v1, font=label_font, anchor="w")
            if k1 == "Fuel":
                lbl_v1.configure(text_color=fuel_color)
            lbl_v1.grid(row=r, column=1, sticky="w", pady=2)

            if k2:
                ctk.CTkLabel(info, text=k2 + ":", font=label_font,
                             text_color=key_color, anchor="e").grid(
                    row=r, column=2, sticky="e", padx=(16, 6), pady=2)
                ctk.CTkLabel(info, text=v2, font=label_font, anchor="w").grid(
                    row=r, column=3, sticky="w", pady=2)

        # ---- Cargo ----
        ctk.CTkFrame(self, height=2, fg_color=("gray70", "gray30")).pack(fill="x", padx=16)

        cargo_hdr = ctk.CTkFrame(self, fg_color="transparent")
        cargo_hdr.pack(fill="x", padx=20, pady=(8, 2))
        cargo_hdr.grid_columnconfigure(0, weight=1)

        used, cap = s.cargo_units, s.cargo_capacity
        pct = used / cap if cap else 0.0
        ctk.CTkLabel(cargo_hdr, text="Cargo Hold",
                     font=ctk.CTkFont(size=13, weight="bold")).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(cargo_hdr, text=f"{used} / {cap} units ({pct*100:.0f}%)",
                     font=ctk.CTkFont(size=11), text_color=cargo_color).grid(row=0, column=1, sticky="e")

        bar = ctk.CTkProgressBar(self, progress_color=cargo_color)
        bar.set(pct)
        bar.pack(fill="x", padx=20, pady=(0, 6))

        if not s.cargo_inventory:
            ctk.CTkLabel(self, text="Cargo hold is empty.",
                         font=ctk.CTkFont(size=11), text_color="gray50").pack(pady=10)
        else:
            scroll = ctk.CTkScrollableFrame(
                self, height=min(len(s.cargo_inventory) * 34 + 8, 220))
            scroll.pack(fill="x", padx=12, pady=(0, 6))
            scroll.grid_columnconfigure(0, weight=1)

            # Column headers
            hdr = ctk.CTkFrame(scroll, fg_color="transparent")
            hdr.grid(row=0, column=0, sticky="ew", padx=4, pady=(0, 2))
            hdr.grid_columnconfigure(0, weight=1)
            ctk.CTkLabel(hdr, text="Item", font=ctk.CTkFont(size=10, weight="bold"),
                         anchor="w").grid(row=0, column=0, sticky="w")
            ctk.CTkLabel(hdr, text="Units", font=ctk.CTkFont(size=10, weight="bold"),
                         anchor="e").grid(row=0, column=1, sticky="e", padx=(0, 4))
            ctk.CTkLabel(hdr, text="% of cargo", font=ctk.CTkFont(size=10, weight="bold"),
                         anchor="e").grid(row=0, column=2, sticky="e", padx=(0, 8))

            for i, item in enumerate(sorted(s.cargo_inventory,
                                            key=lambda x: x.get("units", 0), reverse=True)):
                row_color = ("gray85", "gray22") if i % 2 == 0 else ("gray90", "gray18")
                row_fr = ctk.CTkFrame(scroll, fg_color=row_color, corner_radius=4)
                row_fr.grid(row=i + 1, column=0, sticky="ew", padx=2, pady=1)
                row_fr.grid_columnconfigure(0, weight=1)

                name  = item.get("name") or item.get("symbol", "?")
                units = item.get("units", 0)
                share = units / cap * 100 if cap else 0

                ctk.CTkLabel(row_fr, text=name, font=ctk.CTkFont(size=11),
                             anchor="w").grid(row=0, column=0, sticky="w", padx=8, pady=3)
                ctk.CTkLabel(row_fr, text=f"{units:,}",
                             font=ctk.CTkFont(size=11), anchor="e",
                             width=60).grid(row=0, column=1, sticky="e", padx=4, pady=3)
                ctk.CTkLabel(row_fr, text=f"{share:.1f}%",
                             font=ctk.CTkFont(size=10), text_color="gray55", anchor="e",
                             width=64).grid(row=0, column=2, sticky="e", padx=(0, 8), pady=3)

        ctk.CTkButton(self, text="Close", width=90, command=self.destroy).pack(pady=(4, 14))
        self._center()

    def _center(self):
        self.update_idletasks()
        w, h = self.winfo_width(), self.winfo_height()
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"+{(sw - w) // 2}+{(sh - h) // 2}")
