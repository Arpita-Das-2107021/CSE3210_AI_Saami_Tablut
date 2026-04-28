from __future__ import annotations

import argparse
import csv
import json
import random
import statistics
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from engine import BEST_MOVE, RESULT, State, TERMINAL, UTILITY  # noqa: E402


Agent = str


@dataclass(frozen=True)
class GameRecord:
    budget_s: float
    game_index: int
    black_agent: Agent
    white_agent: Agent
    utility: int
    winner: str
    plies: int
    minimax_outcome: str
    monte_carlo_outcome: str
    minimax_avg_move_s: float
    monte_carlo_avg_move_s: float


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Evaluate Minimax vs Monte Carlo on Tablut")
    p.add_argument(
        "--time-budgets",
        type=str,
        default="0.03,0.05,0.10",
        help="Comma-separated per-move budgets in seconds (e.g. 0.05,0.1,0.2)",
    )
    p.add_argument(
        "--rounds",
        type=int,
        default=1,
        help="Each round runs 2 games per budget: color-swapped Minimax vs Monte Carlo",
    )
    p.add_argument("--max-depth", type=int, default=4, help="Search depth cap passed to BEST_MOVE")
    p.add_argument("--max-plies", type=int, default=160, help="Forced draw at this ply limit")
    p.add_argument("--seed", type=int, default=7, help="Random seed for reproducibility")
    p.add_argument(
        "--out-dir",
        type=Path,
        default=Path("doc/report/results"),
        help="Directory where CSV/JSON outputs are written",
    )
    return p.parse_args()


def _mean(values: list[float]) -> float:
    return float(statistics.fmean(values)) if values else 0.0


def _p95(values: list[float]) -> float:
    if not values:
        return 0.0
    if len(values) == 1:
        return values[0]
    return float(statistics.quantiles(values, n=20, method="inclusive")[18])


def _winner_from_utility(u: int) -> str:
    if u == -1:
        return "black"
    if u == 1:
        return "white"
    return "draw"


def _agent_outcomes(black_agent: Agent, white_agent: Agent, utility: int) -> tuple[str, str]:
    winner = _winner_from_utility(utility)
    if winner == "draw":
        return "draw", "draw"
    black_outcome = "win" if winner == "black" else "loss"
    white_outcome = "win" if winner == "white" else "loss"

    mm_outcome = black_outcome if black_agent == "minimax" else white_outcome
    mc_outcome = black_outcome if black_agent == "monte_carlo" else white_outcome
    return mm_outcome, mc_outcome


def play_one_game(
    *,
    black_agent: Agent,
    white_agent: Agent,
    budget_s: float,
    max_depth: int,
    max_plies: int,
) -> GameRecord:
    state = State.initial()
    plies = 0

    move_times: dict[Agent, list[float]] = {
        "minimax": [],
        "monte_carlo": [],
    }

    while not TERMINAL(state) and plies < max_plies:
        agent = black_agent if state.player == "B" else white_agent
        t0 = time.perf_counter()
        action = BEST_MOVE(state, agent=agent, time_limit_s=budget_s, max_depth=max_depth)
        dt = time.perf_counter() - t0
        move_times[agent].append(dt)
        state = RESULT(state, action)
        plies += 1

    utility = UTILITY(state) if TERMINAL(state) else 0
    winner = _winner_from_utility(utility)
    mm_outcome, mc_outcome = _agent_outcomes(black_agent, white_agent, utility)

    return GameRecord(
        budget_s=budget_s,
        game_index=-1,
        black_agent=black_agent,
        white_agent=white_agent,
        utility=utility,
        winner=winner,
        plies=plies,
        minimax_outcome=mm_outcome,
        monte_carlo_outcome=mc_outcome,
        minimax_avg_move_s=_mean(move_times["minimax"]),
        monte_carlo_avg_move_s=_mean(move_times["monte_carlo"]),
    )


def write_game_csv(path: Path, games: list[GameRecord]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "budget_s",
                "game_index",
                "black_agent",
                "white_agent",
                "utility",
                "winner",
                "plies",
                "minimax_outcome",
                "monte_carlo_outcome",
                "minimax_avg_move_s",
                "monte_carlo_avg_move_s",
            ]
        )
        for g in games:
            writer.writerow(
                [
                    f"{g.budget_s:.3f}",
                    g.game_index,
                    g.black_agent,
                    g.white_agent,
                    g.utility,
                    g.winner,
                    g.plies,
                    g.minimax_outcome,
                    g.monte_carlo_outcome,
                    f"{g.minimax_avg_move_s:.6f}",
                    f"{g.monte_carlo_avg_move_s:.6f}",
                ]
            )


def summarize_by_budget(games: list[GameRecord]) -> list[dict[str, float | int]]:
    budgets = sorted({g.budget_s for g in games})
    rows: list[dict[str, float | int]] = []
    for b in budgets:
        bucket = [g for g in games if g.budget_s == b]
        total = len(bucket)
        mm_wins = sum(1 for g in bucket if g.minimax_outcome == "win")
        mc_wins = sum(1 for g in bucket if g.monte_carlo_outcome == "win")
        draws = sum(1 for g in bucket if g.minimax_outcome == "draw")

        mm_move_times = [g.minimax_avg_move_s for g in bucket if g.minimax_avg_move_s > 0]
        mc_move_times = [g.monte_carlo_avg_move_s for g in bucket if g.monte_carlo_avg_move_s > 0]
        plies = [g.plies for g in bucket]

        rows.append(
            {
                "budget_s": b,
                "games": total,
                "minimax_wins": mm_wins,
                "monte_carlo_wins": mc_wins,
                "draws": draws,
                "minimax_win_rate_pct": 100.0 * mm_wins / total if total else 0.0,
                "monte_carlo_win_rate_pct": 100.0 * mc_wins / total if total else 0.0,
                "draw_rate_pct": 100.0 * draws / total if total else 0.0,
                "avg_plies": _mean([float(p) for p in plies]),
                "minimax_avg_move_s": _mean(mm_move_times),
                "monte_carlo_avg_move_s": _mean(mc_move_times),
                "minimax_p95_move_s": _p95(mm_move_times),
                "monte_carlo_p95_move_s": _p95(mc_move_times),
            }
        )
    return rows


