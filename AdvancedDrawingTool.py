"""
╔══════════════════════════════════════════════════════════════════════════════╗
║        🎨 PRO AIR DRAWING STUDIO  v4.0  — MediaPipe Hand Tracking           ║
╠══════════════════════════════════════════════════════════════════════════════╣
║  ── GESTURES ─────────────────────────────────────────────────────────────  ║
║  ☝  Index only          → Freehand draw / active tool                       ║
║  ✌  Index + Middle      → Selection / toolbar mode                          ║
║  👍  Thumb up            → Save PNG                                          ║
║  🤘  Index + Pinky       → Toggle Eraser                                     ║
║  ✊  Fist                → Pause                                             ║
║  🖐  All 5 fingers       → Show/hide gesture cheat-sheet                     ║
║  3 fingers              → Clear canvas                                       ║
║  4 fingers              → Drag-shape (uses current shape tool)               ║
║  OK sign (thumb+middle) → Toggle Rainbow mode                                ║
║  Pinch (thumb+index)    → Resize brush live                                  ║
║  Double-pinch fast      → Undo                                               ║
║  Wrist flick right      → Next color                                         ║
║  Wrist flick left       → Prev color                                         ║
╠══════════════════════════════════════════════════════════════════════════════╣
║  ── TOOLS ────────────────────────────────────────────────────────────────  ║
║  FREE · LINE · RECT · CIRCLE · TRIANGLE · STAR · POLYGON · SPRAY           ║
║  GLITTER · NEON · GRADIENT · FILL                                           ║
╠══════════════════════════════════════════════════════════════════════════════╣
║  ── EFFECTS ──────────────────────────────────────────────────────────────  ║
║  Rainbow · Neon Glow · Mirror/Symmetry · Motion-blur Trail                  ║
║  Dark/Light canvas · Opacity blend · Stamp gallery                          ║
╠══════════════════════════════════════════════════════════════════════════════╣
║  ── KEYBOARD ─────────────────────────────────────────────────────────────  ║
║  U/Y  Undo/Redo    +/-  Brush size   Q/ESC  Quit    S  Save                 ║
║  C    Clear        E    Eraser       N  Rainbow     D  Dark/Light           ║
║  M    Mirror       G    Glitter      X  Neon        Z  Motion-blur          ║
║  TAB  Cycle tool   H    Help HUD     R/B/K/O  Colors  0-9  Quick colors     ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""

import cv2
import mediapipe as mp
import numpy as np
import time, os, random, math
from datetime import datetime
from collections import deque

# ══════════════════════════════════════════════════════════════════
#  MEDIAPIPE
# ══════════════════════════════════════════════════════════════════
mp_hands  = mp.solutions.hands
hands_det = mp_hands.Hands(max_num_hands=1,
                            min_detection_confidence=0.75,
                            min_tracking_confidence=0.75)
mp_draw   = mp.solutions.drawing_utils
mp_styles = mp.solutions.drawing_styles

# ══════════════════════════════════════════════════════════════════
#  CAMERA
# ══════════════════════════════════════════════════════════════════
cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
WIDTH  = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))  or 1280
HEIGHT = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) or 720

# ══════════════════════════════════════════════════════════════════
#  PALETTE  (BGR)
# ══════════════════════════════════════════════════════════════════
PALETTE = [
    ("RED",    (0,   0,   255)),
    ("GREEN",  (0,   180,   0)),
    ("BLUE",   (255,   0,   0)),
    ("ORANGE", (0,  140, 255)),
    ("PURPLE", (200,  0,  200)),
    ("YELLOW", (0,  220, 220)),
    ("CYAN",   (220, 200,   0)),
    ("PINK",   (180,  50, 255)),
    ("WHITE",  (255, 255, 255)),
    ("BLACK",  (0,    0,   0)),
]
PAL_IDX   = 0   # active palette index
draw_color = PALETTE[PAL_IDX][1]

# ══════════════════════════════════════════════════════════════════
#  TOOLBAR  — 3 rows × 60 px
#    Row 0  (y  0-59)  : colours
#    Row 1  (y 60-119) : basic tools
#    Row 2  (y120-179) : fx tools + actions
# ══════════════════════════════════════════════════════════════════
TOOLBAR_H = 180

def _slots(items, y0, y1):
    n  = len(items)
    sw = WIDTH // n
    return [{"label": lbl, "meta": m, "x1": i*sw, "x2": (i+1)*sw, "y0": y0, "y1": y1}
            for i, (lbl, m) in enumerate(items)]

COLOR_SLOTS = _slots([(n, c) for n, c in PALETTE], 0, 60)
TOOL_SLOTS  = _slots([
    ("FREE",""),("LINE",""),("RECT",""),("CIRCLE",""),
    ("TRIANGLE",""),("STAR",""),("POLYGON",""),("SPRAY","")
], 60, 120)
FX_SLOTS    = _slots([
    ("GLITTER",""),("NEON",""),("GRADIENT",""),("FILL",""),
    ("MIRROR",""),("DARK",""),("CLEAR",""),("SAVE","")
], 120, 180)

ALL_SLOTS   = COLOR_SLOTS + TOOL_SLOTS + FX_SLOTS
SHAPE_TOOLS = ["FREE","LINE","RECT","CIRCLE","TRIANGLE","STAR","POLYGON","SPRAY",
               "GLITTER","NEON","GRADIENT"]

# ══════════════════════════════════════════════════════════════════
#  CANVAS
# ══════════════════════════════════════════════════════════════════
BG_LIGHT = 255
BG_DARK  = 20
dark_mode = False
canvas    = np.ones((HEIGHT, WIDTH, 3), dtype=np.uint8) * BG_LIGHT

# ══════════════════════════════════════════════════════════════════
#  STATE
# ══════════════════════════════════════════════════════════════════
brush_size     = 8
eraser_size    = 55
opacity        = 1.0
xp, yp         = 0, 0
undo_stack     = []
redo_stack     = []
prev_time      = time.time()
paused         = False
eraser_mode    = False
rainbow_mode   = False
rainbow_hue    = 0
mirror_mode    = False
neon_mode      = False
motion_blur    = False
glitter_mode   = False
show_help      = False
gesture_label  = ""
feedback_msg   = ""
feedback_timer = 0
current_tool   = "FREE"
shape_start    = None
shape_dragging = False
shape_base     = None
gesture_cd     = {}
poly_points    = []     # for POLYGON tool
trail          = deque(maxlen=12)   # motion-blur trail
wrist_hist     = deque(maxlen=8)    # wrist x-history for flick
pinch_hist     = deque(maxlen=6)    # pinch distance history for double-pinch-undo
SAVES_DIR      = "air_drawings"
os.makedirs(SAVES_DIR, exist_ok=True)

# ══════════════════════════════════════════════════════════════════
#  HELPERS
# ══════════════════════════════════════════════════════════════════
def save_state():
    if len(undo_stack) > 30: undo_stack.pop(0)
    undo_stack.append(canvas.copy())
    redo_stack.clear()

def undo():
    if undo_stack:
        redo_stack.append(canvas.copy())
        canvas[:] = undo_stack.pop()
        show_fb("↩ Undo")

def redo():
    if redo_stack:
        undo_stack.append(canvas.copy())
        canvas[:] = redo_stack.pop()
        show_fb("↪ Redo")

def clear_canvas():
    save_state()
    bg = BG_DARK if dark_mode else BG_LIGHT
    canvas[:] = bg
    show_fb("Canvas Cleared ✓")

def save_canvas():
    ts   = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(SAVES_DIR, f"drawing_{ts}.png")
    cv2.imwrite(path, canvas)
    show_fb(f"Saved ✓  {os.path.basename(path)}")
    print(f"[SAVED] {path}")

def show_fb(msg, dur=1.8):
    global feedback_msg, feedback_timer
    feedback_msg   = msg
    feedback_timer = time.time() + dur

def dist(x1,y1,x2,y2):
    return math.hypot(x2-x1, y2-y1)

def is_up(lm, tip, pip):
    return lm[tip].y < lm[pip].y

def count_up(lm):
    return sum(is_up(lm,t,p) for t,p in [(8,6),(12,10),(16,14),(20,18)])

def cd_ok(label, sec=1.2):
    now = time.time()
    if now - gesture_cd.get(label, 0) > sec:
        gesture_cd[label] = now
        return True
    return False

def next_color(step=1):
    global PAL_IDX, draw_color, eraser_mode
    PAL_IDX    = (PAL_IDX + step) % len(PALETTE)
    draw_color = PALETTE[PAL_IDX][1]
    eraser_mode = False
    show_fb(f"Color: {PALETTE[PAL_IDX][0]}")

# ══════════════════════════════════════════════════════════════════
#  RAINBOW / NEON HUE
# ══════════════════════════════════════════════════════════════════
def get_rainbow():
    global rainbow_hue
    rainbow_hue = (rainbow_hue + 3) % 180
    hsv = np.uint8([[[rainbow_hue, 255, 255]]])
    bgr = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)[0][0]
    return (int(bgr[0]), int(bgr[1]), int(bgr[2]))

# ══════════════════════════════════════════════════════════════════
#  DRAW UTILS
# ══════════════════════════════════════════════════════════════════
def spray_paint(cx, cy, color, radius=30, density=40):
    for _ in range(density):
        a = random.uniform(0, 2*math.pi)
        r = random.gauss(0, radius/2)
        x = int(cx + r*math.cos(a))
        y = int(cy + r*math.sin(a))
        if TOOLBAR_H < y < HEIGHT and 0 < x < WIDTH:
            cv2.circle(canvas, (x,y), 1, color, -1)

def draw_triangle_pts(cx, cy, size):
    h   = int(size * math.sqrt(3) / 2)
    return np.array([
        [cx,          cy - 2*h//3],
        [cx - size//2, cy + h//3],
        [cx + size//2, cy + h//3],
    ], np.int32)

def draw_star_pts(cx, cy, r_outer, n=5):
    r_inner = r_outer * 0.4
    pts = []
    for i in range(2*n):
        angle = math.pi/n * i - math.pi/2
        r     = r_outer if i % 2 == 0 else r_inner
        pts.append([int(cx + r*math.cos(angle)), int(cy + r*math.sin(angle))])
    return np.array(pts, np.int32)

def glitter_draw(cx, cy, color, size=20, count=25):
    for _ in range(count):
        a  = random.uniform(0, 2*math.pi)
        r  = random.uniform(0, size)
        x  = int(cx + r*math.cos(a))
        y  = int(cy + r*math.sin(a))
        c2 = tuple(min(255, v + random.randint(60, 120)) for v in color)
        if TOOLBAR_H < y < HEIGHT and 0 < x < WIDTH:
            cv2.circle(canvas, (x,y), random.randint(1,3), c2, -1)

def neon_draw(img, x1, y1, x2, y2, color, thickness):
    """Glow effect: multiple blurred passes."""
    for t in [thickness*4, thickness*2, thickness]:
        alpha = 0.25 if t > thickness else 1.0
        tmp   = img.copy()
        cv2.line(tmp, (x1,y1), (x2,y2), color, t)
        cv2.addWeighted(tmp, alpha, img, 1-alpha, 0, img)

def gradient_line(x1, y1, x2, y2, c1, c2, thickness):
    steps = max(int(dist(x1,y1,x2,y2)), 1)
    for i in range(steps+1):
        t  = i / steps
        cx = int(x1 + t*(x2-x1))
        cy = int(y1 + t*(y2-y1))
        rc = (int(c1[0]+(c2[0]-c1[0])*t),
              int(c1[1]+(c2[1]-c1[1])*t),
              int(c1[2]+(c2[2]-c1[2])*t))
        if TOOLBAR_H < cy < HEIGHT:
            cv2.circle(canvas, (cx,cy), thickness//2, rc, -1)

def flood_fill(img, x, y, new_color):
    """Simple scanline flood fill."""
    old = tuple(int(v) for v in img[y,x])
    nc  = tuple(int(v) for v in new_color)
    if old == nc: return
    cv2.floodFill(img, None, (x, y), nc,
                  loDiff=(20,20,20), upDiff=(20,20,20),
                  flags=cv2.FLOODFILL_FIXED_RANGE)

def mirror_draw(func, *args, **kwargs):
    """Call draw func, then mirror horizontally."""
    func(*args, **kwargs)

def apply_mirror(x1, y1, x2=None, y2=None):
    """Return mirrored x coords."""
    mx1 = WIDTH - x1
    if x2 is None:
        return mx1
    mx2 = WIDTH - x2
    return mx1, mx2

def draw_motion_trail():
    if len(trail) < 2: return
    for i in range(1, len(trail)):
        alpha = i / len(trail)
        x1,y1,c1 = trail[i-1]
        x2,y2,c2 = trail[i]
        cv2.line(canvas, (x1,y1), (x2,y2), c2,
                 max(1, int(brush_size * alpha * 0.5)))

# ══════════════════════════════════════════════════════════════════
#  SHAPE PREVIEW & FINALISE
# ══════════════════════════════════════════════════════════════════
def _draw_shape(target, tool, x1, y1, x2, y2, color, thick):
    r = int(dist(x1,y1,x2,y2))
    if tool == "LINE":
        cv2.line(target, (x1,y1), (x2,y2), color, thick)
    elif tool == "RECT":
        cv2.rectangle(target, (x1,y1), (x2,y2), color, thick)
    elif tool == "CIRCLE":
        cv2.circle(target, (x1,y1), r, color, thick)
    elif tool == "TRIANGLE":
        pts = draw_triangle_pts(x1, y1, r*2)
        cv2.polylines(target, [pts], True, color, thick)
    elif tool == "STAR":
        pts = draw_star_pts(x1, y1, r)
        cv2.polylines(target, [pts], True, color, thick)

def preview_shape(base, tool, x1, y1, x2, y2, color, thick):
    tmp = base.copy()
    _draw_shape(tmp, tool, x1, y1, x2, y2, color, thick)
    if mirror_mode:
        mx1, mx2 = apply_mirror(x1, y1, x2, y2)
        _draw_shape(tmp, tool, mx1, y1, mx2, y2, color, thick)
    return tmp

def finalise_shape(tool, x1, y1, x2, y2, color, thick):
    _draw_shape(canvas, tool, x1, y1, x2, y2, color, thick)
    if mirror_mode:
        mx1, mx2 = apply_mirror(x1, y1, x2, y2)
        _draw_shape(canvas, tool, mx1, y1, mx2, y2, color, thick)

# ══════════════════════════════════════════════════════════════════
#  TOOLBAR DRAW
# ══════════════════════════════════════════════════════════════════
def draw_toolbar():
    global dark_mode, mirror_mode
    txt_dark  = (30, 30, 30)
    txt_light = (220, 220, 220)

    # Row 0: colours
    for s in COLOR_SLOTS:
        bg  = s["meta"]
        act = (not eraser_mode and draw_color == bg)
        bw  = 4 if act else 1
        cv2.rectangle(canvas, (s["x1"],s["y0"]), (s["x2"],s["y1"]), bg, -1)
        cv2.rectangle(canvas, (s["x1"],s["y0"]), (s["x2"],s["y1"]), (255,255,255), bw)
        tc  = txt_dark if sum(bg) > 400 else txt_light
        cv2.putText(canvas, s["label"][:4], (s["x1"]+3, s["y0"]+38),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, tc, 1)

    # Row 1: tools
    for s in TOOL_SLOTS:
        act = (current_tool == s["label"])
        bg  = (50, 60, 90) if act else (35, 40, 55)
        tc  = (0, 220, 255) if act else (180,180,180)
        cv2.rectangle(canvas, (s["x1"],s["y0"]), (s["x2"],s["y1"]), bg, -1)
        cv2.rectangle(canvas, (s["x1"],s["y0"]), (s["x2"],s["y1"]),
                      (0,200,255) if act else (90,90,90), 2)
        cv2.putText(canvas, s["label"][:6], (s["x1"]+3, s["y0"]+38),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, tc, 1)

    # Row 2: fx + actions
    FX_STATE = {
        "MIRROR": mirror_mode, "DARK": dark_mode,
        "GLITTER": glitter_mode, "NEON": neon_mode,
    }
    for s in FX_SLOTS:
        lbl = s["label"]
        act = FX_STATE.get(lbl, current_tool == lbl)
        bg  = (20,100,20) if act else (60,40,40)
        tc  = (0,255,120) if act else (180,180,180)
        if lbl in ("CLEAR","SAVE"):
            bg = (40,40,100) if lbl=="SAVE" else (100,30,30)
            tc = (200,200,255) if lbl=="SAVE" else (255,180,180)
        cv2.rectangle(canvas, (s["x1"],s["y0"]), (s["x2"],s["y1"]), bg, -1)
        cv2.rectangle(canvas, (s["x1"],s["y0"]), (s["x2"],s["y1"]), (90,90,90), 1)
        cv2.putText(canvas, lbl[:7], (s["x1"]+3, s["y0"]+38),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, tc, 1)

    # Separator lines
    cv2.line(canvas, (0,60),  (WIDTH,60),  (80,80,80), 1)
    cv2.line(canvas, (0,120), (WIDTH,120), (80,80,80), 1)
    cv2.line(canvas, (0,180), (WIDTH,180), (80,80,80), 2)

# overlay_camera removed — camera thumbnail now drawn on display copy only

# ══════════════════════════════════════════════════════════════════
#  HUD
# ══════════════════════════════════════════════════════════════════
def draw_hud_display(frame, fps):
    """Draw HUD onto frame (display copy), never onto canvas."""
    hx = 16
    hy = TOOLBAR_H + 26
    tc = (220,220,220) if dark_mode else (20,20,20)

    # Active colour swatch
    sw = (200,200,200) if eraser_mode else draw_color
    cv2.rectangle(frame, (hx, hy), (hx+52, hy+52), sw, -1)
    cv2.rectangle(frame, (hx, hy), (hx+52, hy+52), tc, 2)

    mode = "ERASE" if eraser_mode else current_tool
    flags = []
    if rainbow_mode:  flags.append("RAINBOW")
    if mirror_mode:   flags.append("MIRROR")
    if neon_mode:     flags.append("NEON")
    if glitter_mode:  flags.append("GLITTER")
    if motion_blur:   flags.append("BLUR")
    if dark_mode:     flags.append("DARK")
    if paused:        mode = "PAUSED"

    cv2.putText(frame, f"Tool: {mode}",   (hx+60, hy+18), cv2.FONT_HERSHEY_SIMPLEX, 0.6, tc, 2)
    cv2.putText(frame, f"Size: {brush_size if not eraser_mode else eraser_size}",
                (hx+60, hy+40), cv2.FONT_HERSHEY_SIMPLEX, 0.6, tc, 2)
    if flags:
        cv2.putText(frame, " ".join(flags), (hx, hy+68),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0,180,255), 1)

    cv2.putText(frame, f"FPS:{fps}", (WIDTH-120, TOOLBAR_H+22),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, tc, 2)
    cv2.putText(frame, f"U:{len(undo_stack)} R:{len(redo_stack)}",
                (WIDTH-200, TOOLBAR_H+46), cv2.FONT_HERSHEY_SIMPLEX, 0.45, tc, 1)

    if gesture_label:
        cv2.putText(frame, gesture_label, (16, HEIGHT-40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.85, (60,80,240), 2)

    if feedback_msg and time.time() < feedback_timer:
        tw2 = cv2.getTextSize(feedback_msg, cv2.FONT_HERSHEY_SIMPLEX, 1.0, 2)[0][0]
        fx  = (WIDTH - tw2) // 2
        cv2.putText(frame, feedback_msg, (fx, TOOLBAR_H+80),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0,200,80), 2)

# ══════════════════════════════════════════════════════════════════
#  HELP OVERLAY
# ══════════════════════════════════════════════════════════════════
HELP_LINES = [
    "GESTURE CHEAT-SHEET",
    "☝  Index       → Draw / active tool",
    "✌  2 fingers   → Select toolbar",
    "👍  Thumb up    → Save",
    "🤘  Index+Pinky → Eraser toggle",
    "✊  Fist        → Pause",
    "🖐  5 fingers   → Show/Hide help",
    "3 fingers      → Clear canvas",
    "4 fingers      → Shape drag",
    "OK sign        → Rainbow toggle",
    "Pinch          → Resize brush",
    "Double-pinch   → Undo",
    "Flick right    → Next color",
    "Flick left     → Prev color",
    "",
    "KEYBOARD",
    "U/Y Undo/Redo   +/- Brush  S Save",
    "C Clear  E Erase  N Rainbow  D Dark",
    "M Mirror  G Glitter  X Neon  Z Blur",
    "TAB Cycle tool  H Toggle help  Q Quit",
]

def draw_help(display_frame):
    """Draw help overlay on display_frame only — canvas is NOT touched."""
    panel = display_frame.copy()
    cv2.rectangle(panel, (WIDTH//2-290, HEIGHT//2-270),
                  (WIDTH//2+290, HEIGHT//2+270), (15, 15, 35), -1)
    cv2.rectangle(panel, (WIDTH//2-290, HEIGHT//2-270),
                  (WIDTH//2+290, HEIGHT//2+270), (0, 180, 255), 2)
    cv2.addWeighted(panel, 0.88, display_frame, 0.12, 0, display_frame)
    for i, line in enumerate(HELP_LINES):
        y   = HEIGHT//2 - 258 + i*25
        clr = (0, 220, 255) if i in (0, 15) else (215, 215, 215)
        sz  = 0.56 if i in (0, 15) else 0.46
        cv2.putText(display_frame, line, (WIDTH//2-270, y),
                    cv2.FONT_HERSHEY_SIMPLEX, sz, clr, 1)
    # Close hint
    cv2.putText(display_frame, "[ H key  or  5 fingers  to close ]",
                (WIDTH//2-170, HEIGHT//2+260),
                cv2.FONT_HERSHEY_SIMPLEX, 0.42, (100,100,100), 1)
    return display_frame

# ══════════════════════════════════════════════════════════════════
#  TOOLBAR HIT-TEST
# ══════════════════════════════════════════════════════════════════
def check_toolbar(x, y):
    global draw_color, eraser_mode, current_tool
    global dark_mode, mirror_mode, glitter_mode, neon_mode
    for s in ALL_SLOTS:
        if s["y0"] <= y < s["y1"] and s["x1"] <= x < s["x2"]:
            lbl = s["label"]
            # Colour row
            if s in COLOR_SLOTS:
                draw_color  = s["meta"]
                eraser_mode = False
                show_fb(f"Color: {lbl}")
            # Tool row
            elif s in TOOL_SLOTS:
                current_tool = lbl
                show_fb(f"Tool: {lbl}")
            # FX row
            else:
                if lbl == "CLEAR":   clear_canvas()
                elif lbl == "SAVE":  save_canvas()
                elif lbl == "DARK":
                    dark_mode = not dark_mode
                    bg = BG_DARK if dark_mode else BG_LIGHT
                    canvas[TOOLBAR_H:,:] = bg
                    show_fb("Dark mode ON" if dark_mode else "Light mode")
                elif lbl == "MIRROR":
                    mirror_mode = not mirror_mode
                    show_fb("Mirror ON" if mirror_mode else "Mirror OFF")
                elif lbl == "GLITTER":
                    glitter_mode = not glitter_mode
                    show_fb("Glitter ON" if glitter_mode else "Glitter OFF")
                elif lbl == "NEON":
                    neon_mode = not neon_mode
                    show_fb("Neon ON" if neon_mode else "Neon OFF")
                elif lbl in TOOL_SLOTS:
                    current_tool = lbl
                    show_fb(f"Tool: {lbl}")
                else:
                    current_tool = lbl
                    show_fb(f"Tool: {lbl}")
            return True
    return False

# ══════════════════════════════════════════════════════════════════
#  MAIN LOOP
# ══════════════════════════════════════════════════════════════════
print(__doc__)
print("[INFO] Starting camera …")

prev_wrist_x = None

while True:
    ok, img = cap.read()
    if not ok:
        print("[ERROR] Camera read failed.")
        break

    img = cv2.flip(img, 1)
    img = cv2.resize(img, (WIDTH, HEIGHT))
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    res = hands_det.process(rgb)

    draw_toolbar()

    now  = time.time()
    fps  = int(1 / max(now - prev_time, 1e-6))
    prev_time = now

    if res.multi_hand_landmarks:
        hand = res.multi_hand_landmarks[0]
        mp_draw.draw_landmarks(img, hand, mp_hands.HAND_CONNECTIONS,
                               mp_styles.get_default_hand_landmarks_style(),
                               mp_styles.get_default_hand_connections_style())
        lm = hand.landmark

        def px(i): return int(lm[i].x * WIDTH)
        def py(i): return int(lm[i].y * HEIGHT)

        x8, y8   = px(8),  py(8)
        x12,y12  = px(12), py(12)
        xt, yt   = px(4),  py(4)
        xw, yw   = px(0),  py(0)   # wrist

        idx_up  = is_up(lm, 8,  6)
        mid_up  = is_up(lm, 12, 10)
        rng_up  = is_up(lm, 16, 14)
        pnk_up  = is_up(lm, 20, 18)
        thb_up  = lm[4].y < lm[3].y
        n_up    = count_up(lm)

        pinch_d = dist(xt, yt, x8, y8)
        ok_d    = dist(xt, yt, x12, y12)

        # ── Active colour (rainbow override) ──────────────────────
        act_col = get_rainbow() if rainbow_mode else draw_color

        # ── Wrist flick detection ──────────────────────────────────
        wrist_hist.append(xw)
        if len(wrist_hist) == wrist_hist.maxlen:
            delta = wrist_hist[-1] - wrist_hist[0]
            if abs(delta) > 80 and cd_ok("flick", 0.6):
                if delta > 0:
                    next_color(+1)
                    gesture_label = "→ Next color"
                else:
                    next_color(-1)
                    gesture_label = "← Prev color"

        # ── Double-pinch → Undo ────────────────────────────────────
        pinch_hist.append(pinch_d)
        if len(pinch_hist) == pinch_hist.maxlen:
            mn = min(pinch_hist)
            mx = max(pinch_hist)
            if mn < 25 and mx > 55 and cd_ok("double_pinch", 0.8):
                undo()
                gesture_label = "⚡ Double-pinch Undo"

        # ── FIST → PAUSE ──────────────────────────────────────────
        if n_up == 0 and not thb_up:
            gesture_label = "✊ Paused"
            paused = True
            xp, yp = 0, 0
            shape_dragging = False

        else:
            paused = False

            # ── ALL 5 → help overlay ──────────────────────────────
            if idx_up and mid_up and rng_up and pnk_up and thb_up:
                gesture_label = "🖐 Help"
                if cd_ok("help", 1.5):
                    show_help = not show_help
                xp, yp = 0, 0

            # ── OK SIGN → Rainbow ─────────────────────────────────
            elif ok_d < 35 and not idx_up and cd_ok("rainbow"):
                rainbow_mode  = not rainbow_mode
                gesture_label = "OK 🌈"
                show_fb("Rainbow ON" if rainbow_mode else "Rainbow OFF")

            # ── THUMB UP → SAVE ───────────────────────────────────
            elif thb_up and not idx_up and not mid_up:
                gesture_label = "👍 Save"
                if cd_ok("save", 2.0):
                    save_canvas()

            # ── 4 FINGERS → shape drag ────────────────────────────
            elif idx_up and mid_up and rng_up and pnk_up and not thb_up:
                gesture_label = f"4️⃣  {current_tool} drag"
                if not shape_dragging:
                    shape_dragging = True
                    shape_start    = (x8, y8)
                    shape_base     = canvas.copy()
                    save_state()
                else:
                    tmp = preview_shape(shape_base, current_tool,
                                        shape_start[0], shape_start[1],
                                        x8, y8, act_col, brush_size)
                    canvas[:] = tmp
                xp, yp = 0, 0

            # ── 3 FINGERS → CLEAR ─────────────────────────────────
            elif idx_up and mid_up and rng_up and not pnk_up:
                gesture_label = "3️⃣ Clear"
                if cd_ok("clear", 1.5):
                    clear_canvas()
                shape_dragging = False
                xp, yp = 0, 0

            # ── INDEX + PINKY → ERASER ────────────────────────────
            elif idx_up and pnk_up and not mid_up and not rng_up:
                gesture_label = "🤘 Eraser"
                if cd_ok("eraser"):
                    eraser_mode = not eraser_mode
                    show_fb("Eraser ON" if eraser_mode else "Eraser OFF")
                xp, yp = 0, 0
                shape_dragging = False

            # ── SELECTION MODE (index + middle) ───────────────────
            elif idx_up and mid_up and not rng_up:
                gesture_label = "✌ Select"
                cv2.circle(img, (x8,y8), 14, (255,0,255), -1)
                xp, yp = 0, 0
                shape_dragging = False
                check_toolbar(x8, y8)

            # ── PINCH RESIZE ──────────────────────────────────────
            elif pinch_d < 55 and idx_up and not mid_up and not rng_up:
                brush_size    = max(2, min(70, int(pinch_d // 2 + 2)))
                gesture_label = f"🔵 Brush={brush_size}"
                cv2.circle(img, (x8,y8), brush_size, (0,255,255), 2)
                xp, yp = 0, 0

            # ── DRAWING MODE (index only) ─────────────────────────
            elif idx_up and not mid_up:
                # Finalise any pending 4-finger drag
                if shape_dragging and shape_start:
                    finalise_shape(current_tool,
                                   shape_start[0], shape_start[1],
                                   x8, y8, act_col, brush_size)
                    shape_dragging = False; shape_start = None

                if y8 < TOOLBAR_H:
                    xp, yp = 0, 0
                else:
                    color = (255,255,255) if eraser_mode else act_col
                    thick = eraser_size   if eraser_mode else brush_size
                    gesture_label = "☝ Erase" if eraser_mode else f"☝ {current_tool}"

                    # Cursor dot on camera feed
                    cv2.circle(img, (x8,y8), max(3,thick//2), (0,255,0), -1)

                    if eraser_mode:
                        if xp == 0 and yp == 0: save_state()
                        cv2.line(canvas, (xp or x8, yp or y8), (x8,y8),
                                 (255,255,255) if not dark_mode else (BG_DARK,)*3,
                                 eraser_size)
                        if mirror_mode:
                            mx1 = apply_mirror(xp or x8)
                            mx2 = apply_mirror(x8)
                            cv2.line(canvas, (mx1, yp or y8), (mx2,y8),
                                     (255,255,255) if not dark_mode else (BG_DARK,)*3,
                                     eraser_size)
                        xp, yp = x8, y8

                    elif current_tool == "FREE":
                        if xp == 0 and yp == 0: xp, yp = x8, y8; save_state()
                        if neon_mode:
                            neon_draw(canvas, xp,yp, x8,y8, color, thick)
                        elif glitter_mode:
                            glitter_draw(x8, y8, color, thick*2)
                        else:
                            cv2.line(canvas, (xp,yp), (x8,y8), color, thick)
                        if mirror_mode:
                            mx1, mx2 = apply_mirror(xp, yp, x8, y8)
                            cv2.line(canvas, (mx1,yp), (mx2,y8), color, thick)
                        if motion_blur:
                            trail.append((x8, y8, color))
                            draw_motion_trail()
                        xp, yp = x8, y8

                    elif current_tool == "SPRAY":
                        spray_paint(x8, y8, color, radius=thick*3, density=40)
                        if mirror_mode:
                            spray_paint(apply_mirror(x8), y8, color, thick*3, 40)
                        xp, yp = x8, y8

                    elif current_tool == "GLITTER":
                        glitter_draw(x8, y8, color, thick*2, 30)
                        xp, yp = x8, y8

                    elif current_tool == "GRADIENT":
                        if xp == 0 and yp == 0: xp, yp = x8, y8; save_state()
                        c2 = get_rainbow()
                        gradient_line(xp, yp, x8, y8, color, c2, thick)
                        xp, yp = x8, y8

                    elif current_tool == "FILL":
                        if cd_ok("fill", 0.5):
                            save_state()
                            flood_fill(canvas, x8, y8, color)
                        xp, yp = 0, 0

                    elif current_tool == "POLYGON":
                        # Collect polygon vertices; double-tap to close
                        if cd_ok("poly_add", 0.4):
                            poly_points.append((x8, y8))
                            if len(poly_points) > 1:
                                cv2.line(canvas,
                                         poly_points[-2], poly_points[-1],
                                         color, thick)
                        if mirror_mode and len(poly_points) > 1:
                            mx1 = apply_mirror(poly_points[-2][0])
                            mx2 = apply_mirror(poly_points[-1][0])
                            cv2.line(canvas,
                                     (mx1, poly_points[-2][1]),
                                     (mx2, poly_points[-1][1]),
                                     color, thick)

                    else:
                        # LINE, RECT, CIRCLE, TRIANGLE, STAR — preview while holding
                        if xp == 0 and yp == 0: xp, yp = x8, y8; save_state()
                        tmp = preview_shape(canvas, current_tool,
                                            xp, yp, x8, y8, color, thick)
                        canvas[:] = tmp

            else:
                # Finger lifted — finalise pending shapes
                if shape_dragging and shape_start:
                    finalise_shape(current_tool,
                                   shape_start[0], shape_start[1],
                                   x8, y8, act_col, brush_size)
                    shape_dragging = False; shape_start = None
                if xp != 0 and yp != 0 and current_tool not in \
                        ("FREE","SPRAY","GLITTER","GRADIENT","FILL","POLYGON"):
                    color = (255,255,255) if eraser_mode else act_col
                    finalise_shape(current_tool, xp, yp, x8, y8,
                                   color, brush_size)
                # Close polygon on lift
                if current_tool == "POLYGON" and len(poly_points) >= 3:
                    color = (255,255,255) if eraser_mode else act_col
                    cv2.polylines(canvas, [np.array(poly_points)],
                                  True, color, brush_size)
                    poly_points.clear()
                xp, yp = 0, 0
                gesture_label = ""

            # Pinch ring indicator
            if pinch_d < 35:
                cv2.circle(img, (x8,y8), 20, (0,255,255), 3)

    else:
        if shape_dragging: shape_dragging = False
        xp, yp = 0, 0
        gesture_label = ""
        paused = False

    # ── Compose final display frame (canvas is NEVER touched by overlays) ──
    display = canvas.copy()

    # Camera thumbnail on display only
    tw2, th2 = 220, 124
    thumb2 = cv2.resize(img, (tw2, th2))
    cv2.rectangle(thumb2, (0,0),(tw2-1,th2-1),(100,100,100),2)
    display[HEIGHT-th2:HEIGHT, WIDTH-tw2:WIDTH] = thumb2

    # HUD on display only
    draw_hud_display(display, fps)

    # Help overlay on display only — canvas stays clean
    if show_help:
        display = draw_help(display)

    cv2.imshow("🎨 Pro Air Drawing Studio v4.0", display)

    # ── Keyboard ──────────────────────────────────────────────────
    key = cv2.waitKey(1) & 0xFF

    if   key in (ord('q'), 27):   break
    elif key == ord('u'):          undo()
    elif key == ord('y'):          redo()
    elif key == ord('s'):          save_canvas()
    elif key == ord('c'):          clear_canvas()
    elif key == ord('h'):
        show_help = not show_help
    elif key == ord('e'):
        eraser_mode = not eraser_mode
        show_fb("Eraser ON" if eraser_mode else "Eraser OFF")
    elif key == ord('n'):
        rainbow_mode = not rainbow_mode
        show_fb("Rainbow ON" if rainbow_mode else "Rainbow OFF")
    elif key == ord('m'):
        mirror_mode = not mirror_mode
        show_fb("Mirror ON" if mirror_mode else "Mirror OFF")
    elif key == ord('g'):
        glitter_mode = not glitter_mode
        current_tool = "GLITTER" if glitter_mode else "FREE"
        show_fb("Glitter ON" if glitter_mode else "Glitter OFF")
    elif key == ord('x'):
        neon_mode = not neon_mode
        show_fb("Neon ON" if neon_mode else "Neon OFF")
    elif key == ord('z'):
        motion_blur = not motion_blur
        show_fb("Motion blur ON" if motion_blur else "Motion blur OFF")
    elif key == ord('d'):
        dark_mode = not dark_mode
        bg = BG_DARK if dark_mode else BG_LIGHT
        canvas[TOOLBAR_H:,:] = bg
        show_fb("Dark mode ON" if dark_mode else "Light mode")
    elif key == ord('f'):
        current_tool = "FILL"; show_fb("Fill Tool")
    elif key in (ord('+'), ord('=')):  brush_size = min(70, brush_size+2)
    elif key == ord('-'):              brush_size = max(2,  brush_size-2)
    elif key == 9:   # TAB cycle
        idx = SHAPE_TOOLS.index(current_tool) if current_tool in SHAPE_TOOLS else 0
        current_tool = SHAPE_TOOLS[(idx+1) % len(SHAPE_TOOLS)]
        show_fb(f"Tool: {current_tool}")
    # Number keys → quick colour
    elif ord('0') <= key <= ord('9'):
        i = (key - ord('0')) % len(PALETTE)
        draw_color  = PALETTE[i][1]
        eraser_mode = False
        show_fb(f"Color: {PALETTE[i][0]}")

cap.release()
cv2.destroyAllWindows()
print("[INFO] Exited cleanly.")