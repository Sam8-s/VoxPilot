
"""VoxPilot — ChatGPT-style docked side widget with an animated voice orb.
 
Run:  python ui.py
"""
import ctypes
import math
import threading
import time
import tkinter as tk
 
import customtkinter as ctk
import numpy as np
import pyautogui
import sounddevice as sd
 
import config
from task_panel import TaskPanel
from actions import dispatcher
from core import agent, brain, listener, rules, speaker
 
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.25
 
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass
 
FOCUS_SENSITIVE = {"type_text", "hotkey", "press", "scroll", "window", "click_target"}
 
# Palette (ChatGPT-inspired dark)
BG = "#141418"
SURFACE = "#1e1e24"
USER_BUBBLE = "#2a2b36"
BOT_BUBBLE = "#1a1a22"
BORDER = "#2c2c38"
TEXT = "#f3f4f6"
MUTED = "#9ca3af"
ACCENT = "#3b82f6"
RED = "#ef4444"
PURPLE = "#a855f7"
GREEN = "#22c55e"
 
 
class VoxPilotSideWidget(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("dark")
 
        self.overrideredirect(True)  # sleek borderless side widget
        self.attributes("-topmost", True)
        self.configure(fg_color=BG)
 
        self._panel_w = 380
        self._screen_w = self.winfo_screenwidth()
        self._screen_h = self.winfo_screenheight()
        self._panel_h = 430
        self._collapsed = False
 
        # State
        self._state = "idle"  # idle | listening | thinking | speaking
        self._recording = False
        self._busy = False
        self._hidden = False
        self._voice_on = True
        self._frames = []
        self._stream = None
        self._mic_level = 0.0
        self._phase = 0.0
        self._drag_x = 0
        self._drag_y = 0
 
        self._dock_right()
        self._build_ui()
        self._check_setup()
        self._hotkey = threading.Event()
        threading.Thread(target=self._watch_hotkey, daemon=True).start()
        self._animate_orb()
 
    def _watch_hotkey(self):  # Ctrl+Alt+Space from any app
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        if not user32.RegisterHotKey(None, 1, 0x0001 | 0x0002, 0x20):
            print("  Ctrl+Alt+Space is already used by another program")
            return
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == 0x0312:
                self._hotkey.set()
 
    # ------------------------------------------------------------ Positioning
    def _dock_right(self):
        x = self._screen_w - self._panel_w - 20
        y = self._screen_h - self._panel_h - 60
        self.geometry(f"{self._panel_w}x{self._panel_h}+{x}+{y}")
 
    def _toggle_collapse(self):
        if not self._collapsed:
            self._collapsed = True
            self.main_container.pack_forget()
            self.mini_container.pack(fill="both", expand=True)
            size = 76
            x = self._screen_w - size - 24
            y = self._screen_h - size - 72
            self.geometry(f"{size}x{size}+{x}+{y}")
        else:
            self._collapsed = False
            self.mini_container.pack_forget()
            self.main_container.pack(fill="both", expand=True)
            self._dock_right()
 
    def _start_drag(self, event):
        self._drag_x = event.x
        self._drag_y = event.y
 
    def _on_drag(self, event):
        x = self.winfo_x() + (event.x - self._drag_x)
        y = self.winfo_y() + (event.y - self._drag_y)
        self.geometry(f"+{x}+{y}")
 
    # ------------------------------------------------------------------ Layout
    def _build_ui(self):
        # --- Expanded side-widget container
        self.main_container = ctk.CTkFrame(
            self, fg_color=BG, corner_radius=16, border_width=1, border_color=BORDER
        )
        self.main_container.pack(fill="both", expand=True)
 
        # Custom draggable header
        header = ctk.CTkFrame(self.main_container, fg_color="transparent", height=44)
        header.pack(fill="x", padx=12, pady=(10, 0))
        header.bind("<Button-1>", self._start_drag)
        header.bind("<B1-Motion>", self._on_drag)
 
        title = ctk.CTkLabel(
            header,
            text=f"VoxPilot",
            font=("Segoe UI", 15, "bold"),
            text_color=TEXT,
        )
        title.pack(side="left", padx=4)
        title.bind("<Button-1>", self._start_drag)
        title.bind("<B1-Motion>", self._on_drag)
 
        pill = ctk.CTkLabel(
            header,
            text=config.PROVIDER.upper(),
            font=("Segoe UI", 10, "bold"),
            text_color="#93c5fd",
            fg_color="#1e293b",
            corner_radius=8,
            padx=8,
            pady=2,
        )
        pill.pack(side="left", padx=6)
 
        ctk.CTkButton(
            header,
            text="✕",
            width=28,
            height=28,
            corner_radius=14,
            fg_color="transparent",
            hover_color="#3f1d24",
            text_color=MUTED,
            command=self.destroy,
        ).pack(side="right", padx=(2, 0))
 
        ctk.CTkButton(
            header,
            text="—",
            width=28,
            height=28,
            corner_radius=14,
            fg_color="transparent",
            hover_color=SURFACE,
            text_color=MUTED,
            command=self._toggle_collapse,
        ).pack(side="right", padx=2)
 
        self.mute_btn = ctk.CTkButton(
            header,
            text="🔊",
            width=28,
            height=28,
            corner_radius=14,
            fg_color="transparent",
            hover_color=SURFACE,
            text_color=TEXT,
            command=self._toggle_voice,
        )
        self.mute_btn.pack(side="right", padx=2)
 
        # Animated Voice Orb (click orb to talk / stop)
        orb_wrap = ctk.CTkFrame(self.main_container, fg_color="transparent")
        orb_wrap.pack(fill="x", pady=(4, 2))
 
        self.orb_canvas = tk.Canvas(
            orb_wrap, width=160, height=160, bg=BG, highlightthickness=0, cursor="hand2"
        )
        self.orb_canvas.pack()
        self.orb_canvas.bind("<Button-1>", lambda _e: self._toggle_mic())
 
        self.status_label = ctk.CTkLabel(
            orb_wrap,
            text="Tap orb to speak",
            font=("Segoe UI", 12),
            text_color=MUTED,
        )
        self.status_label.pack(pady=(0, 6))
 
        # Scrollable chat feed
        self.chat_scroll = ctk.CTkScrollableFrame(
            self.main_container,
            fg_color="transparent",
            scrollbar_button_color="#2a2a35",
            scrollbar_button_hover_color="#3a3a48",
        )
        self.chat_scroll.pack(fill="both", expand=True, padx=8, pady=4)
 
        # Bottom ChatGPT-style pill input bar
        input_wrap = ctk.CTkFrame(
            self.main_container,
            fg_color=SURFACE,
            corner_radius=22,
            border_width=1,
            border_color=BORDER,
        )
        input_wrap.pack(fill="x", padx=12, pady=(6, 14))
 
        self.entry = ctk.CTkEntry(
            input_wrap,
            placeholder_text="Message VoxPilot...",
            fg_color="transparent",
            border_width=0,
            text_color=TEXT,
            font=("Segoe UI", 13),
            height=38,
        )
        self.entry.pack(side="left", fill="x", expand=True, padx=(14, 4), pady=4)
        self.entry.bind("<Return>", lambda _e: self._on_send())
 
        self.mic_btn = ctk.CTkButton(
            input_wrap,
            text="🎙",
            width=34,
            height=34,
            corner_radius=17,
            fg_color="transparent",
            hover_color="#2d2d3a",
            font=("Segoe UI", 15),
            command=self._toggle_mic,
        )
        self.mic_btn.pack(side="right", padx=(2, 4))
 
        self.send_btn = ctk.CTkButton(
            input_wrap,
            text="↑",
            width=34,
            height=34,
            corner_radius=17,
            fg_color=TEXT,
            hover_color="#d1d5db",
            text_color=BG,
            font=("Segoe UI", 16, "bold"),
            command=self._on_send,
        )
        self.send_btn.pack(side="right", padx=(2, 6))
 
        # --- Collapsed mini-orb container
        self.mini_container = ctk.CTkFrame(
            self, fg_color=BG, corner_radius=38, border_width=1, border_color=BORDER
        )
        self.mini_canvas = tk.Canvas(
            self.mini_container, width=74, height=74, bg=BG, highlightthickness=0, cursor="hand2"
        )
        self.mini_canvas.pack(expand=True)
        self.mini_canvas.bind("<Button-1>", lambda _e: self._toggle_collapse())
 
    def _check_setup(self):
        problem = config.provider_problem()
        if problem:
            self._add_bubble("bot", f"Setup issue: {problem}")
            self._set_state("idle", "Check .env setup")
        else:
            self._add_bubble("bot", "Hey! Tap the orb or type below — I'm ready.")
 
    # ------------------------------------------------------------ Orb Animation
    def _animate_orb(self):
        self._phase += 0.12
        if self._hotkey.is_set():
            self._hotkey.clear()
            self._toggle_mic()
        if self._recording:  # auto-stop: 1.5s of quiet after speech, or 15s total
            now = time.time()
            if (self._heard and now - self._last_voice > 1.5) or now - self._rec_start > 15:
                self._stop_recording()
        colors = {
            "idle": ("#1d4ed8", "#3b82f6", "#93c5fd"),
            "listening": ("#991b1b", "#ef4444", "#fca5a5"),
            "thinking": ("#1e40af", "#60a5fa", "#dbeafe"),
            "speaking": ("#6b21a8", "#a855f7", "#e9d5ff"),
        }
        outer_c, mid_c, core_c = colors[self._state]
 
        if self._state == "listening":
            pulse = min(14.0, self._mic_level * 90.0) + math.sin(self._phase * 1.8) * 2.5
        elif self._state == "thinking":
            pulse = math.sin(self._phase * 2.4) * 6.0
        elif self._state == "speaking":
            pulse = math.sin(self._phase * 2.0) * 5.0
        else:
            pulse = math.sin(self._phase * 0.7) * 2.5
 
        if not self._collapsed:
            self._draw_orb(self.orb_canvas, 80, 80, 48 + pulse, outer_c, mid_c, core_c)
        else:
            self._draw_orb(self.mini_canvas, 37, 37, 18 + pulse * 0.5, outer_c, mid_c, core_c)
 
        self.after(33, self._animate_orb)
 
    @staticmethod
    def _draw_orb(canvas: tk.Canvas, cx: int, cy: int, r: float, outer_c: str, mid_c: str, core_c: str):
        canvas.delete("all")
        r = max(14, min(64, r))
        canvas.create_oval(cx - r * 1.22, cy - r * 1.22, cx + r * 1.22, cy + r * 1.22, fill=outer_c, outline="")
        canvas.create_oval(cx - r * 0.92, cy - r * 0.92, cx + r * 0.92, cy + r * 0.92, fill=mid_c, outline="")
        canvas.create_oval(cx - r * 0.55, cy - r * 0.55, cx + r * 0.55, cy + r * 0.55, fill=core_c, outline="")
 
    # ------------------------------------------------------------ Chat Bubbles
    def _set_state(self, state: str, subtitle: str):
        def apply():
            self._state = state
            self.status_label.configure(text=subtitle)
 
        self.after(0, apply)
 
    def _add_bubble(self, role: str, text: str, actions_summary: str = ""):
        def append():
            row = ctk.CTkFrame(self.chat_scroll, fg_color="transparent")
            row.pack(fill="x", pady=4, padx=4)
 
            if role == "user":
                bubble = ctk.CTkFrame(row, fg_color=USER_BUBBLE, corner_radius=16)
                bubble.pack(side="right", padx=(44, 2))
                ctk.CTkLabel(
                    bubble,
                    text=text,
                    text_color=TEXT,
                    font=("Segoe UI", 13),
                    wraplength=260,
                    justify="left",
                ).pack(padx=12, pady=8)
            else:
                bubble = ctk.CTkFrame(
                    row, fg_color=BOT_BUBBLE, corner_radius=16, border_width=1, border_color=BORDER
                )
                bubble.pack(side="left", padx=(2, 36))
                ctk.CTkLabel(
                    bubble,
                    text=text,
                    text_color=TEXT,
                    font=("Segoe UI", 13),
                    wraplength=265,
                    justify="left",
                ).pack(padx=12, pady=(8, 4 if actions_summary else 8), anchor="w")
 
                if actions_summary:
                    ctk.CTkLabel(
                        bubble,
                        text=f"⚡ {actions_summary}",
                        text_color="#93c5fd",
                        font=("Segoe UI", 11),
                        wraplength=255,
                        justify="left",
                    ).pack(padx=12, pady=(0, 8), anchor="w")
 
            self.chat_scroll.update_idletasks()
            self.chat_scroll._parent_canvas.yview_moveto(1.0)
 
        self.after(0, append)
 
    def _toggle_voice(self):
        self._voice_on = not self._voice_on
        self.mute_btn.configure(text="🔊" if self._voice_on else "🔇")
 
    # ------------------------------------------------------------- Voice I/O
    def _toggle_mic(self):
        if self._busy and not self._recording:
            return
        if not self._recording:
            self._start_recording()
        else:
            self._stop_recording()
 
    def _start_recording(self):
        speaker.stop()  # don't record our own voice
        self._frames = []
        self._mic_level = 0.0
        self._heard = False
        self._rec_start = self._last_voice = time.time()
 
        def callback(indata, frame_count, time_info, status):
            self._frames.append(indata.copy())
            self._mic_level = float(np.sqrt(np.mean(indata ** 2)))
            if self._mic_level >= 0.012:
                self._heard, self._last_voice = True, time.time()
 
        try:
            self._stream = sd.InputStream(
                samplerate=config.SAMPLE_RATE, channels=1, dtype="float32", callback=callback
            )
            self._stream.start()
        except Exception as e:
            self._add_bubble("bot", f"Mic error: {e}")
            return
 
        self._recording = True
        self.mic_btn.configure(text="⏹", fg_color=RED, hover_color="#dc2626")
        self._set_state("listening", "Listening... tap orb to stop")
 
    def _stop_recording(self):
        self._recording = False
        self._mic_level = 0.0
        self.mic_btn.configure(text="🎙", fg_color="transparent", hover_color="#2d2d3a")
 
        try:
            if self._stream:
                self._stream.stop()
                self._stream.close()
                self._stream = None
        except Exception:
            pass
 
        audio = (
            np.concatenate(self._frames).flatten()
            if self._frames
            else np.zeros(0, dtype="float32")
        )
        threading.Thread(target=self._transcribe_and_run, args=(audio,), daemon=True).start()
 
    def _transcribe_and_run(self, audio: np.ndarray):
        self._busy = True
        self._set_state("thinking", "Transcribing...")
        try:
            text = listener.transcribe(audio)
        except Exception as e:
            self._add_bubble("bot", f"Couldn't transcribe: {e}")
            self._finish_turn()
            return
 
        if not text:
            self._add_bubble("bot", "Didn't catch that — try speaking a bit closer to the mic.")
            self._finish_turn()
            return
 
        self._execute_command(text)
 
    # -------------------------------------------------------- Command Runner
    def _on_send(self):
        cmd = self.entry.get().strip()
        if not cmd or self._busy or self._recording:
            return
        self.entry.delete(0, "end")
        self._busy = True
        threading.Thread(target=self._execute_command, args=(cmd,), daemon=True).start()
 
    def _say(self, text: str, actions_summary: str = ""):
        if not text:
            return
        self._add_bubble("bot", text, actions_summary=actions_summary)
        if self._voice_on:
            self._set_state("speaking", "Speaking...")
            speaker.speak(text)
 
    def _confirm(self, reason: str) -> bool:
        """Inline Allow / Cancel card inside the chat stream."""
        done = threading.Event()
        result = {"ok": False}
 
        choose = {}
 
        def render_card():
            card = ctk.CTkFrame(
                self.chat_scroll,
                fg_color="#271c1f",
                corner_radius=14,
                border_width=1,
                border_color="#7f1d1d",
            )
            card.pack(fill="x", padx=8, pady=6)
 
            ctk.CTkLabel(
                card,
                text=f"⚠ {reason}",
                text_color="#fecaca",
                font=("Segoe UI", 12),
                wraplength=300,
                justify="left",
            ).pack(padx=12, pady=(10, 6), anchor="w")
 
            btns = ctk.CTkFrame(card, fg_color="transparent")
            btns.pack(fill="x", padx=12, pady=(0, 10))
 
            def decide(ok: bool):
                result["ok"] = ok
                card.destroy()
                done.set()
 
            choose["fn"] = decide
 
            ctk.CTkButton(
                btns, text="Allow", height=28, width=80, fg_color=RED, hover_color="#b91c1c",
                command=lambda: decide(True),
            ).pack(side="left", padx=(0, 6))
 
            ctk.CTkButton(
                btns, text="Cancel", height=28, width=80, fg_color=SURFACE, hover_color="#323240",
                command=lambda: decide(False),
            ).pack(side="left")
 
            self.chat_scroll.update_idletasks()
            self.chat_scroll._parent_canvas.yview_moveto(1.0)
 
        was_hidden = self._hidden
        target = ctypes.windll.user32.GetForegroundWindow() if was_hidden else None
        if was_hidden:
            self.after(0, self.deiconify)  # the card must be visible to be answered
        self.after(0, render_card)
        def answer(ok):
            if not done.is_set():
                choose["fn"](ok)
 
        def listen_for_answer():
            speaker.speak(reason + " Say yes or no.")
            speaker.wait()
            if done.is_set():
                return
            try:
                heard = listener.transcribe(listener.record_until_silence(max_secs=6))
            except Exception as e:
                print(f"  voice confirm failed: {e}")
                return
            word = heard.lower().strip(" .,!?")
            if word in {"yes", "allow", "yes please"}:
                self.after(0, answer, True)
            elif word in {"no", "cancel", "stop"}:
                self.after(0, answer, False)
 
        if self._voice_on:
            threading.Thread(target=listen_for_answer, daemon=True).start()
        done.wait()
        if was_hidden:  # hide again and give focus back to the window being controlled
            self.after(0, self.withdraw)
            threading.Event().wait(0.35)
            ctypes.windll.user32.SetForegroundWindow(target)
            threading.Event().wait(0.2)
        return result["ok"]
 
    def _execute_command(self, command: str):
        self._add_bubble("user", command)
        if command.lower().strip(" .!") in {"exit", "quit", "goodbye", "stop voxpilot"}:
            self._say("Goodbye.")
            self.after(0, self.destroy)
            return
 
        self._set_state("thinking", "Thinking...")
        if rules.match_local(command) is None:  # anything non-trivial: agent loop
            self._run_agent(command)
            return
 
        plan = brain.plan(command)
        actions = plan.get("actions", [])
        summary = " → ".join(a.get("type", "?") for a in actions)
 
        if plan.get("say"):
            self._say(plan["say"], actions_summary=summary)
        elif actions:
            self._add_bubble("bot", "On it.", actions_summary=summary)
 
        if actions:
            self._set_state("thinking", f"Running {actions[0].get('type', 'action')}...")
            self._hidden = any(isinstance(a, dict) and a.get("type") in FOCUS_SENSITIVE for a in actions)
            if self._hidden:
                self.after(0, self.withdraw)
                threading.Event().wait(0.35)
 
            try:
                outcome = dispatcher.run(plan, self._confirm, lambda txt: self._say(txt))
            except pyautogui.FailSafeException:
                outcome = "emergency stop"
                self._say("Emergency stop.")
            finally:
                if self._hidden:
                    self._hidden = False
                    self.after(0, self.deiconify)
            brain.record(command, plan, outcome)
        else:
            brain.record(command, plan, "no actions")
 
        self._finish_turn()
 
    def _run_agent(self, command: str):
        self._hidden = True  # keep the widget out of screenshots and keyboard focus
        self.after(0, self.withdraw)
        threading.Event().wait(0.35)
        steps, outcome = [], "error"
        stop, box = threading.Event(), {}
        self.after(0, lambda: box.update(panel=TaskPanel(self, command, stop.set)))
 
        def on_step(n, action, state):
            detail = next((str(v) for k, v in action.items() if k != "type"), "")
            text = f"{action['type'].replace('_', ' ')} {detail}"[:60]
            self.after(0, lambda: box["panel"].set_step(n, text, state))
 
        try:
            steps, outcome = agent.run(command, self._confirm, self._say,
                                       on_step=on_step, stopped=stop.is_set)
        except pyautogui.FailSafeException:
            outcome = "emergency stop"
            self._say("Emergency stop.")
        except Exception as e:
            self._say(f"Task failed: {e}")
        finally:
            self._hidden = False
            self.after(3000, lambda: box["panel"].destroy())
            self.after(0, self.deiconify)
            brain.record(command, {"actions": steps}, outcome)
            self._finish_turn()
 
    def _finish_turn(self):
        self._busy = False
        self._set_state("idle", "Tap orb to speak")
 
 
if __name__ == "__main__":
    app = VoxPilotSideWidget()
    app.mainloop()