def write_summary_csv(path: Path, rows: list[dict[str, float | int]]) -> None:
    fields = [
        "budget_s",
        "games",
        "minimax_wins",
        "monte_carlo_wins",
        "draws",
        "minimax_win_rate_pct",
        "monte_carlo_win_rate_pct",
        "draw_rate_pct",
        "avg_plies",
        "minimax_avg_move_s",
        "monte_carlo_avg_move_s",
        "minimax_p95_move_s",
        "monte_carlo_p95_move_s",
    ]
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for row in rows:
            out = dict(row)
            out["budget_s"] = f"{float(row['budget_s']):.3f}"
            out["minimax_win_rate_pct"] = f"{float(row['minimax_win_rate_pct']):.2f}"
            out["monte_carlo_win_rate_pct"] = f"{float(row['monte_carlo_win_rate_pct']):.2f}"
            out["draw_rate_pct"] = f"{float(row['draw_rate_pct']):.2f}"
            out["avg_plies"] = f"{float(row['avg_plies']):.2f}"
            out["minimax_avg_move_s"] = f"{float(row['minimax_avg_move_s']):.6f}"
            out["monte_carlo_avg_move_s"] = f"{float(row['monte_carlo_avg_move_s']):.6f}"
            out["minimax_p95_move_s"] = f"{float(row['minimax_p95_move_s']):.6f}"
            out["monte_carlo_p95_move_s"] = f"{float(row['monte_carlo_p95_move_s']):.6f}"
            w.writerow(out)


def write_summary_json(path: Path, *, meta: dict, budget_rows: list[dict[str, float | int]]) -> None:
    payload = {"meta": meta, "summary_by_budget": budget_rows}
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def build_latex_table(rows: list[dict[str, float | int]]) -> str:
    lines = []
    lines.append("\\begin{tabular}{rrrrrr}")
    lines.append("\\toprule")
    lines.append("Time/Move (s) & Games & Minimax Win\\% & Monte Carlo Win\\% & Draw\\% & Avg Plies \\\\")
    lines.append("\\midrule")
    for r in rows:
        lines.append(
            f"{float(r['budget_s']):.2f} & {int(r['games'])} & "
            f"{float(r['minimax_win_rate_pct']):.1f} & {float(r['monte_carlo_win_rate_pct']):.1f} & "
            f"{float(r['draw_rate_pct']):.1f} & {float(r['avg_plies']):.1f} \\\\"
        )
    lines.append("\\bottomrule")
    lines.append("\\end{tabular}")
    return "\n".join(lines)


def main() -> None:
    args = parse_args()
    random.seed(args.seed)

    budgets = [float(x.strip()) for x in args.time_budgets.split(",") if x.strip()]
    if not budgets:
        raise ValueError("No valid time budget provided.")

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = args.out_dir / ts
    out_dir.mkdir(parents=True, exist_ok=True)

    all_games: list[GameRecord] = []
    game_index = 1
    for budget in budgets:
        for _ in range(args.rounds):
            # Color-balanced pair: game A and B are swapped colors.
            pair = [("minimax", "monte_carlo"), ("monte_carlo", "minimax")]
            random.shuffle(pair)
            for black_agent, white_agent in pair:
                rec = play_one_game(
                    black_agent=black_agent,
                    white_agent=white_agent,
                    budget_s=budget,
                    max_depth=args.max_depth,
                    max_plies=args.max_plies,
                )
                all_games.append(
                    GameRecord(
                        budget_s=rec.budget_s,
                        game_index=game_index,
                        black_agent=rec.black_agent,
                        white_agent=rec.white_agent,
                        utility=rec.utility,
                        winner=rec.winner,
                        plies=rec.plies,
                        minimax_outcome=rec.minimax_outcome,
                        monte_carlo_outcome=rec.monte_carlo_outcome,
                        minimax_avg_move_s=rec.minimax_avg_move_s,
                        monte_carlo_avg_move_s=rec.monte_carlo_avg_move_s,
                    )
                )
                game_index += 1

    budget_rows = summarize_by_budget(all_games)

    games_csv = out_dir / "games.csv"
    summary_csv = out_dir / "summary_by_budget.csv"
    summary_json = out_dir / "summary.json"
    latex_table_txt = out_dir / "latex_table.txt"

    write_game_csv(games_csv, all_games)
    write_summary_csv(summary_csv, budget_rows)
    write_summary_json(
        summary_json,
        meta={
            "generated_at": datetime.now().isoformat(),
            "seed": args.seed,
            "budgets": budgets,
            "rounds": args.rounds,
            "max_depth": args.max_depth,
            "max_plies": args.max_plies,
            "protocol": "Minimax vs MonteCarlo with color-swapped paired games per round",
        },
        budget_rows=budget_rows,
    )
    latex_table_txt.write_text(build_latex_table(budget_rows), encoding="utf-8")

    print(f"Output directory: {out_dir}")
    print(f"- {games_csv}")
    print(f"- {summary_csv}")
    print(f"- {summary_json}")
    print(f"- {latex_table_txt}")


if __name__ == "__main__":
    main()

