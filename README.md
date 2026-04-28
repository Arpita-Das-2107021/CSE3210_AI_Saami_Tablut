# CSE3210_AI_Saami_Tablut

# Saami Tablut AI

This project is an implementation of the Saami Tablut board game along with AI agents developed for our Artificial Intelligence Lab course at KUET.

The main goal was not just to build the game, but to experiment with different AI techniques and see how they perform under constraints like time and branching complexity.

---

## About the Game

Saami Tablut is an asymmetric strategy game played on a 9×9 board.

There are two sides:

* Attackers (Black) → try to capture the King
* Defenders (White) → try to help the King escape to a corner

Unlike chess, both sides have completely different objectives, which makes the decision-making more interesting.

Pieces move like rooks (only straight lines), and captures happen by surrounding a piece between two enemies.

The King has special rules:

* Needs 4 sides to be captured on the throne
* 3 sides near the throne
* Otherwise captured like a normal piece

Game ends when:

* King reaches a corner → defenders win
* King is captured → attackers win
* No moves or repetition → draw

---

## What We Implemented

We implemented two main AI approaches and compared them.

### 1. Minimax (with improvements)

Basic minimax alone was too slow, so we added:

* Alpha-beta pruning → cuts unnecessary branches
* Move ordering → better pruning efficiency
* Beam search → only consider top-k moves
* Iterative deepening → works within time limits

We also designed a heuristic evaluation function based on:

* Piece count (material advantage)
* King mobility
* Distance to escape
* Surround/block patterns
* Immediate win/loss situations

---

### 2. Monte Carlo Tree Search (MCTS)

Instead of searching deeply, MCTS simulates many games.

We used:

* UCB for balancing exploration vs exploitation
* Heuristic-guided rollouts (not purely random)
* ε-greedy move selection
* Root initialization using heuristics

This made MCTS more stable compared to naive random simulation.

---

### 3. Some Practical Fixes

The game has a high branching factor, so we had to optimize:

* Limited number of moves (beam search)
* Fixed time per move
* Quick checks for immediate win/loss
* Ran AI in a separate thread to avoid UI freezing

---

## What We Observed

* Minimax is better in short, tactical situations
* MCTS performs better when given more time
* At higher time limits, both tend to result in more draws

Main takeaway:

> No single method works best in all cases. A hybrid approach would likely perform better.

---

## Authors

* Arpita Das (2107021)
* Md Jubair Husain (2107029)

CSE, KUET


