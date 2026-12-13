"""The wire maze: a grid on which nets are wired one terminal at a time.

A cell is 10 px. A wire of one net may cross another's only straight through, where neither
bends, ends or branches; it may never run along another net's wire, enter a symbol, or touch
another net's pin. Under those rules two nets cannot be joined by accident, which
`gates.extract` then checks from the finished geometry alone.

    m = Maze(); m.block(x0, y0, x1, y1); m.pin(net, x, y, ex, ey)
    m.connect(net, [(x, y), ...]) -> the wired pieces, as groups of terminals
    m.segments(net), m.junctions(net)
"""
import heapq

CELL = 10
BEND, CROSS, LIMIT = 6, 12, 40000
CHECK = 2000       # expansions after which a search first asks whether its target can be reached at all
MANY = 8           # terminals: up to this many are joined cheapest first, more in page order


def _turns(last):
    """{(sign of dx, sign of dy, heading): the fewest turns left} when the wire must arrive heading `last`
    (None: any heading): the headings still needed, less the one it has; a reversal takes two."""
    out = {}
    for sx in (-1, 0, 1):
        for sy in (-1, 0, 1):
            for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                need = {d} | ({last} if last else set()) | ({(sx, 0)} if sx else set()) | ({(0, sy)} if sy else set())
                out[sx, sy, d] = BEND * max(len(need) - 1, 2 if (-d[0], -d[1]) in need else 0)
    return out


_TURNS = {last: _turns(last) for last in (None, (1, 0), (-1, 0), (0, 1), (0, -1))}


