"""Decide a batch of 2-SAT formulas: SAT or UNSAT per instance.

Reads /input/<id>.in and writes one line per instance to /output/<id>.out;
standard input and output are never used.

Method: bounded unit propagation with rollback (the limited-backtracking
algorithm of Even, Itai and Shamir, 1976), with Tarjan's SCC as a lazy
fallback.  Literal v is node 2*(v-1) when v > 0 and 2*(-v-1)+1 when v < 0, so
a literal's complement is node ^ 1 and a clause (a OR b) adds NOT a -> b and
NOT b -> a.

Soundness.  Propagation from a literal l follows implications and assigns
every literal reachable from l; it fails on reaching a literal already forced
false.  If it fails, every model of the clauses so far has NOT l, so l is
rolled back and NOT l is propagated instead; if that fails too, the formula is
UNSAT.  If it succeeds, the closure of l is committed.  Committing is safe:
if M is a model that does not satisfy the closure, flipping the closure's
literals to true keeps every clause true (a clause with both literals outside
the closure is untouched, and a clause with one literal in the closure has its
other literal in the closure by closure under implication), so a model exists
with the closure true whenever one exists at all.  Hence the committed
partial assignment never turns a SAT formula into UNSAT, and a double failure
is a genuine contradiction.

Cost.  Every variable is tried at most twice and each propagation visits each
literal at most once, so a test costs O(visits) with a global budget.  When
the budget runs out the remaining instances go to Tarjan's SCC, which is
linear in nodes plus edges, so the worst case stays bounded.

Four tables keep the hot loops free of work that the interpreter can do once.
The token table maps a decimal byte token straight to its node id, so the
clause pass never converts to int or branches on sign.  The complement table
maps node u to u ^ 1 without allocating a new int on every assignment, which
matters because propagation stores the complement of each literal it assigns.
A third table holds the *complement* of each node's adjacency list, so the
clause pass writes `NEG[a].append(b)` for the edge NOT a -> b and needs one
index instead of two.  That table and the adjacency pool grow lazily to the
largest N seen and are reused for the whole batch.  Clearing between
instances goes through `any(map(list.clear, ...))`, which runs the clear in C
rather than as 2N interpreted calls.

The process leaves through os._exit(0) so interpreter teardown is not charged
to the test, and garbage collection is off: the whole run allocates a few MB
and nothing is cyclic.
"""
import gc
import os
import sys

gc.disable()

TOK = {}
GET = TOK.__getitem__
XOR = [i ^ 1 for i in range(4096)]

BUDGET = 120000


def tarjan(adj, n2):
    """True when no variable has both literals in one SCC (linear time)."""
    index = [-1] * n2
    low = [0] * n2
    comp = [0] * n2
    stk = []
    idx = 0
    ncomp = 1

    def dfs(u):
        nonlocal idx, ncomp
        index[u] = low[u] = idx
        idx += 1
        stk.append(u)
        for w in adj[u]:
            if index[w] < 0:
                dfs(w)
                lw = low[w]
                if lw < low[u]:
                    low[u] = lw
            elif comp[w] == 0:
                iw = index[w]
                if iw < low[u]:
                    low[u] = iw
        if low[u] == index[u]:
            while True:
                w = stk.pop()
                comp[w] = ncomp
                if w == u:
                    break
            ncomp += 1

    for r in range(n2):
        if index[r] < 0:
            dfs(r)
    for x in range(0, n2, 2):
        if comp[x] == comp[x + 1]:
            return False
    return True


def solve(data):
    toks = data.split()
    t = int(toks[0])
    p = 1
    out = []
    pool = []
    neg = []
    budget = BUDGET
    maxt = 0
    for _ in range(t):
        n = int(toks[p])
        m = int(toks[p + 1])
        p += 2
        n2 = n + n
        end = p + m + m
        if n > maxt:
            for i in range(maxt + 1, n + 1):
                s = str(i).encode()
                TOK[s] = i + i - 2
                TOK[b"-" + s] = i + i - 1
            maxt = n
            # Grow the pool to 2N first, then mirror each list's complement:
            # neg[u] is the list of u ^ 1, so both indices exist when read.
            pool.extend([[] for _ in range(n2 - len(pool))])
            for i in range(len(neg), n2):
                neg.append(pool[i ^ 1])
        A = list(map(GET, toks[p:end:2]))
        B = list(map(GET, toks[p + 1:end:2]))
        p = end
        N = neg
        for a, b in zip(A, B):
            N[a].append(b)
            N[b].append(a)

        ok = True
        if budget > 0:
            val = [0] * n2
            nxt = 0
            X = XOR
            while nxt < n2:
                x = nxt
                nxt += 2
                val[x] = 1
                val[X[x]] = 2
                tr = [x]
                dead = False
                for u in tr:
                    for w in pool[u]:
                        s = val[w]
                        if s == 0:
                            val[w] = 1
                            val[X[w]] = 2
                            tr.append(w)
                        elif s == 2:
                            dead = True
                            break
                    if dead:
                        break
                budget -= len(tr)
                if dead:
                    for u in tr:
                        val[u] = 0
                        val[X[u]] = 0
                    y = X[x]
                    val[y] = 1
                    val[x] = 2
                    tr = [y]
                    dead = False
                    for u in tr:
                        for w in pool[u]:
                            s = val[w]
                            if s == 0:
                                val[w] = 1
                                val[X[w]] = 2
                                tr.append(w)
                            elif s == 2:
                                dead = True
                                break
                        if dead:
                            break
                    budget -= len(tr)
                    if dead:
                        ok = False
                        break
                if budget < 0:
                    ok = tarjan(pool, n2)
                    break
                while nxt < n2 and val[nxt]:
                    nxt += 2
        else:
            ok = tarjan(pool, n2)

        any(map(list.clear, pool[:n2]))
        out.append("SAT" if ok else "UNSAT")
    return out


def main():
    names = os.listdir("/input")
    if not names:
        return
    name = names[0]
    fd = os.open("/input/" + name, os.O_RDONLY)
    chunks = []
    while True:
        b = os.read(fd, 1 << 20)
        if not b:
            break
        chunks.append(b)
    os.close(fd)
    data = chunks[0] if len(chunks) == 1 else b"".join(chunks)
    lines = solve(data)
    fd = os.open("/output/" + name[:-3] + ".out",
                 os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    os.write(fd, ("\n".join(lines) + "\n").encode())
    os.close(fd)


sys.setrecursionlimit(1 << 20)
main()
os._exit(0)
