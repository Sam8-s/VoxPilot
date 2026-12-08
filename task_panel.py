"""Small always-on-top checklist with a Stop button. It never takes keyboard focus."""
import ctypes
import tkinter as tk

MARKS = {"running": "▶", "done": "✓", "failed": "✗"}


class TaskPanel(tk.Toplevel):
    def __init__(self, master, goal, on_stop):
        super().__init__(master)
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(bg="#1e1e24", padx=10, pady=8)
        self.geometry(f"+{self.winfo_screenwidth() - 340}+20")
        style = {"bg": "#1e1e24", "fg": "#f3f4f6", "anchor": "w", "wraplength": 290,
                 "justify": "left", "width": 40}
        self.style = style
        tk.Label(self, text=goal[:80], font=("Segoe UI", 10, "bold"), **style).pack()
        self.rows = {}
        self.stop_btn = tk.Button(self, text="Stop", bg="#ef4444", fg="white", relief="flat",
                                  command=lambda: (on_stop(), self.stop_btn.config(text="Stopping...")))
        self.stop_btn.pack(side="bottom", fill="x", pady=(6, 0))
        self.update_idletasks()
        user32 = ctypes.windll.user32
        hwnd = user32.GetParent(self.winfo_id())
        user32.SetWindowLongW(hwnd, -20, user32.GetWindowLongW(hwnd, -20) | 0x08000000)  # no focus
        user32.SetWindowDisplayAffinity(hwnd, 0x11)  # keep it out of screenshots

    def set_step(self, n, text, state):
        if n not in self.rows:
            self.rows[n] = tk.Label(self, **self.style)
            self.rows[n].pack()
        self.rows[n].config(text=f"{MARKS[state]} {n}. {text}")