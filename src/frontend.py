from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import pygame

from engine import (
    ACTIONS,
    BEST_MOVE,
    CITADELS,
    ESCAPE_EDGES,
    RESULT,
    SIZE,
    Action,
    State,
    TERMINAL,
    THRONE,
    UTILITY,
)

Side = Literal["B", "W"]
PlayerMode = Literal["human", "minimax", "monte_carlo"]



@dataclass(frozen=True, slots=True)
class Config:
    attacker_mode: PlayerMode
    defender_mode: PlayerMode


@dataclass(frozen=True, slots=True)
class VisualAssets:
    bg_main: pygame.Surface | None
    tile_light: pygame.Surface | None
    tile_dark: pygame.Surface | None
    tile_throne: pygame.Surface | None
    tile_corner: pygame.Surface | None
    piece_attacker: pygame.Surface | None
    piece_defender: pygame.Surface | None
    piece_king: pygame.Surface | None


def _safe_load_image(path: Path, *, alpha: bool = False) -> pygame.Surface | None:
    try:
        img = pygame.image.load(str(path))
        return img.convert_alpha() if alpha else img.convert()
    except Exception:
        return None


def _load_visual_assets(window_size: tuple[int, int], cell: int) -> VisualAssets:
    root = Path(__file__).resolve().parents[1]
    assets_dir = root / "assets"

    bg_main = _safe_load_image(assets_dir / "backgrounds" / "bg_main.png")
    if bg_main is not None:
        bg_main = pygame.transform.smoothscale(bg_main, window_size)

    tile_light = _safe_load_image(assets_dir / "tiles" / "tile_light.png")
    tile_dark = _safe_load_image(assets_dir / "tiles" / "tile_dark.png")
    tile_throne = _safe_load_image(assets_dir / "tiles" / "tile_throne.png")
    tile_corner = _safe_load_image(assets_dir / "tiles" / "tile_corner.png")

    tile_size = (cell, cell)
    if tile_light is not None:
        tile_light = pygame.transform.smoothscale(tile_light, tile_size)
    if tile_dark is not None:
        tile_dark = pygame.transform.smoothscale(tile_dark, tile_size)
    if tile_throne is not None:
        tile_throne = pygame.transform.smoothscale(tile_throne, tile_size)
    if tile_corner is not None:
        tile_corner = pygame.transform.smoothscale(tile_corner, tile_size)

    piece_size = int(cell * 1.18)
    piece_attacker = _safe_load_image(assets_dir / "pieces" / "piece_attacker.png", alpha=True)
    piece_defender = _safe_load_image(assets_dir / "pieces" / "piece_defender.png", alpha=True)
    piece_king = _safe_load_image(assets_dir / "pieces" / "piece_king.png", alpha=True)

    psize = (piece_size, piece_size)
    if piece_attacker is not None:
        piece_attacker = pygame.transform.smoothscale(piece_attacker, psize)
    if piece_defender is not None:
        piece_defender = pygame.transform.smoothscale(piece_defender, psize)
    if piece_king is not None:
        piece_king = pygame.transform.smoothscale(piece_king, psize)

    return VisualAssets(
        bg_main=bg_main,
        tile_light=tile_light,
        tile_dark=tile_dark,
        tile_throne=tile_throne,
        tile_corner=tile_corner,
        piece_attacker=piece_attacker,
        piece_defender=piece_defender,
        piece_king=piece_king,
    )


def _clamp(v: int, lo: int, hi: int) -> int:
    return max(lo, min(hi, v))


def _draw_text(screen: pygame.Surface, font: pygame.font.Font, text: str, x: int, y: int, color: tuple[int, int, int]) -> None:
    img = font.render(text, True, color)
    screen.blit(img, (x, y))


