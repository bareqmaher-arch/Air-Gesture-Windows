#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Gestures Air - Hand Gesture Controller for Instagram/TikTok Reels
  1 finger  -> scroll UP   (next reel)
  2 fingers -> scroll DOWN (prev reel)
"""

import cv2
import mediapipe as mp
import numpy as np
import pyautogui
import tkinter as tk
from PIL import Image, ImageTk
import threading
import time
import ctypes
import webbrowser

pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0

GWL_EXSTYLE      = -20
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOOLWINDOW = 0x00000080


def _set_no_activate(hwnd: int) -> None:
    style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
    style |= WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW
    ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)


# ── Finger-pose landmark pairs (tip_id, pip_id) for index→pinky ──────────────
_FINGER_PAIRS = [(8, 6), (12, 10), (16, 14), (20, 18)]


def count_extended_fingers(lm) -> int:
    """Count fingers that are clearly extended (tip above pip in image coords)."""
    return sum(1 for tip, pip in _FINGER_PAIRS
               if lm.landmark[tip].y < lm.landmark[pip].y - 0.02)


class GesturesAir:
    # ── Tuning ────────────────────────────────────────────────────────────────
    STABLE_NEEDED   = 8     # consecutive frames with same count before firing
    COOLDOWN        = 0.9   # seconds before same gesture can fire again

    def __init__(self) -> None:
        self.mp_hands       = mp.solutions.hands
        self.mp_draw        = mp.solutions.drawing_utils
        self.mp_draw_styles = mp.solutions.drawing_styles
        self.hands = self.mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=1,
            min_detection_confidence=0.75,
            min_tracking_confidence=0.75,
            model_complexity=1,
        )

        # ── Gesture state machine ─────────────────────────────────────────
        # States: "IDLE"  -> no valid pose held
        #         "COUNT" -> valid pose held, accumulating stable frames
        #         "DONE"  -> gesture fired, waiting for hand to reset
        self.g_state        = "IDLE"
        self.g_stable_val   = 0      # which count (1 or 2) we're counting
        self.g_stable_n     = 0      # how many consecutive frames so far
        self.last_fire_t    = 0.0

        # Flash feedback
        self.flash_label     = None   # "UP" | "DOWN"
        self.flash_end       = 0.0

        # Camera / UI shared state
        self.cap           = None
        self.frame_w       = 640
        self.frame_h       = 480
        self.running       = False
        self.current_frame = None
        self.frame_lock    = threading.Lock()

        self._setup_ui()

    # ── UI ────────────────────────────────────────────────────────────────────
    def _setup_ui(self) -> None:
        self.root = tk.Tk()
        self.root.title("Gestures Air")
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", 0.93)
        self.root.resizable(False, False)

        WIN_W, WIN_H = 360, 355
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        self.root.geometry(f"{WIN_W}x{WIN_H}+{sw - WIN_W - 20}+{sh - WIN_H - 60}")
        self.root.configure(bg="#0d0d0d")

        # Title bar
        tbar = tk.Frame(self.root, bg="#16213e", height=36)
        tbar.pack(fill="x")
        tbar.pack_propagate(False)

        tk.Label(tbar, text="✋  Gestures Air",
                 fg="#00d4ff", bg="#16213e",
                 font=("Segoe UI", 11, "bold")).pack(side="left", padx=12, pady=6)

        x_btn = tk.Label(tbar, text="  ✕  ", fg="#ff5555", bg="#16213e",
                         font=("Segoe UI", 11, "bold"), cursor="hand2")
        x_btn.pack(side="right", padx=6, pady=6)
        x_btn.bind("<Button-1>", lambda _: self.quit())
        x_btn.bind("<Enter>",    lambda _: x_btn.config(bg="#3a1a1a"))
        x_btn.bind("<Leave>",    lambda _: x_btn.config(bg="#16213e"))

        # Camera canvas
        self.canvas = tk.Canvas(self.root, width=320, height=200,
                                bg="#111111", highlightthickness=1,
                                highlightbackground="#2a2a2a")
        self.canvas.pack(padx=20, pady=(10, 4))

        # Progress bar canvas (shows hold-progress before firing)
        self.prog_canvas = tk.Canvas(self.root, width=320, height=14,
                                     bg="#1a1a1a", highlightthickness=0)
        self.prog_canvas.pack(padx=20, pady=(0, 4))

        # Status row
        srow = tk.Frame(self.root, bg="#0d0d0d", height=30)
        srow.pack(fill="x", padx=20)
        srow.pack_propagate(False)

        self.lbl_status = tk.Label(srow, text="● Initializing...",
                                   fg="#666666", bg="#0d0d0d",
                                   font=("Segoe UI", 9))
        self.lbl_status.pack(side="left", pady=4)

        self.lbl_gesture = tk.Label(srow, text="",
                                    fg="#00ff88", bg="#0d0d0d",
                                    font=("Segoe UI", 14, "bold"))
        self.lbl_gesture.pack(side="right", pady=2)

        # Hint row
        hrow = tk.Frame(self.root, bg="#0d0d0d", height=28)
        hrow.pack(fill="x", padx=20)
        hrow.pack_propagate(False)
        tk.Label(hrow,
                 text="1 finger = next reel ▲     2 fingers = prev reel ▼",
                 fg="#444455", bg="#0d0d0d",
                 font=("Segoe UI", 8)).pack(pady=4)

        # Copyright footer
        frow = tk.Frame(self.root, bg="#0a0a0a", height=24)
        frow.pack(fill="x", side="bottom")
        frow.pack_propagate(False)

        lbl_copy = tk.Label(frow,
                            text="© Bareq Maher  |  github.com/bareqmaher-arch",
                            fg="#334455", bg="#0a0a0a",
                            font=("Segoe UI", 7), cursor="hand2")
        lbl_copy.pack(pady=5)
        lbl_copy.bind("<Button-1>",
                      lambda _: webbrowser.open("https://github.com/bareqmaher-arch"))
        lbl_copy.bind("<Enter>", lambda _: lbl_copy.config(fg="#00aaff"))
        lbl_copy.bind("<Leave>", lambda _: lbl_copy.config(fg="#334455"))

        self.root.protocol("WM_DELETE_WINDOW", self.quit)
        self.root.after(200, self._patch_hwnd)

    def _patch_hwnd(self) -> None:
        try:
            hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()
            _set_no_activate(hwnd)
        except Exception:
            pass

    # ── Camera thread ─────────────────────────────────────────────────────────
    def start_camera(self) -> None:
        self.running = True
        threading.Thread(target=self._camera_loop, daemon=True).start()
        self._update_ui()

    def _camera_loop(self) -> None:
        self.cap = cv2.VideoCapture(0)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH,  640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        self.cap.set(cv2.CAP_PROP_FPS,          30)
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE,   1)

        if not self.cap.isOpened():
            self._set_status("● Camera not found", "#ff4444")
            return

        self.frame_w = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self.frame_h = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        self._set_status("● Ready – show 1 or 2 fingers", "#00d4ff")

        while self.running:
            ret, frame = self.cap.read()
            if not ret:
                continue

            frame     = cv2.flip(frame, 1)
            rgb       = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results   = self.hands.process(rgb)
            now       = time.time()

            if results.multi_hand_landmarks:
                lm = results.multi_hand_landmarks[0]

                # Draw skeleton
                self.mp_draw.draw_landmarks(
                    frame, lm, self.mp_hands.HAND_CONNECTIONS,
                    self.mp_draw_styles.get_default_hand_landmarks_style(),
                    self.mp_draw_styles.get_default_hand_connections_style(),
                )

                count   = count_extended_fingers(lm)
                gesture = self._update_state(count, now)

                if gesture:
                    self._fire(gesture, now)

                # Draw per-finger colour feedback on frame
                self._draw_finger_indicators(frame, lm, count)

                # Status text
                finger_str = "☞" * count if count else ""
                self._set_status(
                    f"● {count} finger{'s' if count != 1 else ''}  {finger_str}",
                    "#00ff88" if count in (1, 2) else "#00d4ff"
                )
            else:
                self._reset_state()
                self._set_status("● Waiting for hand...", "#00d4ff")

            # Flash overlay on frame
            if self.flash_label and now < self.flash_end:
                txt   = "1 finger ↑ NEXT" if self.flash_label == "UP" else "2 fingers ↓ PREV"
                col   = (0, 255, 136) if self.flash_label == "UP" else (80, 120, 255)
                cv2.putText(frame, txt, (14, 52),
                            cv2.FONT_HERSHEY_SIMPLEX, 1.0, col, 3, cv2.LINE_AA)
            elif now >= self.flash_end:
                self.flash_label = None

            disp = cv2.resize(frame, (320, 200))
            disp = cv2.cvtColor(disp, cv2.COLOR_BGR2RGB)
            with self.frame_lock:
                self.current_frame = disp

        if self.cap:
            self.cap.release()

    # ── Gesture state machine ─────────────────────────────────────────────────
    def _update_state(self, count: int, now: float):
        """
        Returns "UP", "DOWN", or None.
        Fires only after STABLE_NEEDED consecutive frames with same count (1 or 2).
        After firing, waits until count leaves {1,2} before accepting again.
        """
        if count not in (1, 2):
            self._reset_state()
            return None

        if self.g_state == "DONE":
            # Waiting for hand to show a neutral pose
            return None

        if count != self.g_stable_val:
            # New pose started
            self.g_stable_val = count
            self.g_stable_n   = 1
            self.g_state      = "COUNT"
            return None

        # Same pose continuing
        self.g_stable_n += 1

        if (self.g_state == "COUNT"
                and self.g_stable_n >= self.STABLE_NEEDED
                and now - self.last_fire_t >= self.COOLDOWN):
            self.g_state = "DONE"
            return "UP" if count == 1 else "DOWN"

        return None

    def _reset_state(self) -> None:
        self.g_state      = "IDLE"
        self.g_stable_val = 0
        self.g_stable_n   = 0

    # ── Action ────────────────────────────────────────────────────────────────
    def _fire(self, gesture: str, now: float) -> None:
        self.last_fire_t = now
        self.flash_label = gesture
        self.flash_end   = now + 1.2

        if gesture == "UP":
            pyautogui.scroll(-8)   # next reel
        else:
            pyautogui.scroll(8)    # prev reel

    # ── Visual helpers ────────────────────────────────────────────────────────
    def _draw_finger_indicators(self, frame, lm, count: int) -> None:
        """Highlight each fingertip: green if extended, red if folded."""
        tip_ids = [8, 12, 16, 20]
        pip_ids = [6, 10, 14, 18]
        for tip_id, pip_id in zip(tip_ids, pip_ids):
            tip = lm.landmark[tip_id]
            pip = lm.landmark[pip_id]
            tx  = int(tip.x * self.frame_w)
            ty  = int(tip.y * self.frame_h)
            extended = tip.y < pip.y - 0.02
            color = (0, 255, 136) if extended else (60, 60, 200)
            cv2.circle(frame, (tx, ty), 10, color, -1)
            cv2.circle(frame, (tx, ty), 13, (255, 255, 255), 1)

    def _draw_progress_bar(self, progress: float, count: int) -> None:
        """Fill the thin bar below the camera to show hold progress."""
        self.prog_canvas.delete("all")
        if progress <= 0:
            return
        bar_w  = int(320 * min(progress, 1.0))
        color  = "#00ff88" if count == 1 else "#7788ff"
        self.prog_canvas.create_rectangle(0, 0, bar_w, 14, fill=color, outline="")

    # ── UI refresh (main thread) ──────────────────────────────────────────────
    def _update_ui(self) -> None:
        if not self.running:
            return

        with self.frame_lock:
            frame = self.current_frame

        if frame is not None:
            try:
                img   = Image.fromarray(frame)
                photo = ImageTk.PhotoImage(img)
                self.canvas.create_image(0, 0, anchor="nw", image=photo)
                self.canvas.image = photo
            except Exception:
                pass

        # Progress bar
        if self.g_state == "COUNT" and self.g_stable_val in (1, 2):
            prog = self.g_stable_n / self.STABLE_NEEDED
            self._draw_progress_bar(prog, self.g_stable_val)
        elif self.g_state == "DONE":
            self._draw_progress_bar(1.0, self.g_stable_val)
        else:
            self._draw_progress_bar(0, 0)

        # Gesture label
        if self.flash_label:
            if self.flash_label == "UP":
                self.lbl_gesture.config(text="▲ NEXT", fg="#00ff88")
            else:
                self.lbl_gesture.config(text="▼ PREV", fg="#7788ff")
        else:
            self.lbl_gesture.config(text="")

        self.root.after(33, self._update_ui)

    def _set_status(self, text: str, color: str) -> None:
        self.root.after(0, lambda: self.lbl_status.config(text=text, fg=color))

    # ── Lifecycle ─────────────────────────────────────────────────────────────
    def quit(self) -> None:
        self.running = False
        time.sleep(0.15)
        if self.cap:
            self.cap.release()
        try:
            self.root.destroy()
        except Exception:
            pass

    def run(self) -> None:
        self.start_camera()
        self.root.mainloop()


if __name__ == "__main__":
    GesturesAir().run()
