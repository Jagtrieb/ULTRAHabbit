function normalize(text) {
  return String(text ?? '').toLocaleLowerCase('ru').replaceAll('ё', 'е');
}

export function searchArticlesStub(articles, query) {
  const term = normalize(query).trim();
  if (!term) return articles;
  return articles.filter((article) =>
    normalize(article.title).includes(term) || normalize(article.description).includes(term));
}

export function filterArticles(articles, { tag, priority, from, to }) {
  const start = from ? new Date(`${from}T00:00:00`).getTime() : -Infinity;
  const end = to ? new Date(`${to}T23:59:59.999`).getTime() : Infinity;
  return articles.filter((article) => {
    if (tag && !article.tag_ids?.some((id) => String(id) === tag)) return false;
    if (priority && String(article.priority) !== priority) return false;
    if (from || to) {
      const created = Date.parse(article.created_at);
      return created >= start && created <= end;
    }
    return true;
  });
}
