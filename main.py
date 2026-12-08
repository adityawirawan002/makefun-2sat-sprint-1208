"""Decide a batch of 2-SAT formulas: SAT or UNSAT per instance.

Reads /input/<id>.in and writes one line per instance to /output/<id>.out;
standard input and output are never used.

Method: Tarjan's SCC over the implication graph.  Literal v is node 2*(v-1)
when v > 0 and 2*(-v-1)+1 when v < 0, so a literal's complement is node ^ 1
and a clause (a OR b) adds the edges NOT a -> b and NOT b -> a.  A formula is
unsatisfiable exactly when some variable's two literals share a component.

The graph is held in three flat int lists -- head, to, nxt -- so a node costs
no list object, and the clause pass writes them directly.  The DFS is
recursive (the shape the kit's reference solver uses) on a 1M-deep limit, so
the 2,000-deep chains are safe.  A component is numbered from 1, letting the
"still on the DFS stack" test be one compare against 0 rather than two array
reads.
"""
import os
import sys


def solve(data):
    v = list(map(int, data.split()))   # bytes tokens are converted once, in C
    p = 1
    t = v[0]
    out = []
    for _ in range(t):
        n = v[p]
        m = v[p + 1]
        p += 2
        n2 = n + n
        head = [-1] * n2
        to = [0] * (m + m)
        nxt = [0] * (m + m)
        bad = False
        k = 0
        end = p + m + m
        while p < end:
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
                # (a OR a) forces a; (a OR a) twice over is the only way a
                # duplicate unit clause can be a contradiction on its own
                to[k] = nb
                nxt[k] = head[ca]
                head[ca] = k
                k += 1
                to[k] = na
                nxt[k] = head[cb]
                head[cb] = k
                k += 1
                continue
            to[k] = nb
            nxt[k] = head[ca]
            head[ca] = k
            k += 1
            to[k] = na
            nxt[k] = head[cb]
            head[cb] = k
            k += 1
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
            e = head[u]
            while e >= 0:
                w = to[e]
                if index[w] < 0:
                    dfs(w)
                    lw = low[w]
                    if lw < low[u]:
                        low[u] = lw
                elif comp[w] == 0:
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
    fd = os.open("/input/" + name, os.O_RDONLY)
    data = os.read(fd, 1 << 21)
    os.close(fd)
    lines = solve(data)
    fd = os.open("/output/" + name[:-3] + ".out",
                 os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    os.write(fd, ("\n".join(lines) + "\n").encode())
    os.close(fd)


sys.setrecursionlimit(1 << 20)
main()
os._exit(0)
