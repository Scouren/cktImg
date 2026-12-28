"""What must stand before what, and by how much, on x or on y: the longest paths over difference constraints.

    Axis(things)     add, tie, least; steps and chain say why; places and spread turn it into px
"""
import collections
from .ink import GRID

NO = -10 ** 9                                          # nothing said


class Axis:
    """Longest paths over difference constraints: far[i][j] is the least by which j stands after i."""

    def __init__(self, things):
        self.i = {t: n for n, t in enumerate(things)}
        self.far = [[0 if a == b else NO for b in range(len(self.i))] for a in range(len(self.i))]
        self.said = {}                                 # (a, b) -> (d, source): the constraints as given

    def copy(self):
        """An axis that can go on without changing this one."""
        new = Axis(())
        new.i, new.far, new.said = self.i, [r[:] for r in self.far], dict(self.said)
        return new

    def least(self, a, b):
        """The least by which b stands after a; NO when nothing says."""
        return self.far[self.i[a]][self.i[b]]

    def add(self, a, b, d, source):
        """b stands at least d after a. -> False, and nothing changes, when that goes against what is said."""
        i, j, far = self.i[a], self.i[b], self.far
        if far[j][i] + d > 0 or i == j and d > 0:
            return False
        if far[i][j] < d:
            on = [(k, v + d) for k, v in enumerate(far[j]) if v > NO // 2]
            for row in far:
                if row[i] > NO // 2:
                    for k, v in on:
                        if row[i] + v > row[k]:
                            row[k] = row[i] + v
            self.said[a, b] = (d, source)
        return True

    def tie(self, a, b, d, source):
        """b stands exactly d after a."""
        if self.least(a, b) > d or self.least(b, a) > -d:
            return False
        return self.add(a, b, d, source) and self.add(b, a, -d, source)

    def steps(self, a, b):
        """[(thing, d, thing, source)]: the constraints that put b as far after a as it is."""
        came, todo, out, whole = {a: None}, [a], collections.defaultdict(list), self.least(a, b)
        for (x, v), (d, source) in self.said.items():
            if self.least(a, x) + d + self.least(v, b) == whole:
                out[x].append((v, d, source))
        while todo:
            u = todo.pop(0)
            for v, d, source in out[u]:
                if v not in came and self.least(a, u) + d == self.least(a, v):
                    came[v] = (u, d, v, source)
                    todo.append(v)
        out, at = [], b
        while came.get(at):
            out.append(came[at])
            at = came[at][0]
        return out[::-1]

    def chain(self, a, b):
        """The sources that put b after a, in order."""
        return list(dict.fromkeys(s[3] for s in self.steps(a, b) if s[3])) if self.least(a, b) > NO // 2 else []

    def places(self):
        """{thing: px}: the middle between the first place and the last each can have."""
        first = [max(col) for col in zip(*self.far)]
        width = max(first, default=0)
        return {t: (first[i] + width - max(v for v in self.far[i])) // 2 // GRID * GRID for t, i in self.i.items()}

    def spread(self, at, sweeps, hug={}):
        """The places `at` with the room between neighbours shared out evenly: each thing (with all that is tied to it) again
        and again to the middle between what bounds it, or up to the one bound it has. `hug` {thing: True | False}: those that go
        as near as they can to what comes after them, or before."""
        head, off = {}, {}
        for t in self.i:
            head[t] = next((u for u in head if head[u] == u and self.least(u, t) == -self.least(t, u) != -NO), t)
            off[t] = 0 if head[t] == t else self.least(head[t], t)
        far, i = self.far, self.i
        first = {h: max(row[i[h]] for row in far) for h in dict.fromkeys(head.values())}
        last = {h: max(map(max, far)) - max(far[i[h]]) for h in first}         # further out only makes the page longer
        after, before = collections.defaultdict(dict), collections.defaultdict(dict)
        for (a, b), (d, _) in self.said.items():
            u, v, d = head[a], head[b], d + off[a] - off[b]
            if u != v:
                after[v][u], before[u][v] = max(d, after[v].get(u, NO)), max(d, before[u].get(v, NO))
        at = {h: at[h] - 0.0 for h in dict.fromkeys(head.values())}
        for _ in range(sweeps):
            for h in sorted(at, key=lambda h: at[h]):
                low = max((at[u] + d for u, d in after[h].items()), default=None)
                high = min((at[v] - d for v, d in before[h].items()), default=None)
                if low is not None or high is not None:
                    to = high if low is None or hug.get(h) and high is not None else low if high is None or h in hug else (low + high) / 2.0
                    at[h] = min(max(to, first[h]), last[h])
        return {t: int((at[head[t]] + off[t]) // GRID) * GRID for t in self.i}
