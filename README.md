[![make.fun](https://make.fun/badge/u-bryanphan-the-64-instance-2-sat-sprint-7fea93bb.svg)](https://make.fun/c/u-bryanphan-the-64-instance-2-sat-sprint-7fea93bb)
[![rank](https://make.fun/badge/u-bryanphan-the-64-instance-2-sat-sprint-7fea93bb/adityawirawan002/makefun-2sat-sprint-1208/rank.svg)](https://make.fun/c/u-bryanphan-the-64-instance-2-sat-sprint-7fea93bb)
[![reward](https://make.fun/badge/u-bryanphan-the-64-instance-2-sat-sprint-7fea93bb/adityawirawan002/makefun-2sat-sprint-1208/reward.svg)](https://make.fun/c/u-bryanphan-the-64-instance-2-sat-sprint-7fea93bb)

Built for [make.fun — The 64-Instance 2-SAT Sprint](https://make.fun/c/u-bryanphan-the-64-instance-2-sat-sprint-7fea93bb).

# 2-SAT Sprint

`main.py` is a single CPython 3.13 file, standard library only. It reads
`/input/<id>.in` and writes one line per instance (`SAT` / `UNSAT`) to
`/output/<id>.out`.

## Method

Bounded unit propagation with rollback (Even, Itai and Shamir, 1976), with
Tarjan's SCC as a lazy fallback. Literal `v` is node `2*(v-1)` when `v > 0` and
`2*(-v-1)+1` when `v < 0`, so a literal's complement is `node ^ 1` and a clause
`(a OR b)` adds `NOT a -> b` and `NOT b -> a`.

**Soundness.** Propagation from `l` assigns every literal reachable from `l`
and fails on reaching a literal already forced false. On failure every model
has `NOT l`, so `l` is rolled back and `NOT l` is propagated; a second failure
is a genuine contradiction, i.e. `UNSAT`. On success the closure of `l` is
committed, which is safe: if a model `M` does not satisfy the closure, flipping
the closure's literals to true keeps every clause true (a clause with one
literal inside the closure has its partner inside it too, by closure under
implication), so a model exists with the closure true whenever one exists at
all. The committed partial assignment therefore never turns a SAT formula into
`UNSAT`.

**Cost.** Each variable is tried at most twice and each propagation visits each
literal once, so a test costs O(visits). A global visit budget (120,000) bounds
the worst case: past it the remaining instances go to Tarjan's SCC, which is
linear in nodes plus edges. On the kit's packs propagation settles everything
and the SCC pass is never entered.

I/O is direct: `os.listdir`, then `os.open`/`os.read`/`os.close` for the case
and `os.open`/`os.write`/`os.close` for the answer. The process leaves through
`os._exit(0)` so interpreter teardown is not charged to the test.

## What was measured and rejected

Every number below is Docker CPython 3.13.18, 1 CPU, 1024 MB, median of 15–31
runs net of a do-nothing entry.

* **`int()` + branch on sign, then index:** 10.4 ms parse + 20.1 ms graph
  build on `p1-practice`. A token table mapping the decimal byte token
  straight to its node id removes both the conversion and the sign branch
  (7.9 ms + 14.6 ms). A *bytes-keyed* adjacency dict (`adj[b"42"]`) was 5x
  slower (172 ms) and is rejected.
* **Fresh `[[] for _ in range(n2)]` per instance:** 10.7 ms over a 64-instance
  batch. One 4000-slot pool cleared per instance is 3.2 ms, so the pool wins
  on batches and the lazy `extend` keeps `ex1-brief` (N=3) fast.
* **`bytearray` or `+1/-1` value arrays:** `[0]*n2` with two writes
  (1 = true, 2 = false) is fastest; `bytearray` costs 0.6–1.7 ms more and a
  sign convention needs a second comparison per edge.
* **Lockstep two-way BFS:** 15.3 ms on `p1-practice` against 4.1 ms for
  one-sided propagation with rollback — two marker arrays and interleaved
  frontiers cost more than the second propagation it saves.
* **CSR (offsets + flat edges) and flat `head/to/nxt`:** 37.6 / 33.9 ms to
  build, against 10.6 ms for list-of-lists. Iterative DFS is slower than the
  recursive one, whose frames are C-level calls.
* **`gc.disable()`:** saves 4 ms of the build pass; nothing in the run is
  cyclic.

## Verification

* 2,200 random formulas (`N <= 7`, `M/N` from 0.2 to 4.0, with repeated,
  tautological and unit clauses, and `M = 0`) checked against brute-force
  enumeration of all `2^N` assignments: zero mismatches; 60 random batches of
  1–64 such instances: zero mismatches.
* 3,030 runs over 600 random batches (`N <= 120`, `M/N` 0.2–4.0) at budgets
  120,000 / 2,000 / 200 / 20 / 0 against an independent iterative Kosaraju
  SCC: zero mismatches, so both the propagation path and the fallback path are
  exercised.
* 78 adversarial instances (`N = 2000`: 2,000-deep SAT and UNSAT chains, a
  buried single-cycle UNSAT, bipartite implications, diamonds, `M = 1`,
  density 0.5–6.0, units/tautologies/duplicates, plus a 64-instance `N = 625`
  batch) at the same five budgets: zero mismatches.
* `p1-practice`, `p2-chains`, `ex1-brief` and four synthetic worst-case shapes
  (`4 x N=2000 M=12000`, `64 x N=625`, dense SAT) match their reference
  output.
* Structured cases: `N=1` unit and contradictory units, `(a OR -a)` only,
  the four-clause `UNSAT` core over two variables, 2,000-deep chains both
  SAT and UNSAT, a 2,000-cycle, and tautology-only batches: all correct.
* The kit's three examples match their reference output exactly
  (`ex1-brief`, `p1-practice` 64 instances, `p2-chains` 10 instances).

## Timing (CPython 3.13.18, Docker, 1 CPU, 1024 MB)

End to end, `python3.13 main.py`:

| case | v1 | v2 (Tarjan) | v3 |
|---|---|---|---|
| `p1-practice` (64 instances) | 72.8 ms | 65.0 ms | **31.0 ms** |
| `p2-chains` (10 x N=2000) | 77.2 ms | 67.4 ms | **35.2 ms** |
| `4 x N=2000 M=12000` | — | 95.9 ms | **38.1 ms** |
| `64 x N=625` | — | 84.7 ms | **44.8 ms** |

A do-nothing `python3.13 -c pass` costs about 13.6 ms in this sandbox. The v3
split on `p1-practice` is roughly 4 ms read+split, 8 ms token lookup, 15 ms
graph build and 4 ms propagation.
