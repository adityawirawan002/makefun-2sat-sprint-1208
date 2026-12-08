[![make.fun](https://make.fun/badge/u-bryanphan-the-64-instance-2-sat-sprint-7fea93bb.svg)](https://make.fun/c/u-bryanphan-the-64-instance-2-sat-sprint-7fea93bb)
[![rank](https://make.fun/badge/u-bryanphan-the-64-instance-2-sat-sprint-7fea93bb/adityawirawan002/makefun-2sat-sprint-1208/rank.svg)](https://make.fun/c/u-bryanphan-the-64-instance-2-sat-sprint-7fea93bb)
[![reward](https://make.fun/badge/u-bryanphan-the-64-instance-2-sat-sprint-7fea93bb/adityawirawan002/makefun-2sat-sprint-1208/reward.svg)](https://make.fun/c/u-bryanphan-the-64-instance-2-sat-sprint-7fea93bb)

Built for [make.fun — The 64-Instance 2-SAT Sprint](https://make.fun/c/u-bryanphan-the-64-instance-2-sat-sprint-7fea93bb).

# 2-SAT Sprint

`main.py` is a single CPython 3.13 file, standard library only. It reads
`/input/<id>.in` and writes one line per instance (`SAT` / `UNSAT`) to
`/output/<id>.out`.

## Method

Tarjan's SCC over the implication graph. Literal `v` is node `2*(v-1)` when
`v > 0` and `2*(-v-1)+1` when `v < 0`, so a literal's complement is `node ^ 1`
and a clause `(a OR b)` adds `NOT a -> b` and `NOT b -> a`. A formula is
unsatisfiable exactly when some variable's two literals share a component.

The graph is held in three flat int lists (`head`, `to`, `nxt`): a node costs
no list object, and the clause pass writes the edges directly. The DFS is
recursive, the shape the kit's reference solver uses, on a 1M-deep limit so
the 2,000-deep chains are safe. Components are numbered from 1, which makes
the "still on the DFS stack" test a single compare against 0 instead of a
second array read.

I/O is direct: `os.listdir`, then `os.open`/`os.read`/`os.close` for the case
and `os.open`/`os.write`/`os.close` for the answer. The process leaves through
`os._exit(0)` so interpreter teardown is not charged to the test.

## What was measured and rejected

Parsing the input without `int()` was tried and is **slower** here: a byte
token looked up in a prebuilt `{b"1": 0, b"-1": 1, ...}` dict costs more per
clause than `int()` on a short byte string, which is C code. CSR (one flat
edge array plus offsets) is also slower to build than a list of lists, and an
iterative DFS is slower than the recursive one because each frame becomes a
Python-level loop instead of a C-level call. Unit propagation alone finds
none of the UNSAT instances in these packs, so it cannot short-circuit the
SCC pass.

## Verification

* 1,200 random formulas (`N <= 7`, `M <= 12`, with repeated, tautological and
  unit clauses) checked against brute-force enumeration of all `2^N`
  assignments: zero mismatches.
* Structured cases: `N=1` unit and contradictory units, `(a OR -a)` only,
  the four-clause `UNSAT` core over two variables, 2,000-deep chains both
  SAT and UNSAT, a 2,000-cycle, and tautology-only batches: all correct.
* The kit's three examples match their reference output exactly
  (`ex1-brief`, `p1-practice` 64 instances, `p2-chains` 10 instances).

## Timing (CPython 3.13.18, Docker, 1 CPU, 1024 MB)

End to end, `python3.13 main.py`:

| case | v1 | v2 |
|---|---|---|
| `p1-practice` (64 instances) | 72.8 ms | 70.5 ms |
| `p2-chains` (10 x N=2000) | 77.2 ms | 73.9 ms |

A do-nothing `python3.13 -c pass` costs about 12.6 ms in this sandbox. The
work splits roughly into parsing 10 ms, graph construction 16 ms and the SCC
pass 20-30 ms.
