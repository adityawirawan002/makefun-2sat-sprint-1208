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

**Cost.** Every variable is tried at most twice and each successful
propagation visits each literal at most once, so a successful closure is linear
in nodes plus edges. Only a failed closure can revisit nodes, so the global
visit budget (120,000) is charged on failures alone; past it the remaining
instances go to Tarjan's SCC, which is linear in nodes plus edges. On the kit's
packs propagation settles everything and the SCC pass is never entered.

**Parsing.** The case is read in 16 KB chunks; each chunk is split and consumed
before the next read, so only a few thousand token objects are alive at a time
and the token table stays hot in cache. A partial token at a chunk edge is
carried into the next chunk and a clause split across chunks is closed on the
next one. Clause tokens are resolved with `list(map(GET, chunk))` and written
with `for a, b in zip(it, it)`, which keeps the clause pass free of per-token
branches.

**Propagation.** One value array: `val[u] == 1` means `u` is true, and `u` is
false exactly when `val[u ^ 1] == 1`, so an edge to an assigned literal is
rejected with one index instead of two.

The token table, the complement table, the complement-adjacency table and the
adjacency pool grow lazily to the largest `N` seen and are reused for the whole
batch; they are built with C-level `map`, `zip`, `update` and `extend` calls.
Clearing between instances runs `q.clear()` over `pool[:n2]`.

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
* **Bound-method token table** (`TOK[s] = (node, pool[node^1].append)`, then
  `for (a, fa), (b, fb) in zip(it, it): fa(b); fb(a)`): 15–40% *slower*. The
  tuple unpack and the bound-method call cost more than the two list indexes
  it saves, so the value is the node id and the list is reached by index.
* **`int()` then a signed index table** (`T[v + 2000]`): 29–67% slower. On
  short byte tokens `dict.__getitem__` already beats `int()` plus an index.
* **`decode()` once, then a `str`-keyed table:** the decode+split alone costs
  more than the lookup saves, so the bytes table stays.
* **Whole-file `data.split()` then build:** the split allocates every token of
  the case at once (80,000+ objects on `p1-practice`), so the graph build runs
  cold. Splitting and consuming 16 KB chunks instead keeps the live token set
  small: it wins 5–7% end to end even though the same bytes are split. Chunk
  sizes 8 KB / 16 KB / 32 KB / 64 KB are within 2–4% of each other.
* **`any(map(list.append, map(NEG, A), B))` for the graph build:** 14–32%
  slower than the `zip(it, it)` loop. `map` with two iterables pays a C call
  plus argument handling per edge, while `N[a].append(b)` is a specialized
  `LOAD_METHOD` + `CALL`.
* **`itertools.islice` over the resolved chunk, `T[::2]`/`T[1::2]`, or
  `range` indexing:** 8–26% slower than `iter(T)` + `zip(it, it)`.
* **Two-store propagation (`val[w] = 1; val[w ^ 1] = 2`):** better on the
  sparse `p2-chains` shape, worse on `p1-practice` and `64x625`; the
  single-store form wins overall.
* **`bytearray` values or an explicit trail array with a top pointer in
  propagation:** 35–68% slower, and skipping untouched variables does not help
  (97.6% of variables are touched on `p1-practice`, 100% on the dense shapes).
* **A `NEG` table rebuilt per instance** (`[pool[u ^ 1] for u in range(2*n)]`):
  that is an O(N) pass per instance and loses the win; the table must be
  grown once and reused. Likewise `del lst[:]` or `lst = []` per node is
  slower than `any(map(list.clear, pool[:n2]))`.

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
* v5: `verify.py` reports 94 checks, 0 failures (brute force, Kosaraju,
  structured N=2000 shapes, whitespace variants, a space inserted at every
  byte offset, edge cases, 64-instance batches).
* v5: 168 chunk-boundary checks, 0 failures: random batches up to N=2000 and
  M=12000, re-serialized with leading whitespace shifts of up to 20,000 bytes,
  tabs, CRLF, and extra spaces at token boundaries, so tokens and clauses
  straddle the 16 KB read boundary in every position; answers match an
  independent iterative Kosaraju.

## Timing (CPython 3.13.18, Docker, 1 CPU, 1024 MB)

End to end, `python3.13 main.py`:

| case | v1 | v2 (Tarjan) | v3 | v4 |
|---|---|---|---|---|
| `p1-practice` (64 instances) | 72.8 ms | 65.0 ms | 31.0 ms | **27.5 ms** |
| `p2-chains` (10 x N=2000) | 77.2 ms | 67.4 ms | 35.2 ms | **33.5 ms** |
| `4 x N=2000 M=12000` | — | 95.9 ms | 38.1 ms | **34.3 ms** |
| `64 x N=625` | — | 84.7 ms | 44.8 ms | **41.6 ms** |

Those are v3-vs-v4 net CPU medians from 45 interleaved paired rounds per case
in `python:3.13-slim` under `--cpus=1 --memory=1024m`, each run forked as
`python3 -P -s main.py` with the container's `cpu.stat` read around fork and
wait, so interpreter start-up is inside the window. The null control (a
do-nothing entry) measured 14.1 ms in the same session. v4 is 3.8–6.8% faster
net on all four shapes (p1 −6.8%, b64 −6.0%, big4 −4.9%, p2 −3.8%) and
unchanged on `ex1-brief` (N=3, where start-up dominates).

The v3 split on `p1-practice` is roughly 4 ms read+split, 7 ms token lookup,
5 ms graph build and 4 ms propagation, plus 2 ms to clear the pool; v4 removes
the per-instance index pass in the build and moves the clear into C.

### v5 vs v4 (same session, pinned core, 31 interleaved paired rounds)

Net CPU (cgroup `usage_usec` around fork+wait, minus the null control),
minimum over 31 rounds, `--cpuset-cpus=5`, v5 = the committed `main.py`:

| case | v4 `1e50f14` | v5 | change | paired wins |
|---|---|---|---|---|
| `ex1-brief` | 1.88 ms | 2.32 ms | +0.44 ms (median +0.7%) | 16/31 |
| `p1-practice` | 26.14 ms | 22.69 ms | **−13.2%** | 28/31 |
| `p2-chains` | 29.21 ms | 26.35 ms | **−9.8%** | 23/31 |
| `4 x N=2000 M=12000` | 28.77 ms | 24.47 ms | **−14.9%** | 29/31 |
| `64 x N=625` | 38.82 ms | 32.90 ms | **−15.2%** | 27/31 |

`ex1-brief` is start-up bound (N=3): the paired wins are a coin flip and the
medians differ by 0.7%, so it is unchanged within noise. Two longer 101-round
runs on the same build gave −7.9% / −14.9% / −9.1% / −6.3% and −13.1% / −9.0%
/ −12.5% / −11.9% for the four large shapes. The host was shared, so each case
carries a few points of run-to-run noise; across the runs v5 averages about
10–13% faster net on the four large shapes.
