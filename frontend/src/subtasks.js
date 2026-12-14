function storageKey(userId, boardId) {
  return `ultrapublisher:subtasks:${userId}:${boardId}`;
}

export function readSubtasks(userId, boardId) {
  try {
    const stored = JSON.parse(localStorage.getItem(storageKey(userId, boardId)) ?? '{}');
    return stored && typeof stored === 'object' && !Array.isArray(stored) ? stored : {};
  } catch {
    return {};
  }
}

export function appendSubtask(userId, boardId, taskId, title) {
  const stored = readSubtasks(userId, boardId);
  const children = [...(stored[taskId] ?? []), { id: crypto.randomUUID(), title }];
  localStorage.setItem(storageKey(userId, boardId), JSON.stringify({ ...stored, [taskId]: children }));
  return children;
}

export function groupSubtasks(tasks, localByParent) {
  const tasksById = new Map(tasks.map((task) => [task.id, task]));
  const hiddenTaskIds = new Set();
  const childrenByTask = new Map();
  for (const task of tasks) {
    const dependencies = (task.dependency_ids ?? [])
      .map((id) => tasksById.get(id))
      .filter((child) => child && child.id !== task.id);
    for (const child of dependencies) hiddenTaskIds.add(child.id);
    childrenByTask.set(task.id, [...dependencies, ...(localByParent[task.id] ?? [])]);
  }
  return { childrenByTask, hiddenTaskIds };
}
