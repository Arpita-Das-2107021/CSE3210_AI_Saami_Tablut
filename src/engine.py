
import math
import random
import time

SIZE = 9
THRONE = (4, 4)
DIRS = ((-1, 0), (1, 0), (0, -1), (0, 1))

CITADELS = frozenset(
    {
        (3, 0),
        (4, 0),
        (5, 0),
        (4, 1),
        (0, 3),
        (0, 4),
        (0, 5),
        (1, 4),
        (3, 8),
        (4, 8),
        (5, 8),
        (4, 7),
        (8, 3),
        (8, 4),
        (8, 5),
        (7, 4),
    }
)

NON_HOSTILE_CITADELS_FOR_CAPTURE = frozenset({(4, 0), (0, 4), (8, 4), (4, 8)})
HOSTILE_CITADELS_FOR_CAPTURE = frozenset(CITADELS - NON_HOSTILE_CITADELS_FOR_CAPTURE)

ESCAPE_EDGES = frozenset({(r, c) for r in range(SIZE) for c in range(SIZE) if r in (0, 8) or c in (0, 8)})

DEFAULT_MOVE_TIME_S = 1
MAX_DEPTH = 7
BEAM_WIDTH = 28


class Action:
    def __init__(self, src, dst):
        self.src = src
        self.dst = dst

    def __eq__(self, other):
        if not isinstance(other, Action):
            return NotImplemented
        return self.src == other.src and self.dst == other.dst

    def __hash__(self):
        return hash((self.src, self.dst))


class State:
    def __init__(self, board, player, history=()):
        self.board = board
        self.player = player
        self.history = history

    @staticmethod
    def initial(player="B"):
        board = _initial_board()
        key = _board_key(board, player)
        return State(board=board, player=player, history=(key,))

    @property
    def key(self):
        return _board_key(self.board, self.player)

    def piece_at(self, pos):
        return self.board[pos[0]][pos[1]]

    def king_pos(self):
        for r in range(SIZE):
            for c in range(SIZE):
                if self.board[r][c] == "K":
                    return (r, c)
        return None

    def with_board_and_player(self, board, player, *, history):
        return State(board=board, player=player, history=history)


def _in_bounds(p):
    return 0 <= p[0] < SIZE and 0 <= p[1] < SIZE


def _add(a, b):
    return (a[0] + b[0], a[1] + b[1])


def _other(player):
    return "W" if player == "B" else "B"


def _initial_board():
    b = [["." for _ in range(SIZE)] for _ in range(SIZE)]
    b[THRONE[0]][THRONE[1]] = "K"
    for r, c in ((2, 4), (3, 4), (5, 4), (6, 4), (4, 2), (4, 3), (4, 5), (4, 6)):
        b[r][c] = "W"
    for r, c in CITADELS:
        b[r][c] = "B"
    return tuple(tuple(row) for row in b)


def _board_key(board, player):
    flat = "".join("".join(row) for row in board)
    return f"{player}|{flat}"


def _belongs(piece, player):
    if player == "B":
        return piece == "B"
    return piece in ("W", "K")



def _can_enter(src, dst, state):
    if state.board[dst[0]][dst[1]] != ".":
        return False
    if dst in CITADELS and src not in CITADELS:
        return False
    if src in CITADELS and dst in CITADELS:
        if src[0] == dst[0] and abs(src[1] - dst[1]) > 5:
            return False
        if src[1] == dst[1] and abs(src[0] - dst[0]) > 5:
            return False
    return True


def _path_clear(src, dst, state):
    if src[0] != dst[0] and src[1] != dst[1]:
        return False
    if src == dst:
        return False
    dr = 0 if src[0] == dst[0] else (1 if dst[0] > src[0] else -1)
    dc = 0 if src[1] == dst[1] else (1 if dst[1] > src[1] else -1)
    cur = (src[0] + dr, src[1] + dc)
    while cur != dst:
        cell = state.board[cur[0]][cur[1]]
        if cell != ".":
            return False
        if cur in CITADELS and src not in CITADELS:
            return False
        cur = (cur[0] + dr, cur[1] + dc)
    return True


