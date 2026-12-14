import React, { useState } from 'react';
import { Modal, Notice } from './forms.jsx';
import { arrangeArticles } from './ordering.js';

const formatDate = new Intl.DateTimeFormat('ru', { day: 'numeric', month: 'short', year: 'numeric' });

export function Board({ view, stages, onEdit, onCreate, onMove, busy }) {
  const [dragged, setDragged] = useState(null);
  const [over, setOver] = useState(null);
  return <div className="lanes">
    {stages.map((stage) => {
      const articles = arrangeArticles(view.tasks.filter((article) => article.category_id === stage.id));
      return <section key={stage.id} className={over === stage.id ? 'lane over' : 'lane'} aria-label={stage.name}
        onDragOver={(event) => {
          if (dragged && dragged.category_id !== stage.id && !busy) {
            event.preventDefault();
            setOver(stage.id);
          }
        }}
        onDragLeave={(event) => { if (!event.currentTarget.contains(event.relatedTarget)) setOver(null); }}
        onDrop={(event) => {
          event.preventDefault();
          if (dragged && dragged.category_id !== stage.id && !busy) onMove(dragged, stage.id);
          setDragged(null);
          setOver(null);
        }}>
        <header className="lane-header"><h2>{stage.name}</h2><span aria-label="Количество статей">{articles.length}</span></header>
        <div className="cards">
          {articles.map((article) => <button key={article.id} className="card" type="button" draggable={!busy}
            onDragStart={(event) => {
              event.dataTransfer.setData('text/plain', String(article.id));
              event.dataTransfer.effectAllowed = 'move';
              setDragged(article);
            }}
            onDragEnd={() => { setDragged(null); setOver(null); }}
            onClick={() => onEdit(article)}>
            <strong>{article.title}</strong>
            {article.description && <span className="card-description">{article.description}</span>}
            {article.deadline && <time dateTime={article.deadline}>{formatDate.format(new Date(article.deadline))}</time>}
          </button>)}
        </div>
        <button className="add" type="button" onClick={() => onCreate(stage.id)}>+ Добавить статью</button>
      </section>;
    })}
    {stages.length === 0 && <p className="muted">На доске пока нет этапов.</p>}
  </div>;
}

export function Admin({ view, stages, shareOnly, onClose, mutate }) {
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [link, setLink] = useState('');
  const [copied, setCopied] = useState(false);
  const [confirming, setConfirming] = useState(null);

  async function run(action) {
    setBusy(true);
    setError('');
    try {
      return await action();
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  function moveStage(index, offset) {
    const stage = stages[index];
    const ordered = stages.filter((item) => item.id !== stage.id);
    const target = index + offset;
    const previous = ordered[target - 1]?.position;
    const next = ordered[target]?.position;
    const position = previous === undefined ? next - 1
      : next === undefined ? previous + 1
        : previous / 2 + next / 2;
    const updatePosition = (item, value) =>
      mutate(`/stages/${item.id}`, 'PATCH', { position: value }, { expected_usn: item.usn });

    run(async () => {
      if (Number.isFinite(position) && position > (previous ?? -Infinity) && position < (next ?? Infinity)) {
        await updatePosition(stage, position);
        return;
      }

      // Older boards can have identical positions from the numeric order field.
      ordered.splice(target, 0, stage);
      for (const [order, item] of ordered.entries()) {
        if (item.position !== order) await updatePosition(item, order);
      }
    });
  }

  return <Modal title={shareOnly ? "Поделиться доской" : "Управление доской"} onClose={() => !busy && onClose()}>
    <div className="fields">
      {!shareOnly && <>
      <form className="field-row" onSubmit={(event) => {
        event.preventDefault();
        const name = new FormData(event.currentTarget).get('name').trim();
        if (name) run(() => mutate('', 'PATCH', { name }, { expected_usn: view.board.usn }));
      }}>
        <label>Название доски<input name="name" defaultValue={view.board.name} maxLength={200} required /></label>
        <button disabled={busy}>Сохранить</button>
      </form>
      <section className="settings-section">
        <h3>Этапы публикации</h3>
        {stages.map((stage, index) => <form key={stage.id} className="stage-form" onSubmit={(event) => {
          event.preventDefault();
          const fields = new FormData(event.currentTarget);
          const name = fields.get('name').trim();
          if (name) run(() => mutate(`/stages/${stage.id}`, 'PATCH', { name },
            { expected_usn: stage.usn }));
        }}>
          <label>Название<input key={stage.name} name="name" defaultValue={stage.name} required maxLength={100} /></label>
          <div className="stage-order" role="group" aria-label={`Порядок этапа «${stage.name}»`}>
            <button type="button" disabled={busy || index === 0} onClick={() => moveStage(index, -1)}
              aria-label={`Поднять этап «${stage.name}»`} title="Поднять">↑</button>
            <button type="button" disabled={busy || index === stages.length - 1} onClick={() => moveStage(index, 1)}
              aria-label={`Опустить этап «${stage.name}»`} title="Опустить">↓</button>
          </div>
          <button type="submit" disabled={busy}>Сохранить</button>
          <button type="button" className="danger" disabled={busy} onClick={() => {
            if (confirming !== stage.id) { setConfirming(stage.id); return; }
            run(() => mutate(`/stages/${stage.id}`, 'DELETE', undefined,
              { base_usn: view.next_usn, expected_usn: stage.usn }));
          }}>{confirming === stage.id ? 'Удалить этап и статьи' : 'Удалить'}</button>
        </form>)}
        <form className="field-row" onSubmit={(event) => {
          event.preventDefault();
          const form = event.currentTarget;
          const name = new FormData(form).get('name').trim();
          if (name) run(async () => {
            const position = stages.length ? Math.max(...stages.map((stage) => stage.position)) + 1 : 0;
            await mutate('/stages', 'POST', { name, position, board_id: view.board.id, client_id: crypto.randomUUID() });
            form.reset();
          });
        }}>
          <label>Новый этап<input name="name" required maxLength={100} /></label>
          <button disabled={busy}>Добавить</button>
        </form>
      </section>
      </>}
      <section className="settings-section">
        <h3>Совместный доступ</h3>
        <p className="muted">По ссылке коллеги с аккаунтом могут редактировать статьи на этой доске.</p>
        <div className="actions">
          <button disabled={busy} onClick={() => run(async () => {
            const { token } = await mutate('/share', 'POST');
            setCopied(false);
            setLink(`${location.origin}${location.pathname}#share/${view.board.id}/${token}`);
          })}>{view.sharing ? 'Заменить ссылку' : 'Создать ссылку'}</button>
          {view.sharing && <button disabled={busy} className="danger" onClick={() => run(async () => {
            await mutate('/share', 'DELETE');
            setLink('');
          })}>Отозвать ссылку</button>}
        </div>
        {link && <label>Ссылка для редактирования<div className="field-row">
          <input readOnly value={link} onFocus={(event) => event.target.select()} />
          <button type="button" onClick={() => run(async () => { await navigator.clipboard.writeText(link); setCopied(true); })}>
            {copied ? 'Скопировано' : 'Копировать'}
          </button>
        </div></label>}
      </section>
      <Notice>{error}</Notice>
    </div>
  </Modal>;
}
