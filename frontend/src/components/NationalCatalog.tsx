import { useEffect, useState } from 'react';
import { ExternalLink } from './ExternalLink';
import { api } from '../api';
import { AdmissionConditions, CitySourceList, monitorText } from './AdmissionConditions';
import { fmtDate, sourceLabel, TYPE_LABEL } from '../format';
import type { CityCoverage, DirectoryKind, DirectoryResult } from '../types';

const TABS: [DirectoryKind, string][] = [
  ['university', 'Вузы'], ['college', 'Колледжи'], ['internship', 'Стажировки'], ['program', 'Программы для плана'],
];

export function NationalCatalog() {
  const [kind, setKind] = useState<DirectoryKind>('university');
  const [query, setQuery] = useState('');
  const [region, setRegion] = useState(() => new URLSearchParams(window.location.search).get('region') ?? 'Москва');
  const [coverage, setCoverage] = useState<CityCoverage[]>([]);
  const [page, setPage] = useState(1);
  const [knownRegions, setKnownRegions] = useState<string[]>([]);
  const [result, setResult] = useState<DirectoryResult | null>(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState('');
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    const searchRegion = kind === 'program' ? '' : region;
    const timer = window.setTimeout(() => {
      api.searchDirectory(kind, query, searchRegion, page, controller.signal).then((response) => {
        if (controller.signal.aborted) return;
        setResult(response);
        if (response.regions.length) setKnownRegions(response.regions);
        setError('');
      }).catch((err) => {
        if (!controller.signal.aborted) setError((err as Error).message);
      }).finally(() => {
        if (!controller.signal.aborted) setBusy(false);
      });
    }, query ? 180 : 0);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [kind, query, region, page, retry]);

  useEffect(() => {
    if (!['', 'Москва', 'Санкт-Петербург'].includes(region)) {
      setCoverage([]);
      return;
    }
    const controller = new AbortController();
    setCoverage([]);
    const update = () => api.getCityCoverage(region, controller.signal).then((response) => {
      if (!controller.signal.aborted) setCoverage(response.cities);
    }).catch(() => undefined);
    void update();
    const timer = window.setInterval(update, 60000);
    return () => { controller.abort(); window.clearInterval(timer); };
  }, [region]);

  const beginSearch = () => {
    setBusy(true);
    setResult(null);
    setError('');
  };

  const changeRegion = (value: string) => {
    beginSearch();
    setRegion(value);
    setPage(1);
    const url = new URL(window.location.href);
    url.searchParams.set('region', value);
    window.history.replaceState(window.history.state, '', url);
  };
  const registry = coverage.find((city) => city.region === region);
  const portals = coverage.flatMap((city) => city.portals);
  const careers = [...new Map(coverage.flatMap((city) => city.career).map((source) => [source.id, source])).values()];
  const regions = [...new Set(['Москва', 'Санкт-Петербург', ...knownRegions, ...(region ? [region] : [])])];

  const pages = result ? Math.max(1, Math.ceil(result.total / result.page_size)) : 1;
  const education = kind === 'university' || kind === 'college';
  const empty = !busy && result?.total === 0;
  const changePage = (next: number) => {
    beginSearch();
    setPage(next);
    document.getElementById('directory-results')?.focus({ preventScroll: true });
    document.getElementById('directory-results')?.scrollIntoView({ block: 'start' });
  };

  return (
    <section className="directory">
      <h1>Каталог по России</h1>
      <div className="tabs" role="group" aria-label="Разделы каталога">
        {TABS.map(([key, title]) => (
          <button key={key} aria-pressed={kind === key} className={kind === key ? 'active' : ''} onClick={() => {
            if (kind === key) return;
            beginSearch();
            setKind(key);
            setQuery('');
            setPage(1);
          }}>{title}</button>
        ))}
      </div>
      <div className="directory-filters">
        <label>
          Поиск
          <input type="search" value={query} maxLength={160} placeholder={education ? 'Название или код специальности' : 'Название, город или регион'}
            onChange={(event) => { beginSearch(); setQuery(event.target.value); setPage(1); }} />
        </label>
        {kind !== 'program' && (
          <label>
            Регион
            <select aria-label="Регион" value={region} onChange={(event) => changeRegion(event.target.value)}>
              <option value="">Все регионы</option>
              {regions.map((name) => <option key={name}>{name}</option>)}
            </select>
          </label>
        )}
      </div>
      {education && registry && (
        <details className="coverage-panel">
          <summary>Мониторинг в городе <span className="meta">{registry.checked_count} из {registry.sites_count} сайтов</span></summary>
          <p className="note">{registry.education_count} организаций и филиалов · условия или документы найдены у {registry.observed_count} · недоступно {registry.unavailable_count}
          {!!registry.reference_count && <> · открыта карточка в реестре у {registry.reference_count}</>}.</p>
          {portals.length > 0 && <CitySourceList items={portals} />}
        </details>
      )}
      <div className="directory-meta" role="status" id="directory-results" tabIndex={-1}>
        {busy ? 'Ищем…' : result && !error ? (
          <>{result.total.toLocaleString('ru-RU')} записей
            {result.year && <> · Справочник из выпуска мониторинга {result.year} года</>}
            {result.synced_at && <> · Обновлено {fmtDate(result.synced_at)}</>}
          </>
        ) : null}
      </div>
      {error && <div className="stack"><p role="alert">{error}</p><button className="ghost" onClick={() => { beginSearch(); setRetry(retry + 1); }}>Повторить</button></div>}
      {kind === 'internship' && result?.sync_state === 'unavailable' && (
        <p className="alert">«Работа России» не обновилась.
          {empty && ' По этому запросу нет доступных объявлений.'}
        </p>
      )}
      {kind === 'internship' && result?.sync_state === 'partial' && <p className="alert">Выгрузка «Работы России» получена частично.</p>}
      {kind === 'internship' && result?.sync_state === 'pending' && <p className="note">Первая синхронизация ещё идёт.</p>}
      {kind === 'program' && <p className="section-note">Подборка для планирования. Условия кампании подтверждает организатор.</p>}
      {empty && !error && (kind !== 'internship' || result.sync_state === 'updated') && (
        <p className="note">Записей по этим условиям нет. Попробуй изменить запрос или регион.</p>
      )}
      {!error && <ul className="directory-list" aria-busy={busy}>
        {result?.items.map((item) => (
          <li key={item.id}>
            <div className="stack">
              <strong>{item.title}</strong>
              <span className="meta">
                {[item.institution, item.city, item.region, item.type && TYPE_LABEL[item.type], item.salary].filter(Boolean).join(' · ')}
              </span>
              {item.source_state && <span className="meta">{sourceLabel(item)}</span>}
              {item.monitor && <span className="meta">{monitorText(item.monitor)}</span>}
              {education && item.monitor && item.monitor.state !== 'no_site' && <AdmissionConditions sourceId={item.id} />}
              {item.valid_until && <span className="meta">Приём заявок до {fmtDate(item.valid_until)}</span>}
              {item.eligibility && <span className="meta">{item.eligibility}</span>}
              {item.publisher && item.publisher !== item.institution && <span className="meta">{item.publisher}</span>}
              {item.program_scope && <span className="meta">Набор открыт по программе · город уточняй в заявке</span>}
              {item.from_employer && !item.program_scope && !item.valid_until && <span className="meta">Срок отклика уточняй на сайте работодателя</span>}
              {item.modified_at && <span className="meta">Обновлено работодателем {fmtDate(item.modified_at)}</span>}
            </div>
            <div className="directory-links">
              <ExternalLink href={item.source_url} aria-label={`Источник — ${item.title}`}>Источник ↗</ExternalLink>
              {item.website && <ExternalLink href={item.website} aria-label={`Сайт организации — ${item.title}`}>Сайт ↗</ExternalLink>}
            </div>
          </li>
        ))}
      </ul>}
      {pages > 1 && !error && (
        <nav className="pagination" aria-label="Страницы каталога">
          <button className="ghost" disabled={busy || page === 1} onClick={() => changePage(page - 1)}>Назад</button>
          <span className="meta">Страница {page} из {pages}</span>
          <button className="ghost" disabled={busy || page === pages} onClick={() => changePage(page + 1)}>Дальше</button>
        </nav>
      )}
      {kind === 'internship' && careers.length > 0 && (
        <section className="block directory-careers">
          <h2>Карьерные источники</h2>
          <CitySourceList items={careers} />
        </section>
      )}
      {result && (
        <p className="note directory-attribution">
          {education && 'Справочник организаций. Параметры приёма публикует приёмная комиссия. '}
          {result.source_url ? <ExternalLink href={result.source_url}>{result.source} ↗</ExternalLink> : result.source}
          {education && ' · CC BY 4.0'}
        </p>
      )}
    </section>
  );
}