_COUNTERS = {
    'BEST_MOVE': 0,
    'MINIMAX_AB': 0,
    'ACTIONS': 0,
}


def get_and_reset_counters():
    global _COUNTERS
    stats = _COUNTERS.copy()
    for k in _COUNTERS:
        _COUNTERS[k] = 0
    return stats


def ACTIONS(state):
    _COUNTERS['ACTIONS'] += 1
    actions = []
    for r in range(SIZE):
        for c in range(SIZE):
            src = (r, c)
            piece = state.board[r][c]
            if piece == "." or piece == "T":
                continue
            if not _belongs(piece, state.player):
                continue
            for dr, dc in DIRS:
                cur = (r + dr, c + dc)
                while _in_bounds(cur):
                    cell = state.board[cur[0]][cur[1]]
                    if cell != ".":
                        break
                    if cur in CITADELS and src not in CITADELS:
                        break
                    if _can_enter(src, cur, state) and _path_clear(src, cur, state):
                        actions.append(Action(src=src, dst=cur))
                    cur = (cur[0] + dr, cur[1] + dc)
    return actions


def _apply_move(board, action):
    sr, sc = action.src
    dr, dc = action.dst
    piece = board[sr][sc]
    board[sr][sc] = "T" if (sr, sc) == THRONE and piece == "K" else "."
    board[dr][dc] = piece


def _is_hostile_square_for_capture(pos):
    if pos == THRONE:
        return True
    if pos in HOSTILE_CITADELS_FOR_CAPTURE:
        return True
    return False


def _can_capture_partner(moving_player, partner_piece, partner_pos, victim, board):
    if moving_player == "W":
        if partner_piece in ("W", "K", "T"):
            return True
        if _is_hostile_square_for_capture(partner_pos):
            return True
        return False
    if partner_piece == "B":
        return True
    if partner_piece == "T":
        return True
    if partner_pos == THRONE:
        return True
    if partner_pos in CITADELS:
        return True
    return False


def _capture_non_king(moving_player, dst, board):
    captured = False
    dr, dc = dst
    for d in DIRS:
        adj = _add(dst, d)
        beyond = _add(adj, d)
        if not _in_bounds(adj) or not _in_bounds(beyond):
            continue
        victim = board[adj[0]][adj[1]]
        if victim == "." or victim == "T" or victim == "K":
            continue
        if moving_player == "W" and victim != "B":
            continue
        if moving_player == "B" and victim != "W":
            continue
        partner_piece = board[beyond[0]][beyond[1]]
        if _can_capture_partner(moving_player, partner_piece, beyond, victim, board):
            board[adj[0]][adj[1]] = "."
            captured = True
    return captured


def _king_capture_requirements(kp):
    if kp == THRONE:
        return {(3, 4), (5, 4), (4, 3), (4, 5)}
    if kp == (3, 4):
        return {(2, 4), (3, 3), (3, 5)}
    if kp == (5, 4):
        return {(6, 4), (5, 3), (5, 5)}
    if kp == (4, 3):
        return {(4, 2), (3, 3), (5, 3)}
    if kp == (4, 5):
        return {(4, 6), (3, 5), (5, 5)}
    return None


def _capture_king_if_applicable(dst, board):
    kp = None
    for d in DIRS:
        adj = _add(dst, d)
        if _in_bounds(adj) and board[adj[0]][adj[1]] == "K":
            kp = adj
            break
    if kp is None:
        return False

    req = _king_capture_requirements(kp)
    if req is not None:
        if all(board[p[0]][p[1]] == "B" for p in req):
            board[kp[0]][kp[1]] = "."
            return True
        return False

    for d in DIRS:
        a = _add(kp, d)
        b = _add(kp, (-d[0], -d[1]))
        if not _in_bounds(a) or not _in_bounds(b):
            continue
        if board[a[0]][a[1]] != "B":
            continue
        if board[b[0]][b[1]] == "B" or b in CITADELS or b == THRONE:
            board[kp[0]][kp[1]] = "."
            return True
    return False