def _draw_button(
    screen: pygame.Surface,
    font: pygame.font.Font,
    rect: pygame.Rect,
    label: str,
    *,
    enabled: bool,
    active: bool = False,
) -> None:
    if enabled:
        bg = (86, 62, 40) if not active else (128, 94, 56)
        fg = (244, 232, 208)
        border = (164, 130, 86)
    else:
        bg = (56, 44, 34)
        fg = (164, 148, 126)
        border = (92, 74, 58)
    pygame.draw.rect(screen, bg, rect, border_radius=6)
    pygame.draw.rect(screen, border, rect, width=2, border_radius=6)
    img = font.render(label, True, fg)
    screen.blit(img, img.get_rect(center=rect.center))



def _choose_side_screen(screen: pygame.Surface, clock: pygame.time.Clock, assets: VisualAssets) -> Config:
    title_font = pygame.font.SysFont(None, 56)
    section_font = pygame.font.SysFont(None, 38)
    info_font = pygame.font.SysFont(None, 28)
    button_font = pygame.font.SysFont(None, 32)

    options: list[tuple[PlayerMode, str]] = [
        ("human", "Human"),
        ("minimax", "Minimax"),
        ("monte_carlo", "Monte Carlo"),
    ]

    attacker_mode: PlayerMode | None = None
    defender_mode: PlayerMode | None = None

    card_h = 250
    card_gap = 40
    min_window_w = 700
    min_window_h = 520
    bg_cache_size: tuple[int, int] | None = None
    bg_cache: pygame.Surface | None = None

    while True:
        screen = pygame.display.get_surface() or screen
        sw, sh = screen.get_size()
        if assets.bg_main is not None:
            if bg_cache_size != (sw, sh):
                bg_cache = pygame.transform.smoothscale(assets.bg_main, (sw, sh))
                bg_cache_size = (sw, sh)
        card_w = min(360, max(260, (sw - 120 - card_gap) // 2))
        card_top = max(130, int(sh * 0.22))
        total_w = card_w * 2 + card_gap
        left_x = (sw - total_w) // 2
        right_x = left_x + card_w + card_gap

        attacker_card = pygame.Rect(left_x, card_top, card_w, card_h)
        defender_card = pygame.Rect(right_x, card_top, card_w, card_h)
        start_rect = pygame.Rect((sw - 240) // 2, card_top + card_h + 54, 240, 50)

        attacker_option_rects: dict[PlayerMode, pygame.Rect] = {}
        defender_option_rects: dict[PlayerMode, pygame.Rect] = {}

        y0 = card_top + 62
        for i, (mode, _) in enumerate(options):
            r = pygame.Rect(left_x + 26, y0 + i * 55, card_w - 52, 42)
            attacker_option_rects[mode] = r
            r2 = pygame.Rect(right_x + 26, y0 + i * 55, card_w - 52, 42)
            defender_option_rects[mode] = r2

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                raise SystemExit(0)
            if event.type == pygame.VIDEORESIZE:
                new_w = max(min_window_w, event.w)
                new_h = max(min_window_h, event.h)
                screen = pygame.display.set_mode((new_w, new_h), pygame.RESIZABLE)
                continue

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                mx, my = event.pos
                for mode, rect in attacker_option_rects.items():
                    if rect.collidepoint(mx, my):
                        attacker_mode = mode
                for mode, rect in defender_option_rects.items():
                    if rect.collidepoint(mx, my):
                        defender_mode = mode
                if (
                    attacker_mode is not None
                    and defender_mode is not None
                    and start_rect.collidepoint(mx, my)
                ):
                    return Config(attacker_mode=attacker_mode, defender_mode=defender_mode)

        if bg_cache is not None:
            screen.blit(bg_cache, (0, 0))
            veil = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
            veil.fill((11, 14, 22, 170))
            screen.blit(veil, (0, 0))
        else:
            screen.fill((17, 19, 28))

        # _draw_text(screen, title_font, "Ashton Tablut", 40, 38, (242, 242, 246))
        # _draw_text(screen, info_font, "Select player type for both sides, then click Start Game.", 40, 92, (188, 196, 210))

        pygame.draw.rect(screen, (28, 31, 43), attacker_card, border_radius=14)
        pygame.draw.rect(screen, (56, 61, 79), attacker_card, width=2, border_radius=14)
        _draw_text(screen, section_font, "Attacker Player", attacker_card.x + 24, attacker_card.y + 18, (232, 232, 238))

        pygame.draw.rect(screen, (28, 31, 43), defender_card, border_radius=14)
        pygame.draw.rect(screen, (56, 61, 79), defender_card, width=2, border_radius=14)
        _draw_text(screen, section_font, "Defender Player", defender_card.x + 24, defender_card.y + 18, (232, 232, 238))

        for mode, label in options:
            _draw_button(
                screen,
                button_font,
                attacker_option_rects[mode],
                label,
                enabled=True,
                active=(attacker_mode == mode),
            )
            _draw_button(
                screen,
                button_font,
                defender_option_rects[mode],
                label,
                enabled=True,
                active=(defender_mode == mode),
            )

        ready = attacker_mode is not None and defender_mode is not None
        _draw_button(screen, button_font, start_rect, "Start Game", enabled=ready, active=ready)

        if not ready:
            _draw_text(screen, info_font, "", start_rect.x + 6, start_rect.y + 62, (168, 172, 184))
        else:
            _draw_text(screen, info_font, "Ready", start_rect.x + 90, start_rect.y + 62, (128, 214, 164))

        pygame.display.flip()
        clock.tick(60)


def _mode_for_player(player: Side, config: Config) -> PlayerMode:
    return config.attacker_mode if player == "B" else config.defender_mode


def _is_human_turn(player: Side, config: Config) -> bool:
    return _mode_for_player(player, config) == "human"


def _mode_label(mode: PlayerMode) -> str:
    if mode == "human":
        return "Human"
    if mode == "minimax":
        return "Minimax"
    return "Monte Carlo"


def _render_rhs_panel(
    screen: pygame.Surface,
    state: State,
    config: Config,
    panel_rect: pygame.Rect,
    pause_rect: pygame.Rect,
    undo_rect: pygame.Rect,
    cell: int,
    *,
    ai_turn: bool,
    ai_future: Future[Action] | None,
    paused: bool,
    ai_error: str | None,
    can_undo: bool,
) -> None:
    title_size = _clamp(int(cell * 0.66), 34, 54)
    h2_size = _clamp(int(cell * 0.50), 26, 42)
    text_size = _clamp(int(cell * 0.43), 22, 34)
    small_size = _clamp(int(cell * 0.36), 18, 30)

    title_font = pygame.font.SysFont(None, title_size)
    h2_font = pygame.font.SysFont(None, h2_size)
    text_font = pygame.font.SysFont(None, text_size)
    small_font = pygame.font.SysFont(None, small_size)

    bg = (26, 18, 12)
    panel_bg = (45, 31, 22)
    panel_border = (128, 97, 62)
    label = (212, 188, 150)
    body = (238, 224, 196)
    muted = (190, 168, 136)

    pygame.draw.rect(screen, bg, panel_rect)
    pygame.draw.rect(screen, panel_bg, panel_rect, border_radius=14)
    pygame.draw.rect(screen, panel_border, panel_rect, width=2, border_radius=14)

    x = panel_rect.x + 18
    y = panel_rect.y + 16

    _draw_text(screen, title_font, "Match Panel", x, y, body)
    y += 44

    pygame.draw.rect(screen, (64, 46, 32), pygame.Rect(x, y, panel_rect.width - 36, 52), border_radius=10)
    badge_color = (200, 70, 70) if state.player == "B" else (70, 116, 220)
    badge_text = "Black" if state.player == "B" else "White"
    badge = pygame.Rect(x + 12, y + 10, 112, 32)
    pygame.draw.rect(screen, badge_color, badge, border_radius=16)
    _draw_text(screen, text_font, badge_text, badge.x + 24, badge.y + 5, (248, 248, 250))
    _draw_text(screen, h2_font, "to move", badge.right + 14, y + 13, body)
    y += 68

    _draw_text(screen, small_font, "Attacker", x, y, label)
    _draw_text(screen, text_font, _mode_label(config.attacker_mode), x + 110, y - 2, body)
    y += 28
    _draw_text(screen, small_font, "Defender", x, y, label)
    _draw_text(screen, text_font, _mode_label(config.defender_mode), x + 110, y - 2, body)
    y += 34

    pygame.draw.line(screen, (156, 120, 78), (x, y), (panel_rect.right - 18, y), 1)
    y += 16
    current_mode = _mode_for_player(state.player, config)

    if ai_error is not None:
        _draw_text(screen, text_font, "AI Error", x, y, (240, 120, 120))
        _draw_text(screen, small_font, ai_error, x, y + 24, (240, 140, 140))
    elif paused and not TERMINAL(state):
        _draw_text(screen, h2_font, "Paused", x, y, (210, 214, 224))
    elif not TERMINAL(state) and current_mode == "human":
        _draw_text(screen, h2_font, "Human", x, y, body)
    elif ai_turn and not TERMINAL(state):
        _draw_text(screen, h2_font, f"{_mode_label(current_mode)} Thinking...", x, y, (212, 220, 240))
    else:
        _draw_text(screen, h2_font, _status_text(state), x, y, body)

    _draw_button(screen, text_font, pause_rect, "Resume" if paused else "Pause", enabled=True, active=paused)
    _draw_button(screen, text_font, undo_rect, "Undo", enabled=can_undo)

    cy = undo_rect.bottom + 14
    controls_card = pygame.Rect(x, cy, panel_rect.width - 36, panel_rect.bottom - cy - 14)
    pygame.draw.rect(screen, (58, 42, 30), controls_card, border_radius=10)
    pygame.draw.rect(screen, (140, 108, 72), controls_card, width=1, border_radius=10)

    _draw_text(screen, h2_font, "Controls", controls_card.x + 12, controls_card.y + 10, body)

    controls = [
        ("R", "Restart"),
        ("N", "New player setup"),
        ("Space", "Pause / Resume"),
        ("Left", "Undo"),
        ("Right", "Redo"),
        ("Esc", "Quit"),
    ]

    row_y = controls_card.y + 44
    row_gap = 4
    available_h = controls_card.bottom - 10 - row_y
    target_row_h = _clamp(int(cell * 0.34), 22, 34)
    fit_row_h = (available_h - row_gap * (len(controls) - 1)) // len(controls)
    row_h = max(20, min(target_row_h, fit_row_h))
    controls_font = pygame.font.SysFont(None, _clamp(row_h - 2, 18, 30))

    for key_name, action_text in controls:
        if row_y + row_h > controls_card.bottom - 8:
            break
        row_rect = pygame.Rect(controls_card.x + 10, row_y, controls_card.width - 20, row_h)
        pygame.draw.rect(screen, (70, 52, 36), row_rect, border_radius=7)

        key_w = min(112, max(68, 10 + len(key_name) * 8))
        key_rect = pygame.Rect(row_rect.x + 6, row_rect.y + 3, key_w, row_h - 6)
        pygame.draw.rect(screen, (102, 76, 48), key_rect, border_radius=6)
        pygame.draw.rect(screen, (172, 136, 92), key_rect, width=1, border_radius=6)

        key_img = controls_font.render(key_name, True, (246, 236, 216))
        screen.blit(key_img, key_img.get_rect(center=key_rect.center))
        _draw_text(screen, controls_font, action_text, key_rect.right + 10, row_rect.y + 1, muted)

        row_y += row_h + row_gap


def _square_rect(origin_x: int, origin_y: int, cell: int, r: int, c: int) -> pygame.Rect:
    return pygame.Rect(origin_x + c * cell, origin_y + r * cell, cell, cell)


def _mouse_to_square(origin_x: int, origin_y: int, cell: int, mx: int, my: int) -> tuple[int, int] | None:
    x = mx - origin_x
    y = my - origin_y
    if x < 0 or y < 0:
        return None
    c = x // cell
    r = y // cell
    if 0 <= r < SIZE and 0 <= c < SIZE:
        return (int(r), int(c))
    return None


def _piece_colors(piece: str) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    if piece == "B":
        return (30, 30, 30), (220, 60, 60)
    if piece == "W":
        return (245, 245, 245), (60, 90, 220)
    if piece == "K":
        return (255, 230, 120), (60, 90, 220)
    return (0, 0, 0), (0, 0, 0)


def _render_board(
    screen: pygame.Surface,
    font: pygame.font.Font,
    state: State,
    assets: VisualAssets,
    origin_x: int,
    origin_y: int,
    cell: int,
    selected: tuple[int, int] | None,
    legal_dsts: set[tuple[int, int]],
) -> None:
    board_bg = (208, 176, 120)
    grid = (88, 66, 40)
    throne = (124, 98, 70)
    citadel = (172, 144, 102)
    citadel_inner = (158, 132, 94)
    escape_edge = (200, 186, 145)
    highlight = (80, 170, 120)
    sel = (245, 230, 120)

    board_frame = pygame.Rect(origin_x - 8, origin_y - 8, cell * SIZE + 16, cell * SIZE + 16)
    pygame.draw.rect(screen, (56, 38, 24), board_frame, border_radius=8)
    pygame.draw.rect(screen, (124, 93, 56), board_frame, width=3, border_radius=8)

    pygame.draw.rect(screen, board_bg, pygame.Rect(origin_x, origin_y, cell * SIZE, cell * SIZE))

    for r in range(SIZE):
        for c in range(SIZE):
            pos = (r, c)
            rect = _square_rect(origin_x, origin_y, cell, r, c)

            tile_drawn = False
            if pos == THRONE and assets.tile_throne is not None:
                screen.blit(assets.tile_throne, rect.topleft)
                tile_drawn = True
            else:
                tile = assets.tile_light if (r + c) % 2 == 0 else assets.tile_dark
                if tile is not None:
                    screen.blit(tile, rect.topleft)
                    tile_drawn = True

            if not tile_drawn:
                base = board_bg
                if pos == THRONE:
                    base = throne
                elif pos in CITADELS:
                    base = citadel
                elif pos in ESCAPE_EDGES:
                    base = escape_edge
                pygame.draw.rect(screen, base, rect)

            if pos in CITADELS:
                pygame.draw.rect(screen, citadel, rect)
                inner = rect.inflate(-max(6, cell // 8), -max(6, cell // 8))
                pygame.draw.rect(screen, citadel_inner, inner)

            if pos in legal_dsts:
                pygame.draw.rect(screen, highlight, rect, width=3)

            if selected == pos:
                pygame.draw.rect(screen, sel, rect, width=4)

            pygame.draw.rect(screen, grid, rect, width=1)

    for r in range(SIZE):
        for c in range(SIZE):
            piece = state.board[r][c]
            if piece in (".", "T"):
                continue
            rect = _square_rect(origin_x, origin_y, cell, r, c)

            sprite: pygame.Surface | None = None
            if piece == "B":
                sprite = assets.piece_attacker
            elif piece == "W":
                sprite = assets.piece_defender
            elif piece == "K":
                sprite = assets.piece_king

            if sprite is not None:
                px = rect.centerx - sprite.get_width() // 2
                py = rect.centery - sprite.get_height() // 2
                screen.blit(sprite, (px, py))
            else:
                cx = rect.centerx
                cy = rect.centery
                radius = int(cell * 0.39)
                fill, outline = _piece_colors(piece)
                pygame.draw.circle(screen, fill, (cx, cy), radius)
                pygame.draw.circle(screen, outline, (cx, cy), radius, width=3)
                label = piece
                if piece == "K":
                    label = "K"
                img = font.render(label, True, outline)
                screen.blit(img, img.get_rect(center=(cx, cy)))


def _status_text(state: State) -> str:
    if TERMINAL(state):
        u = UTILITY(state)
        if u == 1:
            return "Game over: Defenders win"
        if u == -1:
            return "Game over: Attackers win"
        return "Game over: Draw"
    return "Turn: White" if state.player == "W" else "Turn: Black"


def main() -> None:
    from engine import get_and_reset_counters, BEST_MOVE
    import datetime
    import os


    pygame.init()
    pygame.display.set_caption("Ashton Tablut")

    display_info = pygame.display.Info()
    min_window_w = 700
    min_window_h = 520
    base_w = max(min_window_w, int(display_info.current_w * 0.72))
    base_h = max(min_window_h, int(display_info.current_h * 0.72))
    fullscreen = False

    screen = pygame.display.set_mode((base_w, base_h), pygame.RESIZABLE)
    w, h = screen.get_size()
    clock = pygame.time.Clock()

    executor = ThreadPoolExecutor(max_workers=1)
    ai_future: Future[Action] | None = None
    ai_for_key: str | None = None
    ai_error: str | None = None
    paused = False

    font = pygame.font.SysFont(None, 28)

    margin = 24
    panel_gap = 24
    panel_min_w = 290
    origin_x = 0
    origin_y = 0
    cell = 64
    panel_rect = pygame.Rect(0, 0, 0, 0)
    pause_rect = pygame.Rect(0, 0, 0, 0)
    undo_rect = pygame.Rect(0, 0, 0, 0)
    assets = _load_visual_assets((w, h), cell)

    def apply_display_mode() -> None:
        nonlocal screen, w, h, origin_x, origin_y, cell, panel_rect, pause_rect, undo_rect, assets

        if fullscreen:
            screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            screen = pygame.display.set_mode((base_w, base_h), pygame.RESIZABLE)

        w, h = screen.get_size()

        inner_w = w - 2 * margin
        inner_h = h - 2 * margin

        preferred_panel_w = max(panel_min_w, int(w * 0.30))
        side_cell_w = (inner_w - panel_gap - preferred_panel_w) // SIZE
        side_cell_h = inner_h // SIZE
        side_cell = min(side_cell_w, side_cell_h)

        # If side-by-side doesn't fit well, stack panel below board.
        use_stacked = side_cell < 36

        if not use_stacked:
            cell = max(36, side_cell)
            board_px = cell * SIZE
            origin_x = margin
            origin_y = margin + max(0, (inner_h - board_px) // 2)

            panel_x = origin_x + board_px + panel_gap
            panel_w = max(260, w - panel_x - margin)
            # Keep panel exactly as tall as the board for visual alignment.
            panel_rect = pygame.Rect(panel_x, origin_y, panel_w, board_px)
        else:
            preferred_panel_h = max(220, int(h * 0.34))
            stacked_cell_w = inner_w // SIZE
            stacked_cell_h = (inner_h - panel_gap - preferred_panel_h) // SIZE
            cell = max(28, min(stacked_cell_w, stacked_cell_h))
            board_px = cell * SIZE

            origin_x = margin + max(0, (inner_w - board_px) // 2)
            origin_y = margin

            panel_y = origin_y + board_px + panel_gap
            panel_h = max(200, h - panel_y - margin)
            panel_rect = pygame.Rect(margin, panel_y, w - 2 * margin, panel_h)

        button_x = panel_rect.x + 18
        button_w = panel_rect.width - 36
        button_h = 42
        buttons_top = panel_rect.y + min(max(140, int(panel_rect.height * 0.44)), max(140, panel_rect.height - 180))
        pause_rect = pygame.Rect(button_x, buttons_top, button_w, button_h)
        undo_rect = pygame.Rect(button_x, buttons_top + button_h + 8, button_w, button_h)

        assets = _load_visual_assets((w, h), cell)

    apply_display_mode()

    config = _choose_side_screen(screen, clock, assets)
    screen = pygame.display.get_surface() or screen
    base_w, base_h = screen.get_size()
    apply_display_mode()
    ai_vs_ai_mode = config.attacker_mode != "human" and config.defender_mode != "human"
    ai_move_count = 0
    state = State.initial()
    state_stack: list[State] = [state]
    redo_stack: list[State] = []
    stats_logged = False

    selected: tuple[int, int] | None = None
    legal_from_selected: list[Action] = []
    legal_dsts: set[tuple[int, int]] = set()

    def refresh_legal() -> None:
        nonlocal legal_from_selected, legal_dsts
        if selected is None:
            legal_from_selected = []
            legal_dsts = set()
            return
        acts = ACTIONS(state)
        legal_from_selected = [a for a in acts if a.src == selected]
        legal_dsts = {a.dst for a in legal_from_selected}

    running = True
    while running:
        ai_turn = not _is_human_turn(state.player, config)
        if not TERMINAL(state) and ai_turn and ai_error is None and not paused:
            stats_logged = False  # Reset if game is not over
            if ai_future is None:
                ai_for_key = state.key
                algo = _mode_for_player(state.player, config)
                if algo in ("minimax", "monte_carlo"):
                    ai_future = executor.submit(BEST_MOVE, state, agent=algo)
                else:
                    ai_future = None
            elif ai_future.done():
                try:
                    a = ai_future.result()
                except Exception as e:
                    ai_error = f"AI error: {e}"
                    ai_future = None
                    ai_for_key = None
                else:
                    if ai_for_key == state.key:
                        if ai_for_key == state.key:
                            state = RESULT(state, a)
                            state_stack.append(state)
                            redo_stack.clear()
                            if ai_vs_ai_mode:
                                ai_move_count += 1
                    ai_future = None
                    ai_for_key = None
                    selected = None
                    refresh_legal()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if event.type == pygame.VIDEORESIZE and not fullscreen:
                base_w = max(min_window_w, event.w)
                base_h = max(min_window_h, event.h)
                apply_display_mode()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                if event.key == pygame.K_F11:
                    fullscreen = not fullscreen
                    apply_display_mode()
                if event.key == pygame.K_SPACE:
                    paused = not paused
                    if paused and ai_future is not None:
                        ai_future.cancel()
                        ai_future = None
                        ai_for_key = None
                if event.key == pygame.K_r:
                    state = State.initial()
                    state_stack = [state]
                    redo_stack = []
                    selected = None
                    refresh_legal()
                    ai_error = None
                    paused = False
                    stats_logged = False
                    if ai_future is not None:
                        ai_future.cancel()
                        ai_future = None
                        ai_for_key = None
                if event.key == pygame.K_n:
                    config = _choose_side_screen(screen, clock, assets)
                    ai_vs_ai_mode = config.attacker_mode != "human" and config.defender_mode != "human"
                    ai_move_count = 0
                    state = State.initial()
                    state_stack = [state]
                    redo_stack = []
                    selected = None
                    refresh_legal()
                    ai_error = None
                    paused = False
                    stats_logged = False
                    if ai_future is not None:
                        ai_future.cancel()
                        ai_future = None
                        ai_for_key = None
                if event.key == pygame.K_LEFT:
                    if len(state_stack) > 1:
                        prev = state_stack.pop()
                        redo_stack.append(prev)
                        state = state_stack[-1]
                        selected = None
                        refresh_legal()
                        ai_error = None
                        if ai_future is not None:
                            ai_future.cancel()
                            ai_future = None
                            ai_for_key = None
                if event.key == pygame.K_RIGHT:
                    if len(redo_stack) > 0:
                        next_state = redo_stack.pop()
                        state_stack.append(next_state)
                        state = next_state
                        selected = None
                        refresh_legal()
                        ai_error = None
                        if ai_future is not None:
                            ai_future.cancel()
                            ai_future = None
                            ai_for_key = None

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if pause_rect.collidepoint(event.pos):
                    paused = not paused
                    if paused and ai_future is not None:
                        ai_future.cancel()
                        ai_future = None
                        ai_for_key = None
                    continue
                if undo_rect.collidepoint(event.pos):
                    if len(state_stack) > 1:
                        state_stack.pop()
                        state = state_stack[-1]
                        selected = None
                        refresh_legal()
                        ai_error = None
                        if ai_future is not None:
                            ai_future.cancel()
                            ai_future = None
                            ai_for_key = None
                    continue
                if TERMINAL(state):
                    continue
                if not _is_human_turn(state.player, config):
                    continue
                sq = _mouse_to_square(origin_x, origin_y, cell, event.pos[0], event.pos[1])
                if sq is None:
                    continue
                piece = state.board[sq[0]][sq[1]]
                if selected is None:
                    if piece != ".":
                        belongs = (piece == "B" and state.player == "B") or (piece in ("W", "K") and state.player == "W")
                        if belongs:
                            selected = sq
                            refresh_legal()
                    continue

                if sq == selected:
                    selected = None
                    refresh_legal()
                    continue

                if sq in legal_dsts:
                    chosen = next(a for a in legal_from_selected if a.dst == sq)
                    state = RESULT(state, chosen)
                    state_stack.append(state)
                    redo_stack.clear()
                    selected = None
                    refresh_legal()
                    continue

                if piece != ".":
                    belongs = (piece == "B" and state.player == "B") or (piece in ("W", "K") and state.player == "W")
                    if belongs:
                        selected = sq
                        refresh_legal()
                    else:
                        selected = None
                        refresh_legal()

        if assets.bg_main is not None:
            screen.blit(assets.bg_main, (0, 0))
            game_veil = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
            game_veil.fill((8, 10, 18, 95))
            screen.blit(game_veil, (0, 0))
        else:
            screen.fill((18, 18, 22))

        _render_board(screen, font, state, assets, origin_x, origin_y, cell, selected, legal_dsts)
        _render_rhs_panel(
            screen,
            state,
            config,
            panel_rect,
            pause_rect,
            undo_rect,
            cell,
            ai_turn=ai_turn,
            ai_future=ai_future,
            paused=paused,
            ai_error=ai_error,
            can_undo=len(state_stack) > 1,
        )

        pygame.display.flip()
        clock.tick(60)

        # If game ended in AI vs AI, log stats only once
        if ai_vs_ai_mode and TERMINAL(state) and not stats_logged:
            stats = get_and_reset_counters()
            winner = UTILITY(state)
            winner_str = "Draw"
            if winner == 1:
                winner_str = "Defenders (White)"
            elif winner == -1:
                winner_str = "Attackers (Black)"
            log_entry = {
                "timestamp": datetime.datetime.now().isoformat(),
                "moves": ai_move_count,
                "winner": winner_str,
                "attacker_player": config.attacker_mode,
                "defender_player": config.defender_mode,
                "BEST_MOVE_calls": stats.get("BEST_MOVE", 0),
                "MINIMAX_AB_calls": stats.get("MINIMAX_AB", 0),
                "ACTIONS_calls": stats.get("ACTIONS", 0),
            }
            log_line = str(log_entry) + "\n"
            log_dir = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "doc"))
            os.makedirs(log_dir, exist_ok=True)
            log_path = os.path.join(log_dir, "ai_vs_ai_history.txt")
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(log_line)
            ai_move_count = 0  # Reset for next game
            stats_logged = True

    executor.shutdown(wait=False, cancel_futures=True)
    pygame.quit()


if __name__ == "__main__":
    main()
