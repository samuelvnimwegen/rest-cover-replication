"""Count every cheapest full cover of the API items per suite, with exact integers."""

from pathlib import Path
import json
import os
import sys
import time
from collections import Counter
from dataclasses import dataclass
from itertools import combinations

C = Path(__file__).resolve().parent / "data"
SUITES = ("hc_small", "hc_large", "ki_small", "ki_large")


@dataclass(slots=True)
class Case:
    """One test with its cost, item bits and catch bits."""

    id: str
    cost: int
    items: int
    mutants: int
    faults: int


class Suite:
    """The tests of one suite as bit masks."""

    def __init__(self, name: str, cases: list[Case], n_items: int, n_mutants: int, n_faults: int) -> None:
        self.name = name
        self.cases = cases
        self.n_items = n_items
        self.n_mutants = n_mutants
        self.n_faults = n_faults
        self.full = (1 << n_items) - 1

    @classmethod
    def build(cls, name: str, rows: list[dict], mutants: dict, faults: dict) -> "Suite":
        """Turn rows and catch lists into bit masks.

        Returns:
            The suite.
        """
        ids = [r["id"] for r in rows]
        assert len(set(ids)) == len(ids) and set(ids) == set(mutants) == set(faults)
        assert all(r["requests"] > 0 and r["items"] for r in rows)
        items = {x: i for i, x in enumerate(sorted({x for r in rows for x in r["items"]}))}
        mut = {x: i for i, x in enumerate(sorted({x for r in rows for x in mutants[r["id"]]}))}
        flt = {x: i for i, x in enumerate(sorted({x for r in rows for x in faults[r["id"]]}))}

        def mask(names: list[str], index: dict[str, int]) -> int:
            return sum(1 << index[x] for x in set(names))

        cases = [Case(r["id"], r["requests"], mask(r["items"], items), mask(mutants[r["id"]], mut), mask(faults[r["id"]], flt)) for r in rows]
        return cls(name, cases, len(items), len(mut), len(flt))

    def prefix(self, k: int) -> "Suite":
        """Keep the first k tests and only the items they cover.

        Returns:
            The smaller suite.
        """
        sub = self.cases[:k]
        union = 0
        for c in sub:
            union |= c.items
        bits = [i for i in range(self.n_items) if union >> i & 1]
        pos = {b: i for i, b in enumerate(bits)}
        cases = [Case(c.id, c.cost, sum(1 << pos[b] for b in bits if c.items >> b & 1), c.mutants, c.faults) for c in sub]
        return Suite(f"{self.name}[:{k}]", cases, len(bits), self.n_mutants, self.n_faults)


class Result:
    """The cheapest cost, the number of cheapest covers and their profile counts."""

    def __init__(self, cost: int, profiles: Counter) -> None:
        self.cost = cost
        self.profiles = profiles

    @property
    def count(self) -> int:
        """Number of distinct cheapest covers."""
        return sum(self.profiles.values())

    def marginal(self, axis: int) -> dict[int, int]:
        """Count covers per value of one axis (0 mutants, 1 faults, 2 size).

        Returns:
            Value to exact count.
        """
        out: Counter = Counter()
        for key, n in self.profiles.items():
            out[key[axis]] += n
        return dict(sorted(out.items()))

    def joint(self) -> list[list[int]]:
        """List (mutants, faults, size, count) rows.

        Returns:
            The sorted rows.
        """
        return [[*k, n] for k, n in sorted(self.profiles.items())]


class SweepCounter:
    """Method A. One pass over the tests, each test is taken or left.

    Every subset of tests is exactly one take or leave path, so no subset is counted twice and none is skipped.
    Two paths merge only when they stand at the same test with the same covered items. Their futures are then
    the same, so only the cheaper one can end in a cheapest cover and equal ones add their counts.
    """

    def __init__(self, suite: Suite) -> None:
        self.suite = suite
        self.peak = 0

    def order(self) -> list[Case]:
        """Order tests so that items close early, which keeps the table small.

        Returns:
            The ordered tests.
        """
        rest = list(self.suite.cases)
        out: list[Case] = []
        seen = 0
        while rest:
            # Greedy choice. Take the test that opens the fewest new items, ties by input order.
            best = min(rest, key=lambda c: bin(c.items & ~seen).count("1"))
            rest.remove(best)
            out.append(best)
            seen |= best.items
        return out

    def run(self) -> Result:
        """Count all cheapest covers.

        Returns:
            Cost and profile counts.
        """
        cases = self.order()
        last = {}
        for j, c in enumerate(cases):
            for i in range(self.suite.n_items):
                if c.items >> i & 1:
                    last[i] = j
        closing = [0] * len(cases)
        for i, j in last.items():
            closing[j] |= 1 << i

        # State maps covered items to (cost, {(mutant mask, fault mask, size): count}).
        states: dict[int, tuple[int, Counter]] = {0: (0, Counter({(0, 0, 0): 1}))}
        for j, c in enumerate(cases):
            new: dict[int, tuple[int, Counter]] = {}
            for cov, (cost, prof) in states.items():
                taken = Counter()
                for (m, f, s), n in prof.items():
                    taken[(m | c.mutants, f | c.faults, s + 1)] += n
                for cov2, cost2, prof2 in ((cov, cost, prof), (cov | c.items, cost + c.cost, taken)):
                    # An item whose last test has passed can never be covered later.
                    if closing[j] & ~cov2:
                        continue
                    old = new.get(cov2)
                    if old is None or cost2 < old[0]:
                        new[cov2] = (cost2, Counter(prof2))
                    elif cost2 == old[0]:
                        old[1].update(prof2)
            states = new
            self.peak = max(self.peak, len(states))
        assert list(states) == [self.suite.full]
        cost, prof = states[self.suite.full]
        out: Counter = Counter()
        masks = Counter()
        for (m, f, s), n in prof.items():
            masks[m]+=n
            out[(bin(m).count("1"), bin(f).count("1"), s)] += n
        result = Result(cost, out)
        result.masks = masks
        return result


