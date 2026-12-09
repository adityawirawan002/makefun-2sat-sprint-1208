"""2-SAT batch solver: one SAT/UNSAT line per instance.

EIS propagation with rollback and Tarjan fallback.  Literal v is node
2*(v-1) for v>0 and 2*(-v-1)+1 for v<0, so the complement is x+1 for an
even node x and w^1 in general.  A successful closure is committed; a failed
one forces its negation; two failures prove UNSAT.  Failures charge a global
visit budget, past which Tarjan decides.

Sparse instances (N >= 500, M < N) track unit clauses during ingest; a
contradictory unit pair skips the rest of the instance, and an active-variable
list avoids scanning empty implication pairs.  Dense instances (N >= 500,
M >= 3N) first build 1.5N clauses, or 1.25N when M >= 5N; an UNSAT prefix
skips the remaining edges.

Parsing uses a 16 KB sliding token window.  Clause tokens are resolved by one
C-level map(dict.__getitem__) and paired with zip(it, it).  Growth uses slice
reversal for the complement table; clearing walks the pooled lists.
"""
import gc
import os
import sys

gc.disable()

TOK = {}
GET = TOK.__getitem__
BUDGET = 120000
CH = 16384
PREFIX_BUDGET = 20000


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


def solve(pool, n2, m, budget, fallback, allow_active=True):
    """Bounded EIS.  Returns (True/False/-1, budget); -1 means budget spent."""
    val = [0] * n2
    fast = m < (n2 >> 1)
    if fast and allow_active:
        xs = [x for x in range(0, n2, 2) if pool[x] and pool[x + 1]]
    else:
        xs = range(0, n2, 2)
    for x in xs:
        if val[x] or val[x + 1]:
            continue
        L = pool[x]
        if not L or not pool[x + 1]:
            continue
        if fast and len(L) == 1:
            w = L[0]
            if val[w]:
                val[x] = 1
                continue
            if not val[w ^ 1] and not pool[w] and w != x + 1:
                val[x] = 1
                val[w] = 1
                continue
        val[x] = 1
        tr = [x]
        dead = False
        for u in tr:
            for w in pool[u]:
                if val[w]:
                    continue
                if val[w ^ 1]:
                    dead = True
                    break
                val[w] = 1
                tr.append(w)
            if dead:
                break
        if dead:
            budget -= len(tr)
            if budget < 0:
                if fallback:
                    return tarjan(pool, n2), budget
                return -1, budget
            for u in tr:
                val[u] = 0
            y = x + 1
            val[y] = 1
            tr = [y]
            dead = False
            for u in tr:
                for w in pool[u]:
                    if val[w]:
                        continue
                    if val[w ^ 1]:
                        dead = True
                        break
                    val[w] = 1
                    tr.append(w)
                if dead:
                    break
            if dead:
                return False, budget
    return True, budget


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
            k = n2 - len(pool)
            pool.extend([[] for _ in range(k)])
            old = len(neg)
            if k >= 2048:
                neg.extend([None] * k)
                neg[old::2] = pool[old + 1::2]
                neg[old + 1::2] = pool[old::2]
            else:
                neg.extend([pool[i ^ 1] for i in range(old, n2)])
        N = neg
        track = n >= 500 and m < n
        unit = False
        forced = {}
        bad = False
        half = n + (n >> 2) if m >= n + n + n + n + n else n + (n >> 1)
        staged = n >= 500 and m >= n + n + n
        stages = (half, m - half) if staged else (m,)
        ok = True
        for si in range(len(stages)):
            rem = stages[si] + stages[si]
            carry = None
            while rem:
                if pos >= len(buf):
                    if not fill():
                        break
                avail = len(buf) - pos
                take = rem if rem < avail else avail
                end = pos + take
                st = pos
                if bad:
                    pos = end
                    rem -= take
                    continue
                if carry is not None:
                    a = GET(carry)
                    b = GET(buf[pos])
                    if track and a == b:
                        unit = True
                        v = a >> 1
                        s = a & 1
                        old = forced.get(v)
                        if old is None:
                            forced[v] = s
                        elif old != s:
                            bad = True
                    if not bad:
                        N[a].append(b)
                        N[b].append(a)
                    st = pos + 1
                    carry = None
                if end > st:
                    seg = buf[st:end]
                    if len(seg) & 1:
                        carry = seg.pop()
                    it = map(GET, seg)
                    if track:
                        for a, b in zip(it, it):
                            if a == b:
                                unit = True
                                v = a >> 1
                                s = a & 1
                                old = forced.get(v)
                                if old is None:
                                    forced[v] = s
                                elif old != s:
                                    bad = True
                                    break
                            N[a].append(b)
                            N[b].append(a)
                    else:
                        for a, b in zip(it, it):
                            N[a].append(b)
                            N[b].append(a)
                pos = end
                rem -= take
            if bad:
                ok = False
                continue
            if staged and si == 0:
                sub, _ = solve(pool, n2, half, PREFIX_BUDGET, False)
                if sub == 0:
                    ok = False
                    break
        if not ok:
            if not bad:
                rem = (m - half) + (m - half)
                while rem:
                    if pos >= len(buf):
                        if not fill():
                            break
                    avail = len(buf) - pos
                    take = rem if rem < avail else avail
                    pos += take
                    rem -= take
            for q in pool:
                q.clear()
            out.append("UNSAT")
            continue

        ok, budget = solve(pool, n2, m, budget, True, not unit)
        for q in pool:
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
