export function arrangeArticles(articles) {
  return [...articles].sort((first, second) => {
    const firstDate = first.deadline ? Date.parse(first.deadline) : Infinity;
    const secondDate = second.deadline ? Date.parse(second.deadline) : Infinity;
    return firstDate - secondDate || first.id - second.id;
  });
}
