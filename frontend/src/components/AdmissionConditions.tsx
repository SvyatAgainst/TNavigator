import { useEffect, useState } from 'react';
import { ExternalLink } from './ExternalLink';
import { api } from '../api';
import { fmtDate } from '../format';
import type { CitySource, ConditionFact, SourceConditions, SourceMonitor } from '../types';

const FACTS: [ConditionFact['kind'], string][] = [
  ['status', 'Статус набора'],
  ['deadline', 'Сроки'],
  ['places', 'Бюджетные места'],
  ['cost', 'Стоимость и оплата'],
  ['exams', 'Испытания и отбор'],
  ['requirements', 'Документы и требования'],
];

export function monitorText(monitor: SourceMonitor) {
  switch (monitor.state) {
    case 'no_site': return 'Сайт не указан в справочнике';
    case 'queued': return 'В очереди на проверку';
    case 'unavailable': return monitor.observed_at ? 'Сайт не ответил · показаны сохранённые данные' : 'Сайт временно недоступен для проверки';
    case 'partial': return 'Часть страниц не ответила';
    case 'reference_only': return 'Официальная карточка найдена · сайт приёмной не ответил';
    case 'page_only': return 'Сайт проверен · условия пока не найдены';
    case 'conditions': return `Условия или документы сверены ${fmtDate(monitor.observed_at)}`;
  }
}

const ISSUE_LABELS: Record<string, string> = {
  timeout: 'Источник не ответил вовремя',
  network: 'Не удалось подключиться',
  certificate: 'Ошибка сертификата сайта',
  restricted: 'Сайт ограничивает автоматические запросы',
  robots_denied: 'Автоматическая проверка закрыта в robots.txt',
  robots_unreachable: 'Не удалось проверить правила доступа сайта',
  address: 'Адрес не отвечает или ведёт за пределы источника',
  not_found: 'Старая ссылка больше недоступна',
  http_error: 'Сервер источника вернул ошибку',
  format: 'Страница опубликована в неподдерживаемом формате',
  size: 'Документ превышает размер для автоматической обработки',
  reference_redirect: 'Страница реестра перенаправляет на другой раздел',
};

