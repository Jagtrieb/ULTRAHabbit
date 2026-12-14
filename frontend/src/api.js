export async function request(path, { body, method = 'GET', signal } = {}) {
  const headers = {};
  const isForm = body instanceof FormData;
  if (body !== undefined && !isForm) headers['Content-Type'] = 'application/json';

  const result = await fetch(`/api${path}`, {
    method,
    headers,
    signal,
    body: isForm ? body : JSON.stringify(body),
    cache: 'no-store',
    credentials: 'same-origin',
  });

  if (result.status === 204) return null;
  const data = await result.json().catch(() => null);
  if (!result.ok || data === null) {
    const message = data?.detail?.import ?? data?.detail?.dependency ?? {
      401: 'Проверьте данные для входа или войдите заново.',
      404: 'Доска или запись недоступна.',
      409: 'Данные изменились или такое имя уже занято. Проверьте доску и попробуйте снова.',
      413: 'Размер файла превышает 1 МБ.',
      422: 'Проверьте заполнение полей.',
    }[result.status] ?? 'Сервер недоступен. Попробуйте ещё раз.';
    throw Object.assign(new Error(message), { status: result.status });
  }
  return data;
}

export async function loadBoardData(id, signal, query = '') {
  const data = await request(`/board/${id}/content${query ? '?' + query : ''}`, { signal });
  const params = new URLSearchParams(query);
  const filtered = ['search', 'status', 'priority', 'tag_id', 'deadline_from', 'deadline_to'].some((key) => params.has(key));
  return { ...data, filtered };
}
