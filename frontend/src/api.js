export async function request(path, { body, method = 'GET', signal } = {}) {
  const headers = {};
  if (body !== undefined) headers['Content-Type'] = 'application/json';

  const result = await fetch(`/api${path}`, {
    method,
    headers,
    signal,
    body: body === undefined ? undefined : JSON.stringify(body),
    cache: 'no-store',
    credentials: 'same-origin',
  });

  if (result.status === 204) return null;
  const data = await result.json().catch(() => null);
  if (!result.ok || data === null) {
    const message = {
      401: 'Проверьте данные для входа или войдите заново.',
      404: 'Доска или запись недоступна.',
      409: 'Данные изменились или такое имя уже занято. Проверьте доску и попробуйте снова.',
      422: 'Проверьте заполнение полей.',
    }[result.status] || 'Сервер недоступен. Попробуйте ещё раз.';
    throw Object.assign(new Error(message), { status: result.status });
  }
  return data;
}

export async function loadBoardData(id, signal) {
  const options = { signal };
  const [board, categories, tags] = await Promise.all([
    request(`/board/${id}`, options),
    request('/category', options),
    request('/tag', options),
  ]);
  const boardCategories = categories.filter((category) => category.board_id === id);
  const categoryIds = new Set(boardCategories.map((category) => category.id));
  const tasks = await request('/task', options);
  return { board, categories: boardCategories, tags, tasks: tasks.filter((task) => categoryIds.has(task.category_id)) };
}
