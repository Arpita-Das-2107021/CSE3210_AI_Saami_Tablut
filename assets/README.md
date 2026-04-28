# Saami Tablut — Asset Pack

Game-ready visual assets exported from the Saami Tablut UI design.

## Contents

```
saami-tablut-assets/
├── tiles/              512 × 512 PNG
│   ├── tile_light.png      Seamless light oak wood (board square)
│   ├── tile_dark.png       Seamless dark walnut wood (board square)
│   ├── tile_throne.png     Center throne tile with illuminated star sigil
│   └── tile_corner.png     Corner castle escape tile (red velvet + crest)
│
├── pieces/             256 × 256 PNG (transparent background)
│   ├── piece_king.png      Gold sculpted disc with crown emblem
│   ├── piece_defender.png  Ivory sculpted disc with shield emblem
│   └── piece_attacker.png  Dark iron sculpted disc with crossed swords
│
└── backgrounds/        1920 × 1080 PNG
    ├── bg_main.png         Dark medieval war room (menus / game screen)
    ├── bg_parchment.png    Aged parchment scroll (rules / dialogs)
    └── bg_wood.png         Rich wood planks (alternative table surface)
```

## Pygame quick-start

```python
import pygame
pygame.init()
screen = pygame.display.set_mode((1280, 800))

# Backgrounds — load and stretch to window
bg = pygame.image.load("backgrounds/bg_main.png").convert()
bg = pygame.transform.smoothscale(bg, screen.get_size())

# Tiles — load once, scale to your cell size
CELL = 64
tile_light  = pygame.transform.smoothscale(pygame.image.load("tiles/tile_light.png").convert(),  (CELL, CELL))
tile_dark   = pygame.transform.smoothscale(pygame.image.load("tiles/tile_dark.png").convert(),   (CELL, CELL))
tile_throne = pygame.transform.smoothscale(pygame.image.load("tiles/tile_throne.png").convert(), (CELL, CELL))
tile_corner = pygame.transform.smoothscale(pygame.image.load("tiles/tile_corner.png").convert(), (CELL, CELL))

# Pieces — keep the alpha channel!
piece_size = int(CELL * 0.85)
king     = pygame.transform.smoothscale(pygame.image.load("pieces/piece_king.png").convert_alpha(),     (piece_size, piece_size))
defender = pygame.transform.smoothscale(pygame.image.load("pieces/piece_defender.png").convert_alpha(), (piece_size, piece_size))
attacker = pygame.transform.smoothscale(pygame.image.load("pieces/piece_attacker.png").convert_alpha(), (piece_size, piece_size))

# 9x9 board layout: 0=empty, 1=attacker, 2=defender, 3=king
INITIAL = [
    [0,0,0,1,1,1,0,0,0],
    [0,0,0,0,1,0,0,0,0],
    [0,0,0,0,2,0,0,0,0],
    [1,0,0,0,2,0,0,0,1],
    [1,1,2,2,3,2,2,1,1],
    [1,0,0,0,2,0,0,0,1],
    [0,0,0,0,2,0,0,0,0],
    [0,0,0,0,1,0,0,0,0],
    [0,0,0,1,1,1,0,0,0],
]

def is_corner(r, c): return (r in (0,8)) and (c in (0,8))
def is_throne(r, c): return r == 4 and c == 4

PIECES = {1: attacker, 2: defender, 3: king}

def draw_board(surf, ox, oy):
    surf.blit(bg, (0, 0))
    for r in range(9):
        for c in range(9):
            x, y = ox + c * CELL, oy + r * CELL
            # Pick base tile
            if is_corner(r, c):
                surf.blit(tile_corner, (x, y))
            elif is_throne(r, c):
                surf.blit(tile_throne, (x, y))
            else:
                surf.blit(tile_light if (r + c) % 2 == 0 else tile_dark, (x, y))
            # Draw piece
            cell = INITIAL[r][c]
            if cell in PIECES:
                p = PIECES[cell]
                surf.blit(p, (x + (CELL - piece_size)//2, y + (CELL - piece_size)//2))

# Main loop
running = True
while running:
    for e in pygame.event.get():
        if e.type == pygame.QUIT: running = False
    draw_board(screen, ox=320, oy=100)
    pygame.display.flip()
pygame.quit()
```

## Notes & tips

- **Tile size**: 512 px is generous — `smoothscale` down to whatever your cell size is (32–96 px is typical for board games). Scaling down preserves quality; scaling up will blur.
- **Pieces**: always load with `.convert_alpha()` (not `.convert()`) so the transparent background is preserved.
- **Throne / corner tiles**: drawn the same size as a wood square — they replace the wood texture entirely. If you want the wood underneath to show through, you can also blit a wood tile first then alpha-blend a smaller throne emblem on top.
- **Backgrounds**: 16:9 (1920×1080). For other aspect ratios, either letterbox or crop — don't distort.
- **Color palette** (if you need matching UI colors):
  - Gold accent: `#D4A53C`
  - Deep wood / charcoal: `#1A130D`
  - Parchment cream: `#E8D9B8`
  - Defender ivory: `#E8DCC4`
  - Attacker iron: `#1F1A16`

## License

Generated for your Saami Tablut project — use freely in your game.
