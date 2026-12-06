"""Play Racing Game headlessly with a scripted driver and record it.

This is how the screenshots and GIFs in docs/media were made. It runs the real
main.py unchanged, but replaces pygame's keyboard, mouse and event functions
with a script: type a name, click through the menus, then drive with a simple
waypoint autopilot. Every frame is piped into ffmpeg.

    python docs/capture/drive.py "Racing Game" single out/single '{"race_frames": 1300}'

Modes: single (Train, map A) or mp_a / mp_b (Play Online). For a two-player
recording, start server.py first and run mp_a and mp_b at the same time, with
"gate" set to two marker files so both cars start together.
Writes <out>.mp4 and <out>.json (the autopilot's position log).
"""
import os, sys, math, time, subprocess, json
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
game_dir, mode, out = os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[3]
out = out if out == "-" else os.path.abspath(out)
cfg = json.loads(sys.argv[4]) if len(sys.argv) > 4 else {}
os.chdir(game_dir)
import pygame

S = 2000 / 700
WP = [(x * S, y * S) for x, y in cfg.get("wp", [
    (100, 420), (102, 150), (140, 78), (300, 72), (520, 72), (568, 120), (570, 300),
    (545, 370), (480, 410), (455, 470), (420, 528), (300, 532), (150, 530), (100, 480)])]

pressed, mouse, events = set(), [0, 0], []
frame = 0
log = []
state = {"phase": "name", "t": 0, "wp": cfg.get("wp0", 1), "snaps": cfg.get("snaps", {})}
G = {"__name__": "__main__", "__file__": os.path.join(game_dir, "main.py")}

class Keys:
    def __getitem__(self, k): return k in pressed
pygame.key.get_pressed = lambda: Keys()
pygame.mouse.get_pos = lambda: tuple(mouse)
_get = pygame.event.get
def ev_get(*a, **k):
    _get()
    global events
    e, events = events, []
    return e
pygame.event.get = ev_get

rec = None
if out != "-":
    rec = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-use_wallclock_as_timestamps", "1",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "900x550", "-i", "-",
        "-vf", "fps=30", "-c:v", "libx264", "-crf", "10", "-pix_fmt", "yuv444p", out + ".mp4"],
        stdin=subprocess.PIPE)
t0 = time.time()

def key(k): events.append(pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode="", scancode=0))
def click(): events.append(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=tuple(mouse), button=1))
def glide(tx, ty, f=0.25):
    mouse[0] += (tx - mouse[0]) * f; mouse[1] += (ty - mouse[1]) * f

def typer(text, start, every=5):
    i = (state["t"] - start)
    if i >= 0 and i % every == 0 and i // every < len(text):
        c = text[i // every]
        key({".": pygame.K_PERIOD}.get(c, pygame.key.key_code(c)))
    return i // every >= len(text) + 2

def autopilot():
    g = G
    pressed.discard(pygame.K_LEFT); pressed.discard(pygame.K_RIGHT); pressed.discard(pygame.K_UP); pressed.discard(pygame.K_DOWN)
    v = g["player1"].vel
    state["slow"] = state.get("slow", 0) + 1 if abs(v) < 4 else 0
    if state["slow"] > 12: state["rev"] = 18
    if state.get("rev", 0) > 0:
        state["rev"] -= 1; pressed.add(pygame.K_DOWN); return
    cx = g["x"] + 50 - g["map_width"]; cy = g["y"] + 50 - g["map_height"]
    tx, ty = WP[state["wp"]]
    if math.hypot(tx - cx, ty - cy) < cfg.get("reach", 160):
        state["wp"] = (state["wp"] + 1) % len(WP); tx, ty = WP[state["wp"]]
    hx, hy = g["dir_x"], -g["dir_y"]
    dx, dy = tx - cx, ty - cy
    cross = hx * dy - hy * dx
    dot = hx * dx + hy * dy
    err = math.degrees(math.atan2(cross, dot))
    if err > 6: pressed.add(pygame.K_RIGHT)
    elif err < -6: pressed.add(pygame.K_LEFT)
    if abs(err) < cfg.get("lift", 50) or g["player1"].vel < cfg.get("minv", 12):
        pressed.add(pygame.K_UP)
    log.append((frame, round(cx), round(cy), round(g["player1"].vel, 1), g["checkP_num"], g["cycle"]))

def controller():
    p, t = state["phase"], state["t"]
    pressed.discard(pygame.K_EQUALS); pressed.discard(pygame.K_SPACE)
    name = cfg.get("name", "eyal")
    if p == "name":
        if t > 10 and typer(name, 12):
            if t > 12 + 5 * (len(name) + 2) + 12:
                key(pygame.K_RETURN); state.update(phase="menu", t=0); return
    elif p == "menu":
        target = (185, 400) if mode == "single" else (185, 250)
        if t > 8: glide(*target)
        if t == 40:
            click(); state.update(phase="maps" if mode == "single" else "ip", t=0); return
    elif p == "maps":
        if t > 10: glide(*cfg.get("mapbtn", (460, 400)))
        if t == 45:
            click(); state.update(phase="race", t=0); return
    elif p == "ip":
        if t > cfg.get("ipwait", 10) and typer(cfg.get("ip", "127.0.0.1"), cfg.get("ipwait", 10) + 2, 4):
            key(pygame.K_RETURN); state.update(phase="race", t=0); return
    elif p == "race":
        if G.get("game"):
            me_f, other_f = cfg.get("gate", [None, None])
            if me_f and not os.path.exists(me_f): open(me_f, "w").close()
            if "gt" not in state and (not other_f or os.path.exists(other_f)): state["gt"] = t
            if "gt" in state and t >= state["gt"] + cfg.get("go", 0): autopilot()
            for f in cfg.get("eq", []):
                if t == f: pressed.add(pygame.K_EQUALS)
            for f in cfg.get("banana", []):
                if t == f: pressed.add(pygame.K_SPACE)
            bev = cfg.get("banana_every")
            if bev and "gt" in state and t > state["gt"] + 60 and (t - state["gt"]) % bev == 0: pressed.add(pygame.K_SPACE)
            if G.get("drifting"): log.append(("drift", frame))
        if t >= cfg.get("race_frames", 600): finish()
    state["t"] += 1

def finish():
    if rec: rec.stdin.close(); rec.wait()
    if out != "-": json.dump({"log": log, "t0": t0}, open(out + ".json", "w"))
    os._exit(0)

_update = pygame.display.update
def update(*a):
    global frame
    _update(*a)
    win = pygame.display.get_surface()
    if rec: rec.stdin.write(pygame.image.tobytes(win, "RGB"))
    snap = state["snaps"].get(f'{state["phase"]}:{state["t"]}')
    if snap: pygame.image.save(win, os.path.join(os.path.dirname(out), f"{snap}.png"))
    frame += 1
    controller()
pygame.display.update = update

src = open("main.py").read()
try:
    exec(compile(src, "main.py", "exec"), G)
finally:
    finish()
