"""Renders banner-dark.gif and banner-light.gif in the ales-drnz layout:
headline on the left, an extruded ASCII "N" on the right whose depth shows as echo rings trailing left.
Run: python3 make_banner.py
"""
import math
from collections import deque
from PIL import Image, ImageDraw, ImageFont

W, H, FRAMES, MS = 1280, 320, 48, 83
SANS = "/usr/share/fonts/adwaita-sans-fonts/AdwaitaSans-Regular.ttf"
MONO = "/usr/share/fonts/google-roboto-mono-fonts/RobotoMono-Medium.ttf"
LINE1, ACCENT, LINE2 = "Building ", "offline-first", "Android & desktop apps"
# colours sampled from the ales-drnz banners
THEMES = {
    "dark": dict(bg=(20, 22, 26), fg=(238, 237, 232), accent=(199, 246, 50), dim=[(130, 132, 126), (88, 92, 86), (58, 62, 58)]),
    "light": dict(bg=(240, 238, 233), fg=(16, 18, 22), accent=(85, 137, 42), dim=[(120, 122, 112), (160, 162, 152), (198, 200, 190)]),
}

CW, CH = 8, 12
GX = 560
COLS, ROWS = (W - GX) // CW, H // CH + 1
STEP = 0.012  # model-space sampling step
RINGS, GAP = 9, 0.7  # echo rings behind the front face, spacing in model units
RING_CH = "+=-:::...."
FRONT_CH = "+*#*+"  # contour bands across the face


def inside(x, y, w=0.55):
    """Unit N: x,y in [-1,1]; two bars plus a diagonal."""
    if x <= -1 + w or x >= 1 - w:
        return True
    return abs(x + y) <= w * 0.62  # diagonal from (-1,1) to (1,-1): x = -y


def n_model():
    n = int(2 / STEP) + 1
    grid = [[inside(-1 + i * STEP, -1 + j * STEP) for j in range(n)] for i in range(n)]
    # BFS distance (in steps) from the edge, for contour bands and the outline
    dist = [[-1] * n for _ in range(n)]
    q = deque()
    for i in range(n):
        for j in range(n):
            if grid[i][j] and any(not (0 <= i + di < n and 0 <= j + dj < n) or not grid[i + di][j + dj]
                                  for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                dist[i][j] = 0
                q.append((i, j))
    while q:
        i, j = q.popleft()
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            a, b = i + di, j + dj
            if 0 <= a < n and 0 <= b < n and grid[a][b] and dist[a][b] < 0:
                dist[a][b] = dist[i][j] + 1
                q.append((a, b))
    front = [(-1 + i * STEP, -1 + j * STEP, dist[i][j]) for i in range(n) for j in range(n) if grid[i][j]]
    outline = [(x, y) for x, y, d in front if d <= 1]
    return front, outline


def project(x, y, z, yaw, pitch):
    # rigid rotation about the N's centre, then place it right of the vanishing point
    x1, z1 = x * math.cos(yaw) + z * math.sin(yaw), -x * math.sin(yaw) + z * math.cos(yaw)
    y2, z2 = y * math.cos(pitch) - z1 * math.sin(pitch), y * math.sin(pitch) + z1 * math.cos(pitch)
    X, Y, Z = x1 + 3.3, y2, z2 + 4.6
    f = 52
    return int(f * X / Z * CH / CW), int(ROWS / 2 - f * Y / Z), Z


def frame_grid(front, outline, t):
    yaw = 0.42 * math.sin(2 * math.pi * t)
    pitch = 0.16 * math.sin(2 * math.pi * t + math.pi / 2)
    zbuf, out = {}, {}

    def put(col, row, z, ch, kind):
        if 3 <= col < COLS and 0 <= row < ROWS and z < zbuf.get((col, row), 1e9):
            zbuf[(col, row)] = z
            out[(col, row)] = (ch, kind)

    for k in range(RINGS, 0, -1):
        for x, y in outline:
            col, row, z = project(x, y, k * GAP, yaw, pitch)
            put(col, row, z, RING_CH[k - 1], min(2, (k - 1) // 3))
    shade = 0.5 + 0.5 * math.cos(yaw * 3)  # light slides across the face as it turns
    for x, y, d in front:
        col, row, z = project(x, y, 0, yaw, pitch)
        if d <= 2:
            put(col, row, z, "=", 0)
        else:
            ch = FRONT_CH[int(d / 7 + shade * 2) % len(FRONT_CH)]
            put(col, row, z, ch, "a")
    return out


def render(theme, grids):
    c = THEMES[theme]
    sans = ImageFont.truetype(SANS, 46)
    sans.set_variation_by_axes([32, 600])  # opsz, wght
    mono = ImageFont.truetype(MONO, 12)
    frames = []
    for grid in grids:
        im = Image.new("RGB", (W, H), c["bg"])
        d = ImageDraw.Draw(im)
        x, y = 76, 112
        d.text((x, y), LINE1, font=sans, fill=c["fg"])
        d.text((x + d.textlength(LINE1, font=sans), y), ACCENT, font=sans, fill=c["accent"])
        d.text((x, y + 54), LINE2, font=sans, fill=c["fg"])
        for (col, row), (ch, kind) in grid.items():
            fill = c["accent"] if kind == "a" else c["dim"][kind]
            d.text((GX + col * CW, row * CH - 6), ch, font=mono, fill=fill)
        frames.append(im.quantize(colors=32, dither=Image.Dither.NONE))
    frames[0].save(f"banner-{theme}.gif", save_all=True, append_images=frames[1:], duration=MS, loop=0, optimize=True)


if __name__ == "__main__":
    front, outline = n_model()
    assert 1000 < len(front) and 100 < len(outline) < len(front)
    grids = [frame_grid(front, outline, k / FRAMES) for k in range(FRAMES)]
    assert all(sum(1 for v in g.values() if v[1] == "a") > 200 for g in grids), "front face off-grid"
    for th in THEMES:
        render(th, grids)
