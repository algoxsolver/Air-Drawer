# 🎨 Pro Air Drawing Studio v4.0

A gesture-controlled drawing application powered by **MediaPipe Hand Tracking** — draw in the air using just your hand.

---

## ✋ Gesture Controls

| Gesture | Action |
|---|---|
| ☝️ Index finger only | Freehand draw / active tool |
| ✌️ Index + Middle | Selection / toolbar mode |
| 👍 Thumb up | Save PNG |
| 🤘 Index + Pinky | Toggle Eraser |
| ✊ Fist | Pause |
| 🖐 All 5 fingers | Show/hide gesture cheat-sheet |
| 3 fingers | Clear canvas |
| 4 fingers | Drag-shape (uses current shape tool) |
| OK sign (thumb + middle) | Toggle Rainbow mode |
| Pinch (thumb + index) | Resize brush live |
| Double-pinch fast | Undo |
| Wrist flick right | Next color |
| Wrist flick left | Previous color |

---

## 🛠️ Tools

`FREE` · `LINE` · `RECT` · `CIRCLE` · `TRIANGLE` · `STAR` · `POLYGON` · `SPRAY` · `GLITTER` · `NEON` · `GRADIENT` · `FILL`

---

## ✨ Effects

- 🌈 Rainbow mode
- 💡 Neon Glow
- 🪞 Mirror / Symmetry
- 🌀 Motion-blur Trail
- 🌙 Dark / Light canvas toggle
- 🎭 Opacity blend
- 🖼️ Stamp gallery

---

## ⌨️ Keyboard Shortcuts

| Key | Action |
|---|---|
| `U` / `Y` | Undo / Redo |
| `+` / `-` | Brush size |
| `Q` / `ESC` | Quit |
| `S` | Save |
| `C` | Clear canvas |
| `E` | Eraser |
| `N` | Toggle Rainbow |
| `D` | Dark / Light mode |
| `M` | Mirror |
| `G` | Glitter |
| `X` | Neon |
| `Z` | Motion-blur |
| `TAB` | Cycle tool |
| `H` | Help HUD |
| `R` / `B` / `K` / `O` | Colors (Red / Blue / Black / Orange) |
| `0`–`9` | Quick color palette |

---

## 🚀 Getting Started

1. **Install dependencies**
   ```bash
   pip install mediapipe opencv-python numpy
   ```

2. **Run the app**
   ```bash
   python air_drawing_studio.py
   ```

3. **Allow camera access** when prompted, then start drawing with your hand!

---

## 📋 Requirements

- Python 3.8+
- Webcam
- `mediapipe`
- `opencv-python`
- `numpy`

---

## 📄 License

MIT License — free to use and modify.
