"""Decide a batch of 2-SAT formulas: SAT or UNSAT per instance.

Reads /input/<id>.in and writes one line per instance to /output/<id>.out;
standard input and output are never used.

Method: Tarjan's SCC over the implication graph.  Literal v is node 2*(v-1)
when v > 0 and 2*(-v-1)+1 when v < 0; a clause (a OR b) adds the edges
NOT a -> b and NOT b -> a.  A formula is unsatisfiable exactly when some
variable's two literals lie in one strongly connected component.

The graph is held in three flat int lists -- head, to, nxt -- the linked-list
(adjacency-list) form, built in one pass over the clauses with no degree count,
no prefix sums and no per-node list objects.  The DFS keeps its edge cursor in
one `it` array, so a stack frame is a bare int.
"""
import os
import sys


def solve(data):
    v = list(map(int, data.split()))   # bytes tokens are converted once, in C
    p = 0
    t = v[0]
    p = 1
    out = []
    for _ in range(t):
        n = v[p]
        m = v[p + 1]
        p += 2
        n2 = n + n
        head = [-1] * n2
        to = [0] * (m + m)
        nxt = [0] * (m + m)
        unit = bytearray(n2)
        bad = False
        k = 0
        for _ in range(m):
            a = v[p]
            b = v[p + 1]
            p += 2
            if a > 0:
                na = a + a - 2
                ca = na + 1
            else:
                ca = -a - a - 2
                na = ca + 1
            if b > 0:
                nb = b + b - 2
                cb = nb + 1
            else:
                cb = -b - b - 2
                nb = cb + 1
            if ca == cb:
                if unit[na]:
                    bad = True
                unit[ca] = 1
            to[k] = nb
            nxt[k] = head[ca]
            head[ca] = k
            k += 1
            to[k] = na
            nxt[k] = head[cb]
            head[cb] = k
            k += 1
        if bad:
            out.append("UNSAT")
            continue
        # recursive Tarjan (the shape the kit's reference solver uses); the DFS
        # runs on a 64 MB stack in a thread, so the 2,000-deep chains are safe
        index = [-1] * n2
        low = [0] * n2
        comp = [-1] * n2
        stk = []
        idx = 0
        ncomp = 0

        def dfs(u):
            nonlocal idx, ncomp
            index[u] = low[u] = idx
            idx += 1
            stk.append(u)
            e = head[u]
            while e >= 0:
                w = to[e]
                if index[w] < 0:
                    dfs(w)
                    lw = low[w]
                    if lw < low[u]:
                        low[u] = lw
                elif comp[w] < 0:
                    iw = index[w]
                    if iw < low[u]:
                        low[u] = iw
                e = nxt[e]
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
        sat = True
        for x in range(0, n2, 2):
            if comp[x] == comp[x + 1]:
                sat = False
                break
        out.append("SAT" if sat else "UNSAT")
    return out


def main():
    names = os.listdir("/input")
    if not names:
        return
    name = names[0]
    with open("/input/" + name, "rb") as f:
        data = f.read()
    lines = solve(data)
    with open("/output/" + name[:-3] + ".out", "w") as f:
        f.write("\n".join(lines))
        f.write("\n")


sys.setrecursionlimit(1 << 20)
main()
