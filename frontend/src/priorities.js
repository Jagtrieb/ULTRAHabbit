export const priorityLabels = {
  0: 'Без приоритета',
  1: 'Низкий',
  2: 'Средний',
  3: 'Высокий',
};

export function priorityLabel(value) {
  return priorityLabels[value] ?? `Приоритет ${value}`;
}
