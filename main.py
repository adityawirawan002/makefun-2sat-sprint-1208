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

Cost.  Every variable is tried at most twice and each successful propagation
visits each literal at most once, so a successful closure is linear in nodes
plus edges.  Only a failed closure can revisit nodes, so a global budget
(120,000 visits) is charged on failures alone; past it the remaining
instances go to Tarjan's SCC, which is linear in nodes plus edges, so the
worst case stays bounded.

Parsing.  The case is read in 16 KB chunks; each chunk is split and consumed
before the next read, so only a few thousand token objects are alive at a
time and the token table stays hot in cache.  A partial token at a chunk edge
is carried into the next chunk and a clause split across chunks is closed on
the next one.  Clause tokens are resolved with `list(map(GET, chunk))` and
written with `for a, b in zip(it, it)`, which keeps the clause pass free of
per-token branches.

Propagation keeps one value array: val[u] == 1 means u is true, and u is
false exactly when val[u ^ 1] == 1, so an edge to an assigned literal is
rejected with one index instead of two.

The token table, the complement table, the complement-adjacency table and the
adjacency pool grow lazily to the largest N seen and are reused for the whole
batch; they are built with C-level `map`, `zip`, `update` and `extend` calls.
Clearing between instances runs `q.clear()` over `pool[:n2]`.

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
XOR = []

BUDGET = 120000
CH = 16384


def tarjan(adj, n2):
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


def main():
    names = os.listdir("/input")
    if not names:
        return
    name = names[0]
    fd = os.open("/input/" + name, os.O_RDONLY)

    buf = []
    pos = 0
    tail = b""

    def fill():
        nonlocal buf, pos, tail
        while True:
            chunk = os.read(fd, CH)
            if not chunk:
                if tail:
                    buf = [tail]
                    pos = 0
                    tail = b""
                    return True
                return False
            if tail:
                chunk = tail + chunk
            parts = chunk.split()
            if not parts:
                tail = b""
                continue
            if chunk[-1] > 32:
                tail = parts.pop()
                if not parts:
                    continue
            else:
                tail = b""
            buf = parts
            pos = 0
            return True

    def tok():
        nonlocal pos
        if pos >= len(buf):
            if not fill():
                raise EOFError("truncated input")
        t = buf[pos]
        pos += 1
        return t

    t = int(tok())
    out = []
    pool = []
    neg = []
    budget = BUDGET
    maxt = 0
    for _ in range(t):
        n = int(tok())
        m = int(tok())
        n2 = n + n
        if n > maxt:
            new = list(map(str.encode, map(str, range(maxt + 1, n + 1))))
            TOK.update(zip(new, range(maxt + maxt, n2, 2)))
            TOK.update(zip(map(b"-".__add__, new), range(maxt + maxt + 1, n2, 2)))
            maxt = n
            pool.extend([[] for _ in range(n2 - len(pool))])
            neg.extend([pool[i ^ 1] for i in range(len(neg), n2)])
            XOR.extend([i ^ 1 for i in range(len(XOR), n2)])
        N = neg
        rem = m + m
        carry = None
        while rem:
            if pos >= len(buf):
                if not fill():
                    break
            avail = len(buf) - pos
            take = rem if rem < avail else avail
            end = pos + take
            st = pos
            if carry is not None:
                a = GET(carry)
                b = GET(buf[pos])
                N[a].append(b)
                N[b].append(a)
                st = pos + 1
                carry = None
            if end > st:
                seg = buf[st:end]
                if len(seg) & 1:
                    carry = seg.pop()
                it = iter(list(map(GET, seg)))
                for a, b in zip(it, it):
                    N[a].append(b)
                    N[b].append(a)
            pos = end
            rem -= take

        ok = True
        if budget > 0:
            val = [0] * n2
            X = XOR
            for x in range(0, n2, 2):
                if val[x] or val[X[x]]:
                    continue
                val[x] = 1
                tr = [x]
                dead = False
                for u in tr:
                    for w in pool[u]:
                        if val[w]:
                            continue
                        if val[X[w]]:
                            dead = True
                            break
                        val[w] = 1
                        tr.append(w)
                    if dead:
                        break
                if dead:
                    budget -= len(tr)
                    if budget < 0:
                        ok = tarjan(pool, n2)
                        break
                    for u in tr:
                        val[u] = 0
                    y = X[x]
                    val[y] = 1
                    tr = [y]
                    dead = False
                    for u in tr:
                        for w in pool[u]:
                            if val[w]:
                                continue
                            if val[X[w]]:
                                dead = True
                                break
                            val[w] = 1
                            tr.append(w)
                        if dead:
                            break
                    if dead:
                        ok = False
                        break
        else:
            ok = tarjan(pool, n2)

        for q in pool[:n2]:
            q.clear()
        out.append("SAT" if ok else "UNSAT")

    os.close(fd)
    fd = os.open("/output/" + name[:-3] + ".out",
                 os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    os.write(fd, ("\n".join(out) + "\n").encode())
    os.close(fd)


sys.setrecursionlimit(1 << 20)
main()
os._exit(0)
