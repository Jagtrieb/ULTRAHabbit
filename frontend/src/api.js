export async function request(path, { token, share, body, method = 'GET', signal } = {}) {
  const headers = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  if (share) headers['X-Board-Share'] = share;
  if (body !== undefined) headers['Content-Type'] = 'application/json';

  const result = await fetch(`/api${path}`, {
    method,
    headers,
    signal,
    body: body === undefined ? undefined : JSON.stringify(body),
    cache: 'no-store',
  });

  if (result.status === 204) return null;
  const data = await result.json().catch(() => null);
  if (!result.ok || data === null) {
    const message = {
      401: 'Проверьте данные для входа или войдите заново.',
      404: 'Доска или запись недоступна. Возможно, ссылку уже отозвали.',
      409: 'Данные изменились или такое имя уже занято. Проверьте доску и попробуйте снова.',
      422: 'Проверьте заполнение полей.',
    }[result.status] || 'Сервер недоступен. Попробуйте ещё раз.';
    throw Object.assign(new Error(message), { status: result.status });
  }
  return data;
}
