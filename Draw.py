# pixel_sandbox_fixed_layout.py

import os, sys, math
from collections import deque
import pygame
pygame.init()


# Config
CANVAS_COLS = 32
CANVAS_ROWS = 32
CELL_SIZE   = 20   
MARGIN      = 16
PANEL_W     = 380  
WIN_W       = CANVAS_COLS * CELL_SIZE + PANEL_W + MARGIN*3
WIN_H       = max(CANVAS_ROWS * CELL_SIZE + MARGIN*2, 720)
FPS         = 120

BG         = (18, 22, 28)
PANEL_BG   = (24, 30, 38)
TEXT       = (230, 236, 244)
MUTED      = (178, 188, 204)
ACCENT     = (108, 152, 196)
GRID_COLOR = (68, 88, 112)
BTN_BG     = (34, 44, 56)
BTN_OUT    = (88, 120, 148)
BTN_HL     = (68, 100, 136)
TRANSPARENT = (0, 0, 0, 0)

def clamp(n, lo, hi): return max(lo, min(hi, n))

def bresenham(x0, y0, x1, y1):
    dx = abs(x1-x0); dy = -abs(y1-y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx + dy
    x, y = x0, y0
    while True:
        yield x, y
        if x == x1 and y == y1: break
        e2 = 2*err
        if e2 >= dy: err += dy; x += sx
        if e2 <= dx: err += dx; y += sy

def draw_label(surf, font, text, x, y, color=MUTED):
    surf.blit(font.render(text, True, color), (x, y))

def hex_color(rgb): return f'#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}'

# Pixel Canvas
class PixelCanvas:
    def __init__(self, cols, rows):
        self.cols, self.rows = cols, rows
        self.surface = pygame.Surface((cols, rows), flags=pygame.SRCALPHA).convert_alpha()
        self.clear()
        self.undo_stack: deque[pygame.Surface] = deque(maxlen=200)
        self.redo_stack: deque[pygame.Surface] = deque(maxlen=200)
    def snapshot(self): self.undo_stack.append(self.surface.copy()); self.redo_stack.clear()
    def undo(self):
        if not self.undo_stack: return
        self.redo_stack.append(self.surface.copy()); self.surface = self.undo_stack.pop()
    def redo(self):
        if not self.redo_stack: return
        self.undo_stack.append(self.surface.copy()); self.surface = self.redo_stack.pop()
    def clear(self): self.surface.fill(TRANSPARENT)
    def in_bounds(self, x, y): return 0 <= x < self.cols and 0 <= y < self.rows
    def get(self, x, y): return self.surface.get_at((x, y))
    def set(self, x, y, color):
        if self.in_bounds(x, y): self.surface.set_at((x, y), color)
    def draw_line(self, x0, y0, x1, y1, color):
        for x, y in bresenham(x0, y0, x1, y1): self.set(x, y, color)
    def flood_fill(self, x, y, new_color):
        if not self.in_bounds(x, y): return
        target = self.get(x, y)
        if target == new_color: return
        q = deque([(x, y)])
        while q:
            cx, cy = q.popleft()
            if not self.in_bounds(cx, cy): continue
            if self.get(cx, cy) != target: continue
            self.set(cx, cy, new_color)
            q.extend([(cx+1,cy),(cx-1,cy),(cx,cy+1),(cx,cy-1)])
    def export_png(self, path): pygame.image.save(self.surface, path)
    def export_scaled_png(self, path, scale):
        w, h = self.surface.get_size()
        out = pygame.transform.scale(self.surface, (w*scale, h*scale))
        pygame.image.save(out, path)

# UI
class Button:
    def __init__(self, rect, label, key=None):
        self.rect = pygame.Rect(rect); self.label = label; self.key = key; self.active = False
    def draw(self, surf, font):
        pygame.draw.rect(surf, BTN_BG, self.rect, border_radius=8)
        pygame.draw.rect(surf, BTN_OUT, self.rect, width=2, border_radius=8)
        if self.active:
            pygame.draw.rect(surf, BTN_HL, self.rect.inflate(4,4), width=2, border_radius=10)
        tx = font.render(self.label, True, TEXT)
        surf.blit(tx, (self.rect.x + 10, self.rect.y + (self.rect.h - tx.get_height())//2))
    def hit(self, pos): return self.rect.collidepoint(pos)

TOOL_PEN, TOOL_ERASER, TOOL_FILL, TOOL_PICKER = 1, 2, 3, 4
TOOL_NAMES = {
    TOOL_PEN: "Pencil (1)", TOOL_ERASER: "Eraser (2)",
    TOOL_FILL: "Fill (3)",  TOOL_PICKER: "Eyedropper (4)",
}

# App
def main():
    global CELL_SIZE, WIN_W, WIN_H
    screen = pygame.display.set_mode((WIN_W, WIN_H))
    pygame.display.set_caption("Pixel Sandbox — Grid Pixel Art")
    clock  = pygame.time.Clock()
    font   = pygame.font.SysFont(None, 20)
    fontb  = pygame.font.SysFont(None, 24)

    canvas = PixelCanvas(CANVAS_COLS, CANVAS_ROWS)
    canvas_rect = pygame.Rect(MARGIN, MARGIN, CANVAS_COLS*CELL_SIZE, CANVAS_ROWS*CELL_SIZE)
    panel_rect  = pygame.Rect(canvas_rect.right + MARGIN, MARGIN, PANEL_W, WIN_H - MARGIN*2)

    # checker & grid
    def make_checker(w, h, cell=10):
        surf = pygame.Surface((w, h))
        c1 = (46, 52, 60); c2 = (58, 66, 76)
        for y in range(0, h, cell):
            for x in range(0, w, cell):
                pygame.draw.rect(surf, c1 if ((x//cell + y//cell) % 2 == 0) else c2, (x, y, cell, cell))
        return surf
    def make_grid(cols, rows, cell, color=GRID_COLOR):
        surf = pygame.Surface((cols*cell, rows*cell), pygame.SRCALPHA)
        pygame.draw.rect(surf, color, (0, 0, cols*cell, rows*cell), 1)
        for x in range(1, cols): pygame.draw.line(surf, color, (x*cell, 0), (x*cell, rows*cell))
        for y in range(1, rows): pygame.draw.line(surf, color, (0, y*cell), (cols*cell, y*cell))
        return surf

    checker = make_checker(canvas_rect.w, canvas_rect.h, max(6, CELL_SIZE//2))
    grid_overlay = make_grid(CANVAS_COLS, CANVAS_ROWS, CELL_SIZE)
    show_grid = True

    PALETTE = [
        (0,0,0,255), (255,255,255,255), (204,210,222,255), (127,127,127,255),
        (219, 90, 86,255), (232,139, 97,255), (237,196,125,255), (180,201,135,255),
        (121,180,153,255), (86,152,186,255), (103,122,192,255), (148,116,201,255),
        (193, 98,178,255), (222,125,170,255), (110, 72, 66,255), (146,101, 80,255),
        (170,137,109,255), (94, 59, 91,255),  (61, 38, 56,255), (33, 33, 40,255),
        (240,240,240,255), (210,210,210,255), (165,165,165,255), (96,96,96,255),
    ]
    selected_color = PALETTE[0]

    btns = []
    swatch_rects = []
    palette_label_y = 0
    chip_rect = pygame.Rect(0,0,0,0)
    info_y1 = info_y2 = 0

    def make_buttons():
        """Create buttons top-down, return bottom y."""
        btns.clear()
        x = panel_rect.x + 14
        y = panel_rect.y + 16
        w = panel_rect.w - 28
        h = 34; gap = 8

        def add(label, key):
            nonlocal y
            b = Button((x, y, w, h), label, key); btns.append(b); y += h + gap

        # Tools
        add("Pencil (1)", TOOL_PEN)
        add("Eraser (2)", TOOL_ERASER)
        add("Fill (3)",   TOOL_FILL)
        add("Eyedrop (4)",TOOL_PICKER)

        y += 8  

        # Utility
        add("Toggle Grid (G)", "grid")
        add("Undo (Z/Ctrl+Z)", "undo")
        add("Redo (Y/Ctrl+Y)", "redo")
        add("Clear (C)",       "clear")
        add("Save PNG (S)",    "save")
        add("Export x16 (E)",  "export")

        return y  

    def layout_palette(start_y):
        """Place palette below buttons; return bottom y."""
        nonlocal palette_label_y, chip_rect
        swatch_rects.clear()
        palette_label_y = start_y
        y0 = start_y + 24
        cols = 6
        pad  = 10
        sw   = (panel_rect.w - pad*(cols+1)) // cols
        sh   = sw
        x0 = panel_rect.x + pad
        for i in range(len(PALETTE)):
            r = pygame.Rect(x0 + (i%cols)*(sw+pad), y0 + (i//cols)*(sh+pad), sw, sh)
            swatch_rects.append(r)
        bottom = (swatch_rects[-1].bottom if swatch_rects else y0) + 8
        chip_rect = pygame.Rect(panel_rect.x + 14, bottom + 12, panel_rect.w - 28, 32)
        return chip_rect.bottom

    def relayout_sidebar():
        """Recalculate every time size/zoom changes."""
        make_buttons_bottom = make_buttons()
        below_palette = layout_palette(make_buttons_bottom + 8)
        # info text positions
        nonlocal info_y1, info_y2
        info_y1 = chip_rect.bottom + 8
        info_y2 = info_y1 + 20

    relayout_sidebar()

    # set default tool
    tool = TOOL_PEN
    for b in btns: b.active = (b.key == TOOL_PEN)

    mouse_down = False
    last_cell  = None

    def set_tool(new_tool):
        nonlocal tool
        tool = new_tool
        for b in btns: b.active = (b.key == new_tool)

    def cell_from_mouse(mx, my):
        if not canvas_rect.collidepoint(mx, my): return None
        gx = (mx - canvas_rect.x) // CELL_SIZE
        gy = (my - canvas_rect.y) // CELL_SIZE
        return int(gx), int(gy)

    def refresh_sizes():
        global WIN_W, WIN_H
        nonlocal screen, checker, grid_overlay, canvas_rect, panel_rect
        WIN_W = CANVAS_COLS*CELL_SIZE + PANEL_W + MARGIN*3
        WIN_H = max(CANVAS_ROWS*CELL_SIZE + MARGIN*2, 720)
        screen = pygame.display.set_mode((WIN_W, WIN_H))
        canvas_rect = pygame.Rect(MARGIN, MARGIN, CANVAS_COLS*CELL_SIZE, CANVAS_ROWS*CELL_SIZE)
        panel_rect  = pygame.Rect(canvas_rect.right + MARGIN, MARGIN, PANEL_W, WIN_H - MARGIN*2)
        checker     = make_checker(canvas_rect.w, canvas_rect.h, max(6, CELL_SIZE//2))
        grid_overlay= make_grid(CANVAS_COLS, CANVAS_ROWS, CELL_SIZE)
        relayout_sidebar()

    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0
        for e in pygame.event.get():
            if e.type == pygame.QUIT: running = False
            elif e.type == pygame.KEYDOWN:
                mods = pygame.key.get_mods()
                if e.key == pygame.K_ESCAPE: running = False
                elif e.key == pygame.K_1: set_tool(TOOL_PEN)
                elif e.key == pygame.K_2: set_tool(TOOL_ERASER)
                elif e.key == pygame.K_3: set_tool(TOOL_FILL)
                elif e.key == pygame.K_4: set_tool(TOOL_PICKER)
                elif e.key == pygame.K_g: show_grid = not show_grid
                elif (e.key == pygame.K_z and (mods & pygame.KMOD_CTRL)) or e.key == pygame.K_z: canvas.undo()
                elif (e.key == pygame.K_y and (mods & pygame.KMOD_CTRL)) or e.key == pygame.K_y: canvas.redo()
                elif e.key == pygame.K_c: canvas.snapshot(); canvas.clear()
                elif e.key == pygame.K_s:
                    os.makedirs("exports", exist_ok=True)
                    canvas.export_png(os.path.join("exports", "pixelart.png")); print("Saved: exports/pixelart.png")
                elif e.key == pygame.K_e:
                    os.makedirs("exports", exist_ok=True)
                    canvas.export_scaled_png(os.path.join("exports", "pixelart_x16.png"), 16); print("Exported: exports/pixelart_x16.png")
                elif e.key in (pygame.K_PLUS, pygame.K_EQUALS):
                    CELL_SIZE = clamp(CELL_SIZE + 2, 6, 48); refresh_sizes()
                elif e.key in (pygame.K_MINUS, pygame.K_UNDERSCORE):
                    CELL_SIZE = clamp(CELL_SIZE - 2, 6, 48); refresh_sizes()

            elif e.type == pygame.MOUSEBUTTONDOWN and e.button in (1,3):
                mx, my = e.pos
                # Palette hits
                if panel_rect.collidepoint(mx, my):
                    for i, r in enumerate(swatch_rects):
                        if r.collidepoint(mx, my):
                            selected_color = PALETTE[i]; break
                    for b in btns:
                        if b.hit((mx, my)):
                            if b.key == "grid": show_grid = not show_grid
                            elif b.key == "undo": canvas.undo()
                            elif b.key == "redo": canvas.redo()
                            elif b.key == "clear": canvas.snapshot(); canvas.clear()
                            elif b.key == "save":
                                os.makedirs("exports", exist_ok=True)
                                canvas.export_png(os.path.join("exports", "pixelart.png")); print("Saved: exports/pixelart.png")
                            elif b.key == "export":
                                os.makedirs("exports", exist_ok=True)
                                canvas.export_scaled_png(os.path.join("exports", "pixelart_x16.png"), 16); print("Exported: exports/pixelart_x16.png")
                            elif b.key in (TOOL_PEN, TOOL_ERASER, TOOL_FILL, TOOL_PICKER):
                                set_tool(b.key)
                            break
                # Canvas
                cell = cell_from_mouse(mx, my)
                if cell:
                    cx, cy = cell
                    if e.button == 1:
                        if tool in (TOOL_PEN, TOOL_ERASER):
                            canvas.snapshot()
                            color = selected_color if tool == TOOL_PEN else TRANSPARENT
                            canvas.set(cx, cy, color)
                            mouse_down = True; last_cell = (cx, cy)
                        elif tool == TOOL_FILL:
                            canvas.snapshot(); canvas.flood_fill(cx, cy, selected_color)
                        elif tool == TOOL_PICKER:
                            c = canvas.get(cx, cy); selected_color = (c.r, c.g, c.b, c.a)
                    elif e.button == 3:
                        c = canvas.get(cx, cy); selected_color = (c.r, c.g, c.b, c.a)

            elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
                mouse_down = False; last_cell = None
            elif e.type == pygame.MOUSEMOTION and mouse_down:
                mx, my = e.pos
                cell = cell_from_mouse(mx, my)
                if cell and last_cell:
                    cx, cy = cell; lx, ly = last_cell
                    if (cx, cy) != (lx, ly):
                        color = selected_color if tool == TOOL_PEN else TRANSPARENT
                        canvas.draw_line(lx, ly, cx, cy, color); last_cell = (cx, cy)

        #  Render
        screen.fill(BG)
        # Sidebar panel
        pygame.draw.rect(screen, PANEL_BG, panel_rect, border_radius=12)
        draw_label(screen, fontb, "Tools & Actions", panel_rect.x + 12, panel_rect.y + 8, TEXT)
        for b in btns: b.draw(screen, font)

        # Palette section
        draw_label(screen, fontb, "Palette", panel_rect.x + 12, palette_label_y, TEXT)
        for i, r in enumerate(swatch_rects):
            col = PALETTE[i]
            pygame.draw.rect(screen, col, r, border_radius=6)
            pygame.draw.rect(screen, BTN_OUT, r, width=2, border_radius=6)
            if col == selected_color: pygame.draw.rect(screen, ACCENT, r.inflate(6,6), width=2, border_radius=8)

        # Current color chip + labels 
        pygame.draw.rect(screen, selected_color, chip_rect, border_radius=6)
        pygame.draw.rect(screen, BTN_OUT, chip_rect, width=2, border_radius=6)
        rgb = (selected_color[0], selected_color[1], selected_color[2])
        draw_label(screen, font, f"Current: {rgb}  {hex_color(rgb)}", chip_rect.x, info_y1, MUTED)
        draw_label(screen, font, f"Tool: {TOOL_NAMES[tool]}", chip_rect.x, info_y2)
        draw_label(screen, font, "Tip: Right-click = Eyedrop | +/- = Zoom", chip_rect.x, info_y2 + 20)

        # Canvas
        screen.blit(checker, canvas_rect.topleft)
        scaled = pygame.transform.scale(canvas.surface, (canvas_rect.w, canvas_rect.h))
        screen.blit(scaled, canvas_rect.topleft)
        if show_grid: screen.blit(grid_overlay, canvas_rect.topleft)
        pygame.draw.rect(screen, BTN_OUT, canvas_rect, width=2, border_radius=8)

        pygame.display.flip()

    pygame.quit(); sys.exit()

if __name__ == "__main__":
    main()
