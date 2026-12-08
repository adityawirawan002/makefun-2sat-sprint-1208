[![make.fun](https://make.fun/badge/u-bryanphan-the-64-instance-2-sat-sprint-7fea93bb.svg)](https://make.fun/c/u-bryanphan-the-64-instance-2-sat-sprint-7fea93bb)
[![rank](https://make.fun/badge/u-bryanphan-the-64-instance-2-sat-sprint-7fea93bb/adityawirawan002/makefun-2sat-sprint-1208/rank.svg)](https://make.fun/c/u-bryanphan-the-64-instance-2-sat-sprint-7fea93bb)
[![reward](https://make.fun/badge/u-bryanphan-the-64-instance-2-sat-sprint-7fea93bb/adityawirawan002/makefun-2sat-sprint-1208/reward.svg)](https://make.fun/c/u-bryanphan-the-64-instance-2-sat-sprint-7fea93bb)

Built for [make.fun — The 64-Instance 2-SAT Sprint](https://make.fun/c/u-bryanphan-the-64-instance-2-sat-sprint-7fea93bb).

# 2-SAT Sprint — SAT / UNSAT for batches of up to 64 formulas

`main.py` is a single CPython 3.13 file, standard library only. It reads
`/input/<id>.in` (`T`, then per instance `N M` and `M` clause lines) and writes
one `SAT`/`UNSAT` line per instance to `/output/<id>.out`.

## Method

Tarjan's SCC over the implication graph. Literal `v` is node `2*(v-1)` when
`v > 0` and `2*(-v-1)+1` when `v < 0`; a clause `(a OR b)` adds the edges
`NOT a -> b` and `NOT b -> a`. The formula is unsatisfiable exactly when some
variable's two literals share a strongly connected component.

The graph is three flat int lists (`head`, `to`, `nxt`) built in one pass, and
the DFS is recursive on a raised recursion limit: the kit's chain test follows
a 2,000-literal path, which is past the default limit of 1,000 but fits
comfortably on CPython 3.13's default stack (verified on that exact shape).
Contradictory unit clauses (`(a a)` beside `(-a -a)`) answer `UNSAT` before
any graph work.

## Verification

Checked against a brute-force solver on 1,100 random small formulas, against an
independent Kosaraju on large and adversarial cases (`N=2000, M=12000`,
`N=2000, M=1`, 2,000-deep chains both satisfiable and unsatisfiable, one-way and
both-way implication cycles), and on all three public examples — every answer
matches. The kit's own `makefun grade-local --driver docker` reports
**100/100, all 3 cases, L1 regrade reproduced**.

## Timing (CPython 3.13, Docker, 1 CPU, 1024 MB)

| Public batch | CPU | Wall |
|---|---|---|
| `ex1-brief` (2 instances) | 15 ms | 16 ms |
| `p1-practice` (64 instances, 39,719 clauses) | 74 ms | 75 ms |
| `p2-chains` (10 instances, 2,000-deep chains) | 76 ms | 76 ms |

Each hidden test has a 0.75 s wall cap, so the largest public batch uses about
a tenth of it.