def RESULT(state, action):
    board = [list(row) for row in state.board]
    mover = state.player

    if not _belongs(state.board[action.src[0]][action.src[1]], mover):
        raise ValueError("Illegal move: wrong piece")
    if not _path_clear(action.src, action.dst, state):
        raise ValueError("Illegal move: blocked")
    if not _can_enter(action.src, action.dst, state):
        raise ValueError("Illegal move: cannot enter")

    _apply_move(board, action)

    captured = _capture_non_king(mover, action.dst, board)
    king_captured = False
    if mover == "B":
        king_captured = _capture_king_if_applicable(action.dst, board)

    next_player = _other(mover)
    next_board = tuple(tuple(row) for row in board)
    key = _board_key(next_board, next_player)
    if captured or king_captured:
        next_history = (key,)
    else:
        next_history = state.history + (key,)
    return state.with_board_and_player(next_board, next_player, history=next_history)


def _king_on_edge(state):
    kp = state.king_pos()
    if kp is None:
        return False
    return kp in ESCAPE_EDGES


def TERMINAL(state):
    if state.king_pos() is None:
        return True
    if _king_on_edge(state):
        return True
    if state.history.count(state.key) >= 3:
        return True
    if not ACTIONS(state):
        return True
    return False


def UTILITY(state):
    if state.king_pos() is None:
        return -1
    if _king_on_edge(state):
        return 1
    if state.history.count(state.key) >= 3:
        return 0
    if not ACTIONS(state):
        return -1 if state.player == "W" else 1
    return 0


def _king_distance_to_edge(state):
    kp = state.king_pos()
    if kp is None:
        return 99
    r, c = kp
    return min(r, SIZE - 1 - r, c, SIZE - 1 - c)


def _king_open_lanes(state):
    kp = state.king_pos()
    if kp is None:
        return 0
    lanes = 0
    for d in DIRS:
        cur = _add(kp, d)
        ok = True
        while _in_bounds(cur):
            cell = state.board[cur[0]][cur[1]]
            if cell == "B":
                ok = False
                break
            if cell != ".":
                ok = False
                break
            if cur in ESCAPE_EDGES:
                break
            cur = _add(cur, d)
        if ok and _in_bounds(cur) and cur in ESCAPE_EDGES:
            lanes += 1
    return lanes


def _king_mobility(state):
    kp = state.king_pos()
    if kp is None:
        return 0
    tmp = State(board=state.board, player="W", history=())
    return sum(1 for a in ACTIONS(tmp) if a.src == kp)


def _count(board, piece):
    return sum(1 for r in range(SIZE) for c in range(SIZE) if board[r][c] == piece)


def _has_immediate_win_for_player(state, player):
    probe = state if state.player == player else State(board=state.board, player=player, history=state.history)
    for a in ACTIONS(probe):
        s2 = RESULT(probe, a)
        if TERMINAL(s2):
            u = UTILITY(s2)
            if (player == "W" and u == 1) or (player == "B" and u == -1):
                return True
    return False


def _winning_actions_for_current_player(state):
    wins = []
    player = state.player
    for a in ACTIONS(state):
        s2 = RESULT(state, a)
        if TERMINAL(s2):
            u = UTILITY(s2)
            if (player == "W" and u == 1) or (player == "B" and u == -1):
                wins.append(a)
    return wins


