# ✋ Gestures Air

**Gestures Air** is a Windows desktop app that lets you control **Instagram Reels, TikTok, and YouTube Shorts** using hand gestures in front of your webcam — no mouse, no keyboard needed.

---

## How it works

It uses your webcam to detect your hand in real time via **MediaPipe AI**, reads how many fingers you're holding up, and converts that into scroll commands instantly.

| Gesture | Action |
|--------|--------|
| ☝️ 1 finger | Next Reel (scroll down) |
| ✌️ 2 fingers | Previous Reel (scroll up) |

---

## Features

- Transparent always-on-top overlay — stays visible while you browse
- AI-powered hand detection with high accuracy
- No movement required — just hold your fingers up
- Visual progress bar shows when a gesture is about to fire
- Instant flash feedback on screen when a gesture triggers
- Lightweight — runs quietly in the corner of your screen
- No installation needed (portable EXE available)

---

## Getting Started

### Requirements
- Windows 10 / 11
- Python 3.9+
- Webcam

### Installation

```bash
# 1. Clone the repository
git clone https://github.com/bareqmaher-arch/Air-Gesture-Windows.git
cd Air-Gesture-Windows

# 2. Install dependencies
install.bat

# 3. Run the app
run.bat
```

### Build EXE (optional)

```bash
build_exe.bat
```

The EXE will be generated in the `dist\` folder.

---

## Built With

- [MediaPipe](https://mediapipe.dev/) — Hand landmark detection
- [OpenCV](https://opencv.org/) — Webcam capture
- [PyAutoGUI](https://pyautogui.readthedocs.io/) — Scroll automation
- [Tkinter](https://docs.python.org/3/library/tkinter.html) — UI overlay

---

## Author

**Bareq Maher** — [github.com/bareqmaher-arch](https://github.com/bareqmaher-arch)
