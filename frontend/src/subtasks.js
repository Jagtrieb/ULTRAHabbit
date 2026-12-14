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
