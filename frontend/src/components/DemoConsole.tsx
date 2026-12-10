import { useEffect, useState } from 'react';
import { api } from '../api';
import { fmtDate } from '../format';
import type { SyntheticStatus, AgentRunResult, BenchmarkResult } from '../types';

interface Props {
  onAgentUpdated: () => Promise<void>;
  onOpenSpoPlan: () => Promise<void>;
}

export function DemoConsole({ onAgentUpdated, onOpenSpoPlan }: Props) {
  const [status, setStatus] = useState<SyntheticStatus | null>(null);
  const [agentRes, setAgentRes] = useState<AgentRunResult | null>(null);
  const [bench, setBench] = useState<BenchmarkResult | null>(null);
  const [adminKey, setAdminKey] = useState('');
  const [useLlm, setUseLlm] = useState(false);
  const [busy, setBusy] = useState<'switch' | 'agent' | 'bench' | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadStatus = () => api.getSyntheticStatus().then(setStatus).catch((e) => setError((e as Error).message));
  useEffect(() => { loadStatus(); }, []);

  const run = async (kind: 'switch' | 'agent' | 'bench', fn: () => Promise<void>) => {
    setBusy(kind);
    setError(null);
    try { await fn(); } catch (e) { setError((e as Error).message); } finally { setBusy(null); }
  };

  const switchVersion = (v: string) => run('switch', async () => { await api.switchSyntheticVuz(v, adminKey); await loadStatus(); });
  const runAgent = () => run('agent', async () => {
    setAgentRes(await api.runAgent(adminKey, useLlm));
    await loadStatus();
    await onAgentUpdated();
  });
  const runBench = () => run('bench', async () => setBench(await api.runBenchmark(adminKey)));

  const model = status?.llm_model || 'LLM';

  return (
    <div>
      <h1>Стенд защиты</h1>
      <p className="desc">Меняем правила вуза → агент находит изменения → план студента пересобирается без потери прогресса.</p>

      {error && <div className="alert bad" style={{ marginBottom: 24 }}><strong>Ошибка</strong><span>{error}</span></div>}

      <label className="block narrow">
        Ключ администратора стенда
        <input type="password" autoComplete="off" value={adminKey} onChange={(event) => setAdminKey(event.target.value)} />
      </label>

      <div className="two">
        {/* 1. Синтетический вуз */}
        <div className="panel">
          <div><h2 className="small-heading">Правила на сайте вуза</h2></div>
          <p className="note">Тестовый вуз «Сириус-Тех». Выбери, какая версия правил сейчас опубликована.</p>
          <div className="options" style={{ width: '100%' }}>
            {status?.versions.map((v) => (
              <button
                key={v.version}
                disabled={!adminKey || busy !== null}
                className={`opt ${status.current_version === v.version ? 'active' : ''}`}
                onClick={() => switchVersion(v.version)}
              >
                <span className="dot" />
                <span className="stack" style={{ gap: 2 }}>
                  <span>{v.label}</span>
                  <span className="meta">до {fmtDate(v.deadline_date)} · балл {v.min_exam_score}</span>
                </span>
              </button>
            ))}
          </div>
          <a className="link" href="/synthetic-vuz" target="_blank" rel="noreferrer">Открыть страницу вуза ↗</a>
        </div>

        {/* 2. Агент */}
        <div className="panel">
          <div><h2 className="small-heading">ИИ-агент</h2></div>
          <p className="note">Читает только публичные страницы — персональные данные в LLM не попадают.</p>
          <label className="row" style={{ fontWeight: 400, cursor: 'pointer', gap: 10 }}>
            <input type="checkbox" disabled={!status?.llm_model} checked={useLlm} onChange={(e) => setUseLlm(e.target.checked)} />
            <span>Живая модель ({model}), без сети — резервный парсер</span>
          </label>
          <button className="btn" disabled={!adminKey || busy !== null} onClick={runAgent}>
            {busy === 'agent' ? 'Проверяем источники…' : 'Запустить проверку'}
          </button>

          {agentRes && (
            <div className="stack" style={{ gap: 10, width: '100%' }}>
              <b>Проверено {agentRes.checked_count} · пересчитано планов: {agentRes.recalculated_plans}</b>
              {agentRes.events.filter((ev) => ev.changed).map((ev, i) => (
                <div key={i} className="alert" style={{ padding: 16 }}>
                  <b>{ev.institution}</b>
                  <span className="meta">{ev.diff_summary}</span>
                </div>
              ))}
              {agentRes.events.every((ev) => !ev.changed) && <span className="meta">Новых изменений не обнаружено.</span>}
              <button className="link" onClick={onOpenSpoPlan}>Открыть план студента →</button>
            </div>
          )}
        </div>
      </div>

      {/* 3. Метрики */}
      <div className="panel block">
        <div className="line" style={{ width: '100%', flexWrap: 'wrap' }}>
          <div><h2 className="small-heading">Метрики на 25 профилях</h2></div>
          <button className="btn auto" disabled={!adminKey || busy !== null} onClick={runBench}>
            {busy === 'bench' ? 'Считаем…' : 'Запустить'}
          </button>
        </div>
        <p className="note">Проверяем ограничения (класс, ФГОС, бюджет, сроки) и пересборку: 6→2 ч, новые правила вуза, новое достижение.</p>

        {bench && (
          <>
            <div className="three" style={{ width: '100%' }}>
              {([
                ['Выполнимые рекомендации', bench.feasible_recommendations_pct, `${bench.constraint_violations} нарушений из ${bench.total_recommended_cards_checked}`],
                ['Успешная пересборка', bench.recalculation_success_pct, `${bench.recalculation_scenarios_tested} сценариев`],
                ['Сохранение прогресса', bench.progress_preservation_pct, 'ни один шаг не потерян'],
              ] as const).map(([label, val, sub]) => (
                <div key={label} className="stat">
                  <span className="meta">{label}</span>
                  <span className="big">{val}%</span>
                  <span className="meta">{sub}</span>
                </div>
              ))}
            </div>
            <details style={{ width: '100%' }}>
              <summary><span>Результаты по профилям</span><span className="plus">+</span></summary>
              <div className="scroll">
                <table className="table">
                  <thead><tr><th>Профиль</th><th>Подходит</th><th>Отсеяно</th><th>При 2 ч/нед</th><th>Прогресс</th></tr></thead>
                  <tbody>
                    {bench.sample_results.map((r, i) => (
                      <tr key={i}>
                        <td>{r.profile}</td>
                        <td>{r.recommended_count}</td>
                        <td>{r.rejected_count}</td>
                        <td className={r.hours_2_status === 'overload' ? 'warn' : 'ok'}>
                          {r.hours_2_status === 'overload' ? 'Перегрузка → решения' : 'Укладывается'}
                        </td>
                        <td className="ok">{r.progress_preserved}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </details>
          </>
        )}
      </div>

      {status && status.snapshots.length > 0 && (
        <details className="block">
          <summary><span>Журнал проверок ({status.snapshots.length})</span><span className="plus">+</span></summary>
          <div className="scroll">
            <table className="table">
              <thead><tr><th>Время</th><th>Парсер</th><th>Что изменилось</th><th>Хэш</th></tr></thead>
              <tbody>
                {status.snapshots.map((s) => (
                  <tr key={s.id}>
                    <td style={{ whiteSpace: 'nowrap' }}>{s.checked_at.replace('T', ' ').slice(0, 16)}</td>
                    <td>{s.parser_mode}</td>
                    <td>{s.diff_summary}</td>
                    <td><code>{s.rules_hash.slice(0, 10)}</code></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}
    </div>
  );
}
