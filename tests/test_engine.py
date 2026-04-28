from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from engine import (
    ACTIONS,
    BEST_MOVE,
    CITADELS,
    HOSTILE_CITADELS_FOR_CAPTURE,
    NON_HOSTILE_CITADELS_FOR_CAPTURE,
    RESULT,
    SIZE,
    THRONE,
    Action,
    State,
    UTILITY,
)


def _count(board: tuple[tuple[str, ...], ...], piece: str) -> int:
    return sum(1 for r in range(SIZE) for c in range(SIZE) if board[r][c] == piece)


def _board_key(board: tuple[tuple[str, ...], ...], player: str) -> str:
    flat = "".join("".join(row) for row in board)
    return f"{player}|{flat}"


def _make_state(board: list[list[str]], player: str) -> State:
    b = tuple(tuple(row) for row in board)
    return State(board=b, player=player, history=(_board_key(b, player),))


def test_initial_state_counts() -> None:
    s = State.initial()
    assert _count(s.board, "B") == 16
    assert _count(s.board, "W") == 8
    assert _count(s.board, "K") == 1
    assert s.player == "B"
    assert len(ACTIONS(s)) > 0


def test_king_escape_edge_win() -> None:
    board = [["." for _ in range(SIZE)] for _ in range(SIZE)]
    board[0][4] = "K"
    s = _make_state(board, player="W")
    assert UTILITY(s) == 1


def test_throne_becomes_blocker() -> None:
    board = [["." for _ in range(SIZE)] for _ in range(SIZE)]
    board[THRONE[0]][THRONE[1]] = "K"
    s = _make_state(board, player="W")
    s2 = RESULT(s, Action(src=THRONE, dst=(4, 5)))
    assert s2.board[THRONE[0]][THRONE[1]] == "T"


def test_citadel_entry_restricted() -> None:
    board = [["." for _ in range(SIZE)] for _ in range(SIZE)]
    board[4][4] = "K"
    board[4][2] = "W"
    target = next(iter(CITADELS))
    board[target[0]][target[1]] = "."
    s = _make_state(board, player="W")
    try:
        RESULT(s, Action(src=(4, 2), dst=target))
    except ValueError:
        return
    raise AssertionError("Expected citadel entry to be illegal")


def test_white_captures_black_against_hostile_citadel() -> None:
    hostile = next(iter(HOSTILE_CITADELS_FOR_CAPTURE))
    board = [["." for _ in range(SIZE)] for _ in range(SIZE)]
    board[4][4] = "K"
    r, c = hostile
    if c <= 1:
        return
    board[r][c] = "."
    board[r][c - 1] = "B"
    board[r][c - 3] = "W"
    s = _make_state(board, player="W")
    s2 = RESULT(s, Action(src=(r, c - 3), dst=(r, c - 2)))
    assert s2.board[r][c - 1] == "."


def test_white_not_capture_black_against_non_hostile_citadel() -> None:
    nh = next(iter(NON_HOSTILE_CITADELS_FOR_CAPTURE))
    board = [["." for _ in range(SIZE)] for _ in range(SIZE)]
    board[4][4] = "K"
    r, c = nh
    if c <= 1:
        return
    board[r][c] = "."
    board[r][c - 1] = "B"
    board[r][c - 3] = "W"
    s = _make_state(board, player="W")
    s2 = RESULT(s, Action(src=(r, c - 3), dst=(r, c - 2)))
    assert s2.board[r][c - 1] == "B"


def test_king_capture_adjacent_throne() -> None:
    board = [["." for _ in range(SIZE)] for _ in range(SIZE)]
    board[4][4] = "T"
    board[3][4] = "K"
    board[2][4] = "B"
    board[3][3] = "B"
    board[3][8] = "B"
    s = _make_state(board, player="B")
    s2 = RESULT(s, Action(src=(3, 8), dst=(3, 5)))
    assert s2.king_pos() is None


def test_best_move_runs() -> None:
    s = State.initial()
    a = BEST_MOVE(s, agent="minimax", time_limit_s=0.2, max_depth=3)
    assert a in ACTIONS(s)
    b = BEST_MOVE(s, agent="monte_carlo", time_limit_s=0.2, max_depth=3)
    assert b in ACTIONS(s)


def test_best_move_default_agent_runs() -> None:
    s = State.initial()
    a = BEST_MOVE(s, time_limit_s=0.2, max_depth=3)
    assert a in ACTIONS(s)


def main() -> None:
    test_initial_state_counts()
    test_king_escape_edge_win()
    test_throne_becomes_blocker()
    test_citadel_entry_restricted()
    test_white_captures_black_against_hostile_citadel()
    test_white_not_capture_black_against_non_hostile_citadel()
    test_king_capture_adjacent_throne()
    test_best_move_runs()
    test_best_move_default_agent_runs()
    print("OK")


if __name__ == "__main__":
    main()