function Conditions({ data }: { data: SourceConditions }) {
  const years = [...new Set(
    [...data.facts, ...data.programs, ...data.documents].map((row) => row.year).filter((value) => value !== null),
  )].sort((a, b) => b! - a!);
  const [year, setYear] = useState(years[0] ? String(years[0]) : '');
  const [programQuery, setProgramQuery] = useState('');
  const [showPrograms, setShowPrograms] = useState(false);
  const facts = data.facts.filter((row) => !year || row.year === Number(year));
  const programs = data.programs.filter((row) =>
    (!year || row.year === Number(year)) &&
    `${row.code} ${row.title}`.toLowerCase().includes(programQuery.trim().toLowerCase()),
  );
  const documents = data.documents.filter((row) => !year || row.year === Number(year));
  const campaign = new Date();
  const nextIntake = campaign.getFullYear() + (campaign.getMonth() >= 8 ? 1 : 0);

  return (
    <div className="condition-content">
      <p className="meta">
        {monitorText(data.monitor)}
        {data.monitor.attempted_at && <> · последняя попытка {fmtDate(data.monitor.attempted_at)}</>}
      </p>
      {years.length > 0 && (
        <label className="condition-year">
          Год кампании в источнике
          <select value={year} onChange={(event) => { setYear(event.target.value); setShowPrograms(false); }}>
            <option value="">Все опубликованные годы</option>
            {years.map((value) => <option key={value} value={value!}>{value}</option>)}
          </select>
        </label>
      )}
      {years.length > 0 && years[0]! < nextIntake && <p className="note">Последняя найденная кампания — {years[0]}.</p>}
      {facts.length === 0 && programs.length === 0 && documents.length === 0 && (
        <p className="note">Сроки и требования можно уточнить на странице источника.</p>
      )}
      {FACTS.map(([key, title]) => {
        const list = facts.filter((row) => row.kind === key);
        if (!list.length) return null;
        return (
          <details className="condition-section" key={key}>
            <summary>{title} <span className="meta">{list.length}</span></summary>
            <ul>{list.map((row) => (
              <li key={row.text + row.url + row.year}>
                <span>{row.text}</span>
                <ExternalLink className="meta" href={row.url}>
                  {row.year ? `Источник · ${row.year} ↗` : 'Источник · год не указан ↗'}
                </ExternalLink>
              </li>
            ))}</ul>
          </details>
        );
      })}
      {data.programs.some((row) => !year || row.year === Number(year)) && (
        <details className="condition-section">
          <summary>Направления из источника <span className="meta">{programs.length}</span></summary>
          {data.programs.length > 10 && <label className="condition-year">Поиск направления
            <input type="search" value={programQuery} placeholder="Код или название"
              onChange={(event) => { setShowPrograms(false); setProgramQuery(event.target.value); }} />
          </label>}
          {!programs.length && <p className="note">Направления с таким названием или кодом не найдены.</p>}
          <ul>{(showPrograms ? programs : programs.slice(0, 15)).map((row) => (
            <li key={row.code + row.title + row.year + JSON.stringify(row.attributes ?? [])}>
              <span><b>{row.code}</b> {row.title}</span>
              {row.attributes?.map((field) => <span className="meta" key={field.label + field.value}>{field.label} · {field.value}</span>)}
              <ExternalLink className="meta" href={row.url}>
                {row.year ? `Источник · ${row.year} ↗` : 'Источник · год не указан ↗'}
              </ExternalLink>
            </li>
          ))}</ul>
          {programs.length > 15 && !showPrograms && (
            <button className="link" onClick={() => setShowPrograms(true)}>Показать все направления</button>
          )}
        </details>
      )}
      {documents.length > 0 && (
        <details className="condition-section">
          <summary>Документы <span className="meta">{documents.length}</span></summary>
          <ul>{documents.map((doc) => (
            <li key={doc.url}>
              <ExternalLink href={doc.url}>{doc.title || 'Документ'} ↗</ExternalLink>
              <span className="meta">{[doc.year, doc.checked_at && `проверено ${fmtDate(doc.checked_at)}`].filter(Boolean).join(' · ') || 'Ссылка с сайта'}</span>
            </li>
          ))}</ul>
        </details>
      )}
      {data.changes.length > 0 && (
        <details className="condition-section">
          <summary>Последние изменения <span className="meta">{data.changes.length}</span></summary>
          <ul>{data.changes.map((change) => (
            <li key={change.url + change.detected_at}>
              <span>{fmtDate(change.detected_at)} · {change.kind === 'document' ? 'Изменился документ' : 'Обновилась страница'}</span>
              {change.removed_facts?.map((fact) => <span className="meta" key={fact.text}>Было · {fact.text}</span>)}
              {change.facts.map((fact) => <span className="meta" key={fact.text}>Стало · {fact.text}</span>)}
              <ExternalLink className="meta" href={change.url}>{change.title || 'Источник'} ↗</ExternalLink>
            </li>
          ))}</ul>
        </details>
      )}
      {data.references?.map((row) => (
        <ExternalLink key={row.url} href={row.url}>Официальная карточка в реестре ↗</ExternalLink>
      ))}
      {!!data.issues?.length && (data.monitor.state === 'unavailable' || data.monitor.state === 'reference_only' || data.monitor.state === 'partial') && (
        <details className="condition-section">
          <summary>Результаты проверки источников</summary>
          <ul>{data.issues.map((row) => (
            <li key={row.url}>
              <span>{ISSUE_LABELS[row.reason] || 'Не удалось проверить страницу'}</span>
              <ExternalLink className="meta" href={row.url}>Открыть источник ↗</ExternalLink>
            </li>
          ))}</ul>
        </details>
      )}
      <ExternalLink href={data.url}>Перейти на сайт ↗</ExternalLink>
    </div>
  );
}

export function AdmissionConditions({ sourceId }: { sourceId: string }) {
  const [open, setOpen] = useState(false);
  const [data, setData] = useState<SourceConditions | null>(null);
  const [error, setError] = useState(false);
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    setError(false);
    api.getAdmissionConditions(sourceId, controller.signal).then(setData).catch(() => {
      if (!controller.signal.aborted) setError(true);
    });
    return () => controller.abort();
  }, [open, sourceId, retry]);

  return (
    <details className="condition-panel" onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary>Условия и изменения</summary>
      {error && <p role="alert">Условия не загрузились. <button className="link" onClick={() => setRetry(retry + 1)}>Повторить</button></p>}
      {data ? <Conditions data={data} /> : open && !error && <p role="status">Загружаем условия…</p>}
    </details>
  );
}

export function CitySourceList({ items }: { items: CitySource[] }) {
  return (
    <ul className="monitored-sites">
      {items.map((entry) => (
        <li key={entry.id}>
          <div className="line">
            <ExternalLink href={entry.url}>{entry.title} ↗</ExternalLink>
            <span className="meta">{monitorText(entry.monitor)}</span>
          </div>
          <AdmissionConditions sourceId={entry.id} />
        </li>
      ))}
    </ul>
  );
}
