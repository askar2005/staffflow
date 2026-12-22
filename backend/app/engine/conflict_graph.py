"""Graph-based conflict modeling for timetable sessions.

Nodes represent SessionVariables; undirected edges connect sessions that cannot
be scheduled in overlapping periods (shared section, intersecting combined-lab
sections, or disjoint eligible staff/room contention).
"""

from collections import defaultdict

from app.engine.types import SessionVariable


class ConflictGraph:
    """Adjacency-list representation of scheduling conflicts between SessionVariables."""

    def __init__(self, variables: list[SessionVariable]) -> None:
        self.adjacency: dict[str, set[str]] = {v.var_id: set() for v in variables}
        self._variables_by_id: dict[str, SessionVariable] = {v.var_id: v for v in variables}
        self._build_edges(variables)

    def _build_edges(self, variables: list[SessionVariable]) -> None:
        # Index sessions by participating section for O(V + sum(deg)) edge construction
        by_section: dict[str, list[SessionVariable]] = defaultdict(list)
        for var in variables:
            for sec_id in var.section_ids:
                by_section[sec_id].append(var)

        for sec_vars in by_section.values():
            n = len(sec_vars)
            for i in range(n):
                u = sec_vars[i].var_id
                for j in range(i + 1, n):
                    v = sec_vars[j].var_id
                    if u != v:
                        self.adjacency[u].add(v)
                        self.adjacency[v].add(u)

        # Connect variables that share a single exclusive staff or single exclusive room
        by_single_staff: dict[str, list[SessionVariable]] = defaultdict(list)
        by_single_room: dict[str, list[SessionVariable]] = defaultdict(list)
        for var in variables:
            if len(var.eligible_staff_ids) == 1:
                by_single_staff[var.eligible_staff_ids[0]].append(var)
            if len(var.compatible_room_ids) == 1:
                by_single_room[var.compatible_room_ids[0]].append(var)

        for group in list(by_single_staff.values()) + list(by_single_room.values()):
            n = len(group)
            for i in range(n):
                u = group[i].var_id
                for j in range(i + 1, n):
                    v = group[j].var_id
                    if u != v:
                        self.adjacency[u].add(v)
                        self.adjacency[v].add(u)

    def degree(self, var_id: str) -> int:
        return len(self.adjacency.get(var_id, ()))

    def neighbors(self, var_id: str) -> set[str]:
        return self.adjacency.get(var_id, set())

    def are_conflicting(self, var_a: str, var_b: str) -> bool:
        return var_b in self.adjacency.get(var_a, ())

    def greedy_chromatic_lower_bound(self) -> int:
        """Compute a fast greedy coloring upper/conflict density bound for diagnostics."""
        colors: dict[str, int] = {}
        ordered = sorted(
            self.adjacency.keys(),
            key=lambda vid: len(self.adjacency[vid]),
            reverse=True,
        )
        for vid in ordered:
            used = {colors[nb] for nb in self.adjacency[vid] if nb in colors}
            c = 0
            while c in used:
                c += 1
            colors[vid] = c
        return (max(colors.values()) + 1) if colors else 0
