"""Buses: nets that count up as one thing, named `t[0..15]`.

    expand("t[0..2],vdd") -> [t0, t1, t2, vdd]        spell([t0, t1, t2, vdd]) -> "t[0..2],vdd"
    gather(d, labels)     the pins of a block each label names become one pin, on one net: the bus
    held(schema)          {bus: its nets}
    rename(schema, own)   the cell's ports are the pins of its own symbol, some of them buses
    bundle(schema, ...)   the `bus` line: pins of boxes on these nets become one pin; said(hint, names): its word, spelled out
    merge(schema, names)  equal devices in parallel become one, named `m[0..5]`

A bus is a net like any other to every later stage; its name says what it holds. It joins a net of its
own (`t2`, where a part taps it) by that name only, so such a net is always written out. Nothing here
finds a bus: a symbol the caller gives has a pin for one, or a hint names it.
"""
import re


def expand(label):
    """The nets a name stands for: a bus (`t[0..2]`), a list of nets and buses, or one net."""
    out = []
    for item in label.split(","):
        m = re.fullmatch(r"(.*)\[(\d+)\.\.(\d+)\]", item)
        a, b = (int(m[2]), int(m[3])) if m else (0, 0)
        out += [m[1] + str(i) for i in (range(a, b + 1) if a <= b else range(a, b - 1, -1))] if m else [item]
    return out


def _run(names):
    """(length, stem, first, last) of the longest run that counts up or down from names[0]; of two readings
    (`w10`, `w11` as w[10..11] or w1[0..1]) the one with an end at 0."""
    best = (1, True, 0, names[0], None, None)
    digits = re.search(r"\d*$", names[0])[0]
    for n in range(1, len(digits) + 1):
        stem, first = names[0][:-n], digits[-n:]
        if not stem or first != str(int(first)):
            continue
        for step in (1, -1):
            size = 1
            while size < len(names) and int(first) + step * size >= 0 and names[size] == stem + str(int(first) + step * size):
                size += 1
            last = int(first) + step * (size - 1)
            best = max(best, (size, 0 in (int(first), last), n, stem, int(first), last), key=lambda b: b[:3])
    return best[0], best[3], best[4], best[5]


def spell(names):
    """One name for a list of nets: runs that count up or down as `stem[a..b]`, the rest as they are."""
    out, i = [], 0
    while i < len(names):
        size, stem, a, b = _run(names[i:])
        out.append(names[i] if size == 1 else "%s[%d..%d]" % (stem, a, b))
        i += size
    return ",".join(out)


def gather(d, labels):
    """Make one pin of the pins each of `labels` names, on the bus of their nets. A label that
    names a pin the device does not have leaves the device as it is."""
    nets = {p.lower(): n for p, n in d["nets"].items()}
    if any(p.lower() not in nets for label in labels for p in expand(label)):
        return
    d["nets"] = {label: spell([nets[p.lower()] for p in expand(label)]) for label in labels}
    d["terminals"] = {label: [0, 0] for label in labels}


def held(schema):
    """{bus: its nets} of the buses on pins and among the ports."""
    named = [n for d in schema["devices"] for n in d["nets"].values() if n] + schema["ports"]
    return {n: expand(n) for n in named if len(expand(n)) > 1}


def bundle(schema, word, nets, names):
    """Draw `nets` as one: the pins of a box that take them in this order become one pin. `word`: what the hints may call the
    bus. -> why not, or None"""
    nets = [n for w in nets for n in expand(w)]
    bus, there = spell(nets), False
    for d in schema["devices"]:
        pins, on = list(d["nets"]), [n and n.lower() for n in d["nets"].values()]
        at = next((i for i in range(len(on) - len(nets) + 1) if on[i:i + len(nets)] == nets), None)
        there |= bus in on
        if at is not None and d["symbol_from"] == "box" and len(expand(spell(pins[at:at + len(nets)]))) == len(nets) > 1:
            label = spell(pins[at:at + len(nets)])
            if "[" in label and "," not in label:
                gather(d, pins[:at] + [label] + pins[at + len(nets):])
                there = True
    if not there:
        return "no symbol has pins that count up on these nets in this order"
    if word:
        if any(word[0] in d["nets"].values() or word[0] == d["name"].lower() for d in schema["devices"]):
            return "%s is the name of a net or a device already" % word[0]
        names[word[0]] = bus
    return None


def said(hint, names):
    """The hint with each bus's own word spelled out: `taps.2` of `taps` is a second line of that bus."""
    def one(w):
        m = re.fullmatch(r"(@?)([^.@]+)(\..*)?", w)
        return m[1] + names[m[2]] + (m[3] or "") if m and m[2] in names else w
    hint.head, hint.words = [one(w) for w in hint.head], [one(w) for w in hint.words]
    return hint


def rename(schema, own):
    """The ports of the drawn cell are the pins `own` of its symbol: a net in a bus among them is a name where it was a
    port, and nothing moves. -> False when they are not the same nets"""
    if sorted(n for p in own for n in expand(p)) != sorted(schema["ports"]):
        return False
    schema["ports"] = own
    schema["buses"] = held(schema)
    inner = {n for p in own if len(expand(p)) > 1 for n in expand(p)}
    schema["labels"] += [{k: m[k] for k in ("net", "name", "at", "side")} for m in schema["markers"] if m["kind"] == "port" and m["net"] in inner]
    schema["markers"] = [m for m in schema["markers"] if m["kind"] != "port" or m["net"] not in inner]
    return True


def merge(schema, names):
    """Make the devices `names` one, drawn once and named as a bus. -> why not, or None"""
    by = {d["name"].lower(): d for d in schema["devices"]}
    gone = [n for n in names if n not in by]
    if gone or len(names) < 2:
        return "nothing is named %s" % gone[0] if gone else "it takes two devices or more"
    first = by[names[0]]
    other = next((n for n in names if by[n]["text"] != first["text"]), None)
    if other:
        return "%s and %s are not equal devices on the same nets" % (first["name"], by[other]["name"])
    schema["devices"] = [dict(d, name=spell([by[n]["name"] for n in names]), card=spell(names)) if d is first else d
                         for d in schema["devices"] if d is first or d["name"].lower() not in names]
    return None