class Maze:
    """One routing grid. Register what stands on it (`block`, `text`, `pin`), then wire nets
    one at a time (`connect`, or `lay` for a wire drawn by rule) and read the result back.
    A net is any hashable key; coordinates are px, multiples of CELL."""

    def __init__(self):
        self.blocked = set()       # cells no wire may enter
        self.dear = {}             # cell -> extra cost of a wire through it
        self.written = set()       # cells a device's name covers
        self.pins = {}             # cell -> (net, (ex, ey)): a pin and the way a wire leaves it
        self.h, self.v = {}, {}    # cell -> net of the wire running through it horizontally / vertically
        self.node = {}             # cell -> net: a bend, an end or a branch (no other wire may cross here)
        self.edges = {}            # net -> set of ((i, j), (i2, j2)) unit steps, ordered low to high
        self.tree = {}             # net -> set of cells a wire of the net already reaches
        self.links = {}            # net -> [(cell, cell)] joined by a wire drawn outside the grid (a slanted one)
        self.lo, self.hi = [0, 0], [0, 0]
        self.spent = 0             # search states expanded so far, for tests and tuning

    # ---------------------------------------------------------------- building
    def _grow(self, i, j):
        self.lo = [min(self.lo[0], i - 8), min(self.lo[1], j - 8)]
        self.hi = [max(self.hi[0], i + 8), max(self.hi[1], j + 8)]

    def block(self, x0, y0, x1, y1):
        """No wire enters the closed box (px). Pins registered later stay reachable."""
        for i in range(x0 // CELL, x1 // CELL + 1):
            for j in range(y0 // CELL, y1 // CELL + 1):
                self.blocked.add((i, j))
        self._grow(x0 // CELL, y0 // CELL)
        self._grow(x1 // CELL, y1 // CELL)

    def text(self, x0, y0, x1, y1, cost):
        """Writing stands in the closed box (px): no other writing or stub goes there (`free`
        says no), and a wire through it pays `cost` more per cell."""
        self.discourage(x0, y0, x1, y1, cost)
        self.written.update((i, j) for i in range(x0 // CELL, x1 // CELL + 1) for j in range(y0 // CELL, y1 // CELL + 1))

    def discourage(self, x0, y0, x1, y1, cost):
        """A wire through the closed box (px) pays `cost` more per cell."""
        for i in range(x0 // CELL, x1 // CELL + 1):
            for j in range(y0 // CELL, y1 // CELL + 1):
                self.dear[(i, j)] = max(self.dear.get((i, j), 0), cost)

    def pin(self, net, x, y, ex, ey):
        """A terminal of `net` at (x, y) px; a wire leaves it along (ex, ey)."""
        assert x % CELL == 0 and y % CELL == 0 and (abs(ex) + abs(ey) == 1), (net, x, y, ex, ey)
        cell = (x // CELL, y // CELL)
        assert cell not in self.pins or self.pins[cell][0] == net, "two nets share the pin point %r" % (cell,)
        self.pins[cell] = (net, (ex, ey))
        self._grow(*cell)

    def free(self, x, y):
        """True when nothing stands or runs at (x, y) px."""
        cell = (x // CELL, y // CELL)
        return (cell not in self.blocked and cell not in self.pins and cell not in self.h and cell not in self.v
                and cell not in self.written)

    def open(self, net, x, y):
        """True when a wire of `net` may be laid at (x, y) px: free, or its own pin or wire."""
        cell = (x // CELL, y // CELL)
        if cell in self.pins:
            return self.pins[cell][0] == net
        return cell not in self.blocked and self.h.get(cell, net) == net and self.v.get(cell, net) == net

    # ---------------------------------------------------------------- one connection
    def _path(self, net, start, targets):
        """Cheapest legal path from pin cell `start` to any cell of `targets`: (cost, path), or None.
        A* over (cell, heading); the hot spot of a redraw, so the step rules are written out here.
        A step costs 1, plus the cell's `dear`, or CROSS through another net's wire; it is refused by
        a blocked cell, another net's pin (or this net's from the wrong side), another net's wire
        running along it, and another net's node. The guess is the distance left plus BEND for each
        turn the heading still has to make; among equal guesses the deeper state goes first."""
        s_net, e = self.pins[start]
        if not targets:
            return None
        pins, blocked, hor, ver, node, dear = self.pins, self.blocked, self.h, self.v, self.node, self.dear
        lo0, lo1, hi0, hi1 = self.lo[0], self.lo[1], self.hi[0], self.hi[1]
        if len(targets) == 1:                      # one pin: its distance, and the turns to leave `d` for it
            (tx, ty), = targets
            last = pins.get((tx, ty))
            turns = _TURNS[(-last[1][0], -last[1][1]) if last else None]

            def guess(x, y, d):
                dx, dy = tx - x, ty - y
                if not (dx or dy):
                    return 0
                return abs(dx) + abs(dy) + turns[(dx > 0) - (dx < 0), (dy > 0) - (dy < 0), d]
        else:                                      # a piece: the distance to its box
            x0, x1 = min(t[0] for t in targets), max(t[0] for t in targets)
            y0, y1 = min(t[1] for t in targets), max(t[1] for t in targets)

            def guess(x, y, d):
                return max(x0 - x, x - x1, 0) + max(y0 - y, y - y1, 0)
        best = {(start, e): 0}
        heap = [(guess(start[0], start[1], e), 0, 0, start, e)]
        came = {}
        seen = 0
        while heap and seen < LIMIT:
            f, _, g, cell, d = heapq.heappop(heap)
            if best.get((cell, d), 1e18) < g:
                continue
            seen += 1
            if seen == CHECK and not self._reaches(net, start, e, targets):
                break                              # walled in: the search would only empty its side of the wall
            across = ver if d[0] else hor
            crossing = across.get(cell, net) != net
            if cell in targets and cell != start and not crossing:
                path = [cell]
                key = (cell, d)
                while key in came:
                    key = came[key]
                    path.append(key[0])
                self.spent += seen
                return g, path[::-1]
            if cell == start:
                moves = [e]
            elif crossing:
                moves = [d]                        # straight through another net's wire
            else:
                moves = [d, (d[1], d[0]), (-d[1], -d[0])]
            for m in moves:
                m0, m1 = m
                nx, ny = cell[0] + m0, cell[1] + m1
                if not (lo0 <= nx <= hi0 and lo1 <= ny <= hi1):
                    continue
                nxt = (nx, ny)
                p = pins.get(nxt)
                if p is not None:
                    if p[0] != net or p[1] != (-m0, -m1):
                        continue
                    step = 1
                elif nxt in blocked:
                    continue
                else:
                    along, over = (hor, ver) if m0 else (ver, hor)
                    if along.get(nxt, net) != net:
                        continue
                    if over.get(nxt, net) != net:
                        if nxt in node:
                            continue
                        step = 1 + CROSS
                    elif node.get(nxt, net) != net:
                        continue
                    else:
                        step = 1 + dear.get(nxt, 0)
                ng = g + step + (BEND if m != d else 0)
                if ng < best.get((nxt, m), 1e18):
                    best[(nxt, m)] = ng
                    came[(nxt, m)] = (cell, d)
                    heapq.heappush(heap, (ng + guess(nx, ny, m), -ng, ng, nxt, m))
        self.spent += seen
        return None

    def _reaches(self, net, start, e, targets):
        """False only when no cell of `targets` can be reached from `start` leaving along `e`, ignoring
        costs, turns and crossings: a cell passes when it is inside the grid, not blocked, and a pin of
        `net` or a cell no other net's wire runs through both ways. Every step `_path` may take passes,
        so False means `_path` would find nothing."""
        pins, blocked, hor, ver = self.pins, self.blocked, self.h, self.v
        lo0, lo1, hi0, hi1 = self.lo[0], self.lo[1], self.hi[0], self.hi[1]
        todo, seen = [(start[0] + e[0], start[1] + e[1])], {start}
        while todo:
            cell = todo.pop()
            if cell in seen or not (lo0 <= cell[0] <= hi0 and lo1 <= cell[1] <= hi1):
                continue
            seen.add(cell)
            p = pins.get(cell)
            if p is not None:
                if p[0] != net:
                    continue
            elif cell in blocked or (hor.get(cell, net) != net and ver.get(cell, net) != net):
                continue
            if cell in targets:
                return True
            todo += [(cell[0] + 1, cell[1]), (cell[0] - 1, cell[1]), (cell[0], cell[1] + 1), (cell[0], cell[1] - 1)]
        return False

    def _commit(self, net, path):
        edges = self.edges.setdefault(net, set())
        tree = self.tree.setdefault(net, set())
        for a, b in zip(path, path[1:]):
            d = (b[0] - a[0], b[1] - a[1])
            grid = self.h if d[0] else self.v
            grid[a] = grid[b] = net
            edges.add((min(a, b), max(a, b)))
        for i, cell in enumerate(path):
            turn = 0 < i < len(path) - 1 and (path[i + 1][0] - cell[0], path[i + 1][1] - cell[1]) != (cell[0] - path[i - 1][0], cell[1] - path[i - 1][1])
            if i in (0, len(path) - 1) or turn:
                self.node[cell] = net
            tree.add(cell)

    def _link(self, net, cell, group):
        """The cheapest path joining pin `cell` to `group` (a set of cells), searched from
        either side: (cost, path), or None."""
        found = self._path(net, cell, group)
        if found is None:                         # the group may be reachable only from its own side
            for t in sorted(group & set(self.pins), key=lambda t: abs(t[0] - cell[0]) + abs(t[1] - cell[1]))[:4]:
                found = self._path(net, t, {cell})
                if found is not None:
                    break
        return found

    def _laid(self, net):
        """The pieces already laid for `net`, as sets of cells: what `lay` and `claim` drew."""
        adj = {}
        for a, b in list(self.edges.get(net, ())) + self.links.get(net, []):
            adj.setdefault(a, set()).add(b)
            adj.setdefault(b, set()).add(a)
        seen, out = set(), []
        for cell in sorted(self.tree.get(net, ())):
            if cell in seen:
                continue
            piece, todo = {cell}, [cell]
            while todo:
                for nxt in adj.get(todo.pop(), ()):
                    if nxt not in piece:
                        piece.add(nxt)
                        todo.append(nxt)
            seen |= piece
            out.append(piece)
        return out

    def connect(self, net, points):
        """Wire the terminals of `net` (px points, each registered with `pin`).
        -> groups of points, the largest first: one group when the net is one wire; each
        further group is a piece the maze could not join and that a name must."""
        cells = []
        for x, y in points:
            c = (x // CELL, y // CELL)
            assert c in self.pins and self.pins[c][0] == net, (net, x, y)
            if c not in cells:
                cells.append(c)
        groups = self._laid(net)                   # pieces laid before count, each on its own
        todo = [c for c in sorted(cells) if not any(c in g for g in groups)]
        while todo:                                # the cheapest join first: a straight run becomes the trunk the rest tap
            best = None
            for cell in (todo if len(todo) <= MANY else todo[:1]):
                goals = sorted(groups, key=len, reverse=True) or [set(todo) - {cell}]
                for g in goals:
                    found = self._link(net, cell, g) if g else None
                    if found is not None:
                        if best is None or found[0] < best[0]:
                            best = (found[0], found[1], cell, g)
                        break
                if best is not None and not groups and len(todo) == 2:
                    break                          # two lone pins: the walk from the other is this one reversed, as dear
            if best is None:                       # nothing left reaches anything: the next stands alone
                groups.append({todo.pop(0)})
                continue
            cost, path, cell, g = best
            self._commit(net, path)
            if groups:
                g.update(path)
            else:
                groups.append(set(path))
            todo = [c for c in todo if not any(c in piece for piece in groups)]
        for _ in range(len(groups)):               # pieces that can now reach each other
            merged = False
            groups.sort(key=len, reverse=True)
            for g in groups[1:]:
                for cell in sorted(g & set(self.pins)):
                    found = self._link(net, cell, groups[0])
                    if found is not None:
                        self._commit(net, found[1])
                        groups[0].update(found[1])
                        groups[0].update(g)
                        groups.remove(g)
                        merged = True
                        break
                if merged:
                    break
            if not merged:
                break
        groups.sort(key=len, reverse=True)
        self.tree[net] = set().union(*groups) if groups else set()
        mine = set(cells)
        return [[(c[0] * CELL, c[1] * CELL) for c in sorted(g & mine)] for g in groups if g & mine]

    def take(self, net):
        """Lift the wire of `net` off the grid (its pins stay). -> what `put` lays back."""
        mine = lambda grid: {cell for cell, n in grid.items() if n == net}
        snap = (self.edges.pop(net, set()), self.tree.pop(net, set()), mine(self.h), mine(self.v), mine(self.node))
        for grid, cells in zip((self.h, self.v, self.node), snap[2:]):
            for cell in cells:
                del grid[cell]
        return snap

    def put(self, net, snap):
        """Lay back a wire `take` lifted; the grid holds nothing of `net` before."""
        self.take(net)
        self.edges[net], self.tree[net] = snap[0], snap[1]
        for grid, cells in zip((self.h, self.v, self.node), snap[2:]):
            grid.update(dict.fromkeys(cells, net))

    def crossed(self, net):
        """How many times the wire of `net` crosses another net's."""
        return sum(1 for cell, n in self.h.items() if cell in self.v and (n == net) != (self.v[cell] == net))

    def lay(self, net, points):
        """Lay a wire of `net` along the given px points (each step straight, on the grid),
        outside the search. The points become part of the net's tree."""
        path = []
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            a, b = (x0 // CELL, y0 // CELL), (x1 // CELL, y1 // CELL)
            assert a[0] == b[0] or a[1] == b[1], (net, points)
            d = ((b[0] > a[0]) - (b[0] < a[0]), (b[1] > a[1]) - (b[1] < a[1]))
            cell = a
            while cell != b:
                if not path or path[-1] != cell:
                    path.append(cell)
                cell = (cell[0] + d[0], cell[1] + d[1])
            path.append(b)
        self._commit(net, path)

    def claim(self, net, x, y, to):
        """Count the pin at (x, y) px as joined to the net's laid wire at `to` px: a slanted
        wire, drawn outside the grid, runs between them."""
        a, b = (x // CELL, y // CELL), (to[0] // CELL, to[1] // CELL)
        self.tree.setdefault(net, set()).update((a, b))
        self.links.setdefault(net, []).append((a, b))

    def corners(self, net, x, y):
        """The bends, branches and ends (px) of the wire of `net` that reaches (x, y) px, the
        nearest first: where a name can hang on the wire."""
        at = (x // CELL, y // CELL)
        piece = next((g for g in self._laid(net) if at in g), set())
        near = sorted((c for c in piece if self.node.get(c) == net), key=lambda c: (abs(c[0] - at[0]) + abs(c[1] - at[1]), c))
        return [(c[0] * CELL, c[1] * CELL) for c in near]

    # ---------------------------------------------------------------- reading the result
    def segments(self, net):
        """The net's wires as maximal straight runs [[x0, y0], [x1, y1]] in px, split at its branches."""
        edges = self.edges.get(net, set())
        deg = {}
        for a, b in edges:
            deg[a] = deg.get(a, 0) + 1
            deg[b] = deg.get(b, 0) + 1
        out = []
        for horizontal in (True, False):
            runs = sorted((a, b) for a, b in edges if (a[1] == b[1]) == horizontal)
            runs.sort(key=(lambda e: (e[0][1], e[0][0])) if horizontal else (lambda e: (e[0][0], e[0][1])))
            cur = None
            for a, b in runs:
                if cur is not None and cur[1] == a and deg.get(a, 0) == 2:
                    cur[1] = b
                else:
                    if cur is not None:
                        out.append(cur)
                    cur = [a, b]
            if cur is not None:
                out.append(cur)
        return [[[a[0] * CELL, a[1] * CELL], [b[0] * CELL, b[1] * CELL]] for a, b in out]

    def junctions(self, net):
        """Points (px) where three or more arms of the net meet."""
        deg = {}
        for a, b in self.edges.get(net, set()):
            deg[a] = deg.get(a, 0) + 1
            deg[b] = deg.get(b, 0) + 1
        return [[c[0] * CELL, c[1] * CELL] for c, n in sorted(deg.items()) if n >= 3]

    def bends(self):
        """How many corners the wires make: where a wire turns without branching."""
        n = 0
        for edges in self.edges.values():
            arms = {}
            for a, b in edges:
                arms.setdefault(a, []).append(a[1] == b[1])
                arms.setdefault(b, []).append(a[1] == b[1])
            n += sum(1 for level in arms.values() if len(level) == 2 and level[0] != level[1])
        return n

    def crossings(self):
        """How many times two different nets' wires cross."""
        return sum(1 for cell, net in self.h.items() if self.v.get(cell, net) != net)
