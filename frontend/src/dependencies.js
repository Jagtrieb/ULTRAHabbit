// A task cannot depend on itself or on any task that already needs it.
export function dependencyChoices(tasks, taskId) {
  if (taskId == null) return tasks;
  const parents = new Map();
  for (const task of tasks) {
    for (const id of task.dependency_ids ?? []) {
      if (!parents.has(id)) parents.set(id, []);
      parents.get(id).push(task.id);
    }
  }

  const excluded = new Set([taskId]);
  const stack = [taskId];
  while (stack.length) {
    for (const parent of parents.get(stack.pop()) ?? []) {
      if (excluded.has(parent)) continue;
      excluded.add(parent);
      stack.push(parent);
    }
  }
  return tasks.filter((task) => !excluded.has(task.id));
}

export function isBlocked(task, tasksById, blockedIds) {
  if (blockedIds?.has(task.id)) return true;
  return (task.dependency_ids ?? []).some((id) => {
    const dependency = tasksById.get(id);
    // Hidden dependencies are checked by the server before filtering.
    return dependency ? !dependency.status : !blockedIds;
  });
}