def heuristic(state):
    if state.king_pos() is None:
        return -1e9
    if _king_on_edge(state):
        return 1e9
    if _has_immediate_win_for_player(state, state.player):
        return 8e8 if state.player == "W" else -8e8
    opp = _other(state.player)
    if _has_immediate_win_for_player(state, opp):
        return 7e8 if opp == "W" else -7e8

    whites = _count(state.board, "W")
    blacks = _count(state.board, "B")
    material = 20.0 * whites - 10.0 * blacks + 1000.0

    lanes = _king_open_lanes(state)
    dist = _king_distance_to_edge(state)
    mobility = _king_mobility(state)

    adj_black = 0
    kp = state.king_pos()
    if kp is not None:
        for d in DIRS:
            p = _add(kp, d)
            if _in_bounds(p) and state.board[p[0]][p[1]] == "B":
                adj_black += 1

    rhombus = ((2, 2), (2, 6), (6, 2), (6, 6))
    rhombus_black = sum(1 for p in rhombus if state.board[p[0]][p[1]] == "B")

    phase = (25.0 - float(whites + blacks + 1)) / 25.0
    freedom_w = 3.5 * (1.0 + 0.7 * phase)
    blockade_w = 0.9

    freedom = 25.0 * lanes - 5.0 * dist
    if lanes >= 2:
        freedom += 150.0
    blockade = 2.0 * mobility + 10.0 * adj_black + 18.0 * rhombus_black

    return material + freedom_w * freedom - blockade_w * blockade


def _order_actions(state, actions):
    scored = []
    for a in actions:
        s2 = _result_no_history(state, a)
        v = heuristic(s2)
        scored.append((v, a))
    reverse = state.player == "W"
    scored.sort(key=lambda t: t[0], reverse=reverse)
    return [a for _, a in scored[:BEAM_WIDTH]]


def _result_no_history(state, action):
    board = [list(row) for row in state.board]
    mover = state.player
    _apply_move(board, action)
    _capture_non_king(mover, action.dst, board)
    if mover == "B":
        _capture_king_if_applicable(action.dst, board)
    next_player = _other(mover)
    next_board = tuple(tuple(row) for row in board)
    return State(board=next_board, player=next_player, history=())


def _minimax_ab(state, depth, alpha, beta, *, deadline, tt):
    _COUNTERS['MINIMAX_AB'] += 1
    if time.time() >= deadline:
        return heuristic(state)
    if TERMINAL(state):
        return float(UTILITY(state)) * 1e8
    if depth <= 0:
        return heuristic(state)

    key = (state.key, depth)
    if key in tt:
        return tt[key]

    acts = ACTIONS(state)
    if not acts:
        val = float(UTILITY(state)) * 1e8
        tt[key] = val
        return val

    acts = _order_actions(state, acts)

    if state.player == "W":
        value = -math.inf
        for a in acts:
            value = max(value, _minimax_ab(_result_no_history(state, a), depth - 1, alpha, beta, deadline=deadline, tt=tt))
            alpha = max(alpha, value)
            if alpha >= beta:
                break
    else:
        value = math.inf
        for a in acts:
            value = min(value, _minimax_ab(_result_no_history(state, a), depth - 1, alpha, beta, deadline=deadline, tt=tt))
            beta = min(beta, value)
            if alpha >= beta:
                break

    tt[key] = value
    return value


def _best_move_minimax(state, *, time_limit_s=DEFAULT_MOVE_TIME_S, max_depth=MAX_DEPTH):
    if TERMINAL(state):
        raise ValueError("State is terminal")
    acts = ACTIONS(state)
    if not acts:
        raise ValueError("No legal moves")

    deadline = time.time() + max(0.05, time_limit_s)
    best = acts[0]
    tt = {}

    for depth in range(1, max_depth + 1):
        if time.time() >= deadline:
            break
        ordered = _order_actions(state, acts)
        if state.player == "W":
            best_val = -math.inf
            for a in ordered:
                v = _minimax_ab(_result_no_history(state, a), depth - 1, -math.inf, math.inf, deadline=deadline, tt=tt)
                if v > best_val:
                    best_val = v
                    best = a
        else:
            best_val = math.inf
            for a in ordered:
                v = _minimax_ab(_result_no_history(state, a), depth - 1, -math.inf, math.inf, deadline=deadline, tt=tt)
                if v < best_val:
                    best_val = v
                    best = a
    return best


