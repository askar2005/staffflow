"""Maximum Bipartite Matching (Kuhn's augmenting-path DFS) for capacity feasibility checks.

Matches session hour units to available faculty weekly hour capacity slots (respecting
HOD-verified eligibility and remaining max weekly workload) and to compatible room
period slots before recursive CSP backtracking begins.
"""

from app.engine.types import RoomSpec, SessionVariable, StaffSpec


def _kuhn_max_matching(
    left_nodes: list[str],
    adj: dict[str, list[str]],
) -> dict[str, str]:
    """Return mapping right_node -> left_node for a maximum bipartite matching."""
    match_right: dict[str, str] = {}

    def dfs(u: str, visited: set[str]) -> bool:
        for v in adj.get(u, ()):
            if v in visited:
                continue
            visited.add(v)
            if v not in match_right or dfs(match_right[v], visited):
                match_right[v] = u
                return True
        return False

    for u in left_nodes:
        dfs(u, set())
    return match_right


def check_staff_capacity_matching(
    variables: list[SessionVariable],
    staff_map: dict[str, StaffSpec],
    staff_hours_used: dict[str, int],
) -> tuple[bool, list[str]]:
    """
    Model each required session hour as a left node and each remaining faculty weekly
    teaching-hour unit as a right node. Returns (is_feasible, bottleneck_messages).
    """
    left_nodes: list[str] = []
    adj: dict[str, list[str]] = {}
    hour_to_var: dict[str, SessionVariable] = {}

    # Pre-build right capacity nodes for each active staff member
    staff_slots: dict[str, list[str]] = {}
    for sid, spec in staff_map.items():
        if not spec.is_active:
            continue
        remaining = max(0, spec.max_weekly_hours - staff_hours_used.get(sid, 0))
        staff_slots[sid] = [f"{sid}#{idx}" for idx in range(remaining)]

    for var in variables:
        for hr in range(var.duration_periods):
            node_id = f"{var.var_id}::hr{hr}"
            left_nodes.append(node_id)
            hour_to_var[node_id] = var
            slots: list[str] = []
            for sid in var.eligible_staff_ids:
                slots.extend(staff_slots.get(sid, []))
            adj[node_id] = slots

    matched_right = _kuhn_max_matching(left_nodes, adj)
    matched_left = set(matched_right.values())
    unmatched = [hour_to_var[n] for n in left_nodes if n not in matched_left]
    if not unmatched:
        return True, []

    seen_subjects: set[str] = set()
    messages: list[str] = []
    for var in unmatched:
        if var.subject_code in seen_subjects:
            continue
        seen_subjects.add(var.subject_code)
        messages.append(
            f"Insufficient verified faculty weekly workload capacity for {var.subject_code} "
            f"({var.subject_name}): requires {var.duration_periods}h block(s)."
        )
    return False, messages


def check_room_capacity_matching(
    variables: list[SessionVariable],
    room_map: dict[str, RoomSpec],
    total_teaching_slots_per_week: int,
    room_busy_counts: dict[str, int],
) -> tuple[bool, list[str]]:
    """Verify aggregate room/lab period capacity can cover all required session hours."""
    left_nodes: list[str] = []
    adj: dict[str, list[str]] = {}
    hour_to_var: dict[str, SessionVariable] = {}

    room_slots: dict[str, list[str]] = {}
    for rid, rspec in room_map.items():
        if not rspec.is_active:
            continue
        free_slots = max(0, total_teaching_slots_per_week - room_busy_counts.get(rid, 0))
        room_slots[rid] = [f"{rid}#{idx}" for idx in range(free_slots)]

    for var in variables:
        for hr in range(var.duration_periods):
            node_id = f"{var.var_id}::room_hr{hr}"
            left_nodes.append(node_id)
            hour_to_var[node_id] = var
            slots: list[str] = []
            for rid in var.compatible_room_ids:
                slots.extend(room_slots.get(rid, []))
            adj[node_id] = slots

    matched_right = _kuhn_max_matching(left_nodes, adj)
    matched_left = set(matched_right.values())
    unmatched = [hour_to_var[n] for n in left_nodes if n not in matched_left]
    if not unmatched:
        return True, []

    seen_subjects: set[str] = set()
    messages: list[str] = []
    for var in unmatched:
        if var.subject_code in seen_subjects:
            continue
        seen_subjects.add(var.subject_code)
        messages.append(
            f"Insufficient {var.required_room_type} room capacity/slots per week for "
            f"{var.subject_code} (required min capacity: {var.required_capacity})."
        )
    return False, messages
