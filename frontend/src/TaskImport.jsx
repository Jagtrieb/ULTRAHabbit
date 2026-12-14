import React, { useState } from 'react';
import { Modal, Notice } from './forms.jsx';

export function TaskImport({ stages, filtered, onImport, onClose }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [count, setCount] = useState(null);

  async function submit(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const file = form.elements.file.files[0];
    if (!file) return setError('Выберите файл.');
    if (file.size > 1_000_000) return setError('Размер файла превышает 1 МБ.');
    const body = new FormData();
    body.append('file', file);
    setBusy(true);
    setError('');
    try {
      const result = await onImport(body, form.elements.stage.value);
      setCount(result.imported);
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  return <Modal title="Импорт задач" onClose={() => !busy && onClose()}>
    {count !== null ? <div className="fields">
      <p role="status">Добавлено задач — {count}.</p>
      {filtered && <p className="muted">Фильтры доски могут скрывать добавленные задачи.</p>}
      <button className="primary" onClick={onClose}>К доске</button>
    </div> : <form className="fields" onSubmit={submit}>
      <p>Загрузите JSON или CSV в кодировке UTF-8. До 1 МБ и 1000 задач.</p>
      <div className="actions">
        <a href="/examples/tasks.json" download>Скачать пример JSON</a>
        <a href="/examples/tasks.csv" download>Скачать пример CSV</a>
      </div>
      {stages.length === 0 ? <p>Сначала добавьте этап в меню «Управление».</p> : <>
        <label>Этап<select name="stage" required disabled={busy}>
          {stages.map((stage) => <option key={stage.id} value={stage.id}>{stage.name}</option>)}
        </select></label>
        <label>Файл<input type="file" name="file" accept=".json,.csv" required disabled={busy}
          onChange={() => setError('')} /></label>
        <p className="muted">Укажите название в поле name или title. Все задачи попадут на выбранный этап.
          Повторная загрузка создаст копии.</p>
        <Notice>{error}</Notice>
        <button className="primary" disabled={busy}>{busy ? 'Загрузка…' : 'Импортировать'}</button>
      </>}
    </form>}
  </Modal>;
}