def _rollout_policy_action(state, actions):
    # 1) If current player can win immediately, always take it.
    win_now = _winning_actions_for_current_player(state)
    if win_now:
        return random.choice(win_now)

    # 2) Avoid handing opponent an immediate winning reply when alternatives exist.
    safe_actions = []
    for a in actions:
        s2 = RESULT(state, a)
        if not _has_immediate_win_for_player(s2, s2.player):
            safe_actions.append(a)
    pool = safe_actions if safe_actions else actions

    # 3) Heuristic-guided epsilon-greedy pick from top moves.
    ordered = _order_actions(state, pool)
    top_k = ordered[: min(4, len(ordered))]
    if not top_k:
        return random.choice(actions)
    if random.random() < 0.70:
        return top_k[0]
    return random.choice(top_k)


def _rollout_value(state, *, root_player, rollout_depth):
    cur = state
    for _ in range(max(1, rollout_depth)):
        if TERMINAL(cur):
            break
        acts = ACTIONS(cur)
        if not acts:
            break
        cur = RESULT(cur, _rollout_policy_action(cur, acts))

    if TERMINAL(cur):
        u = UTILITY(cur)
        return float(u) if root_player == "W" else float(-u)

    # Light heuristic fallback when rollout stops early.
    h = heuristic(cur)
    h = max(-1.0, min(1.0, h / 6000.0))
    return h if root_player == "W" else -h


def monte_carlo_move(state, *, time_limit_s=DEFAULT_MOVE_TIME_S, max_depth=MAX_DEPTH):
    if TERMINAL(state):
        raise ValueError("State is terminal")
    acts = ACTIONS(state)
    if not acts:
        raise ValueError("No legal moves")
    root_win_now = _winning_actions_for_current_player(state)
    if root_win_now:
        return root_win_now[0]

    root_player = state.player
    deadline = time.time() + max(0.05, time_limit_s)

    child_state = {a: RESULT(state, a) for a in acts}
    visits = {a: 1 for a in acts}
    total_value = {a: 0.0 for a in acts}
    total_rollouts = len(acts)
    explore_c = 1.05
    rollout_depth = max(6, max_depth + 2)

    # Prior bias from static heuristic to reduce cold-start randomness.
    for a in acts:
        h = heuristic(child_state[a])
        h = max(-1.0, min(1.0, h / 6000.0))
        total_value[a] = h if root_player == "W" else -h

    while time.time() < deadline:
        log_n = math.log(max(1, total_rollouts))
        best_ucb = -math.inf
        chosen = acts[0]
        for a in acts:
            n = visits[a]
            if n == 0:
                ucb = math.inf
            else:
                mean = total_value[a] / n
                ucb = mean + explore_c * math.sqrt(log_n / n)
            if ucb > best_ucb:
                best_ucb = ucb
                chosen = a

        v = _rollout_value(child_state[chosen], root_player=root_player, rollout_depth=rollout_depth)
        visits[chosen] += 1
        total_value[chosen] += v
        total_rollouts += 1

    best = max(acts, key=lambda a: (total_value[a] / visits[a]) if visits[a] > 0 else -math.inf)
    return best


def BEST_MOVE(state, *, agent="minimax", time_limit_s=DEFAULT_MOVE_TIME_S, max_depth=MAX_DEPTH):
    _COUNTERS['BEST_MOVE'] += 1
    if agent == "minimax":
        return _best_move_minimax(state, time_limit_s=time_limit_s, max_depth=max_depth)
    if agent == "monte_carlo":
        return monte_carlo_move(state, time_limit_s=time_limit_s, max_depth=max_depth)
    raise ValueError(f"Unknown agent '{agent}'. Expected 'minimax' or 'monte_carlo'.")


def hybrid_move(state, *, time_limit_s=DEFAULT_MOVE_TIME_S, max_depth=MAX_DEPTH):
    if random.random() < 0.5:
        return BEST_MOVE(state, agent="minimax", time_limit_s=time_limit_s, max_depth=max_depth)
    else:
        return BEST_MOVE(state, agent="monte_carlo", time_limit_s=time_limit_s, max_depth=max_depth)
