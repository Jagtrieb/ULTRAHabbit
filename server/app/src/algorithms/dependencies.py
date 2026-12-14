def creates_cycle(graph: dict[int, list[int]], task_id: int, dependencies: list[int]) -> bool:
    stack = dependencies.copy()
    visited = set()
    while stack:
        current = stack.pop()
        if current == task_id:
            return True
        if current not in visited:
            visited.add(current)
            stack.extend(graph.get(current, []))
    return False