class BranchCounter:
    """Method B. Forced tests, then connected parts, then branch on an uncovered item.

    Costs are positive, so a cheapest cover has no test that could be dropped. Every cover holds a test for the
    chosen uncovered item, so branching over those tests reaches every cover. One cover can be reached by several
    paths, so covers are kept as a set of bit masks, which removes the copies.
    """

    def __init__(self, suite: Suite) -> None:
        self.suite = suite
        self.parts: list[dict] = []

    def run(self) -> Result:
        """Count all cheapest covers.

        Returns:
            Cost and profile counts.
        """
        cases = self.suite.cases
        n = self.suite.n_items
        owners = [[t for t, c in enumerate(cases) if c.items >> i & 1] for i in range(n)]
        forced = sorted({o[0] for o in owners if len(o) == 1})
        done = 0
        for t in forced:
            done |= cases[t].items
        open_items = [i for i in range(n) if not done >> i & 1]

        # Tests are linked when they share an item that the forced tests leave open.
        parent = {i: i for i in open_items}

        def find(x: int) -> int:
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        for t, c in enumerate(cases):
            mine = [i for i in open_items if c.items >> i & 1]
            for i in mine[1:]:
                parent[find(i)] = find(mine[0])
        groups: dict[int, int] = {}
        for i in open_items:
            groups[find(i)] = groups.get(find(i), 0) | 1 << i

        base = (sum(cases[t].cost for t in forced), [sum(1 << t for t in forced)])
        total_cost, combos = base[0], [(self._or(forced, "mutants"), self._or(forced, "faults"), len(forced), 1)]
        for need in groups.values():
            tests = [t for t, c in enumerate(cases) if c.items & need and t not in forced]
            cost, covers = self._part(need, tests)
            self.parts.append({"items": bin(need).count("1"), "tests": len(tests), "cost": cost, "covers": len(covers)})
            total_cost += cost
            prof: Counter = Counter()
            for cover in covers:
                ts = [t for t in tests if cover >> t & 1]
                prof[(self._or(ts, "mutants"), self._or(ts, "faults"), len(ts))] += 1
            merged: Counter = Counter()
            for m1, f1, s1, n1 in combos:
                for (m2, f2, s2), n2 in prof.items():
                    merged[(m1 | m2, f1 | f2, s1 + s2)] += n1 * n2
            combos = [(m, f, s, k) for (m, f, s), k in merged.items()]
        out: Counter = Counter()
        masks = Counter()
        for m, f, s, k in combos:
            masks[m]+=k
            out[(bin(m).count("1"), bin(f).count("1"), s)] += k
        self.forced = len(forced)
        result = Result(total_cost, out)
        result.masks = masks
        return result

    def _or(self, tests: list[int], field: str) -> int:
        out = 0
        for t in tests:
            out |= getattr(self.suite.cases[t], field)
        return out

    def _part(self, need: int, tests: list[int]) -> tuple[int, set[int]]:
        cases = self.suite.cases
        best = [sum(cases[t].cost for t in tests) + 1]
        found: set[int] = set()

        def go(covered: int, cost: int, chosen: int) -> None:
            if cost > best[0]:
                return
            missing = need & ~covered
            if not missing:
                if cost < best[0]:
                    best[0] = cost
                    found.clear()
                found.add(chosen)
                return

            # Branch on the open item with the fewest tests, which keeps the tree narrow.
            pick, options = None, None
            m = missing
            while m:
                low = m & -m
                opts = [t for t in tests if cases[t].items & low and not chosen >> t & 1]
                if options is None or len(opts) < len(options):
                    pick, options = low, opts
                m ^= low
            for t in sorted(options, key=lambda t: cases[t].cost):
                go(covered | cases[t].items, cost + cases[t].cost, chosen | 1 << t)

        go(0, 0, 0)
        return best[0], found


class BruteCounter:
    """Method C. Try every subset of tests. Only for small inputs."""

    def __init__(self, suite: Suite) -> None:
        self.suite = suite

    def run(self) -> Result:
        """Count all cheapest covers by full enumeration.

        Returns:
            Cost and profile counts.
        """
        cases = self.suite.cases
        k = len(cases)
        assert k <= 22
        best, prof = None, Counter()
        # Gray code order, so each step flips one test. Coverage is kept as a count per item.
        counts = [0] * self.suite.n_items
        bits = [[i for i in range(self.suite.n_items) if c.items >> i & 1] for c in cases]
        missing, cost, inside = self.suite.n_items, 0, [False] * k
        for step in range(1, 1 << k):
            t = (step & -step).bit_length() - 1
            if inside[t]:
                inside[t] = False
                cost -= cases[t].cost
                for i in bits[t]:
                    counts[i] -= 1
                    missing += counts[i] == 0
            else:
                inside[t] = True
                cost += cases[t].cost
                for i in bits[t]:
                    missing -= counts[i] == 0
                    counts[i] += 1
            if missing == 0 and (best is None or cost <= best):
                if best is None or cost < best:
                    best, prof = cost, Counter()
                m = f = s = 0
                for u in range(k):
                    if inside[u]:
                        m |= cases[u].mutants
                        f |= cases[u].faults
                        s += 1
                prof[(bin(m).count("1"), bin(f).count("1"), s)] += 1
        return Result(best, prof)
