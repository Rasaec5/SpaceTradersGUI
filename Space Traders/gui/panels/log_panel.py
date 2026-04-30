import customtkinter as ctk


class LogPanel(ctk.CTkFrame):
    def __init__(self, parent, app_state, **kwargs):
        super().__init__(parent, **kwargs)
        self._state = app_state
        self._last_count = 0

        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 0))
        ctk.CTkLabel(header, text="Activity Log", font=ctk.CTkFont(size=14, weight="bold")).pack(side="left")
        ctk.CTkButton(header, text="Clear", width=60, height=24,
                      command=self._clear).pack(side="right")

        self._textbox = ctk.CTkTextbox(self, state="disabled", wrap="word",
                                        font=ctk.CTkFont(family="Courier New", size=12))
        self._textbox.grid(row=1, column=0, sticky="nsew", padx=10, pady=10)

    def refresh(self):
        lines = self._state.get_log()
        if len(lines) == self._last_count:
            return
        new_lines = lines[self._last_count:]
        self._last_count = len(lines)
        self._textbox.configure(state="normal")
        for line in new_lines:
            self._textbox.insert("end", line + "\n")
        self._textbox.see("end")
        self._textbox.configure(state="disabled")

    def _clear(self):
        with self._state._lock:
            self._state.log_lines.clear()
        self._last_count = 0
        self._textbox.configure(state="normal")
        self._textbox.delete("1.0", "end")
        self._textbox.configure(state="disabled")
