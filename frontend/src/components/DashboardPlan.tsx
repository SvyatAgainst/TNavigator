import { useCallback, useEffect, useMemo, useState } from 'react';
import type { Bundle } from '../app/profileBundle';
import { ExternalLink } from './ExternalLink';
import { Toast } from './Toast';
import { api } from '../api';
import { fmtDate, fmtRub, fmtShort, parseChanges, sourceLabel, TYPE_LABEL } from '../format';
import type {
  ProfileData, EvaluationResult, PlanData, AchievementItem, TopicMeta, OverloadOption,
} from '../types';

interface Props {
  initialTab: 'plan' | 'compare';
  profile: ProfileData;
  evaluation: EvaluationResult;
  plan: PlanData | null;
  achievements: AchievementItem[];
  topics: TopicMeta[];
  beginUpdate: () => (changes: Partial<Bundle>) => void;
  onEditProfile: () => void;
  onOpenCatalog: () => void;
  isExample: boolean;
  onBack?: () => void;
}

type Tab = 'plan' | 'compare' | 'portfolio';

const STATUS_TEXT: Record<string, [string, string]> = {
  verified: ['Подтверждено', 'ok'],
  pending: ['Ожидает подтверждения', 'warn'],
  rejected: ['Не прошло проверку', 'bad'],
};

export function DashboardPlan({
  initialTab, profile, evaluation, plan, achievements, topics,
  beginUpdate, onEditProfile, onBack, onOpenCatalog, isExample,
}: Props) {
  const [tab, setTab] = useState<Tab>(plan ? initialTab : 'compare');
  const [selection, setSelectedIds] = useState<number[]>(
    plan?.selected_program_ids ?? [],
  );
  const [hoursDraft, setHoursDraft] = useState(profile.hours_per_week);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [showAll, setShowAll] = useState(false);
  const [shareCode, setShareCode] = useState('');
  const [hiddenAlert, setHiddenAlert] = useState<string | null>(null);
  const selectedIds = selection.filter((id) => evaluation.recommended.some((p) => p.id === id));
  const shown = showAll ? evaluation.recommended : evaluation.recommended.filter((p, index) => index < 3 || selectedIds.includes(p.id));

  useEffect(() => { setHoursDraft(profile.hours_per_week); }, [profile.hours_per_week]);


  const [achKind, setAchKind] = useState<'github' | 'olympiad' | 'certificate'>('github');
  const [achProof, setAchProof] = useState('');
  const [achTopic, setAchTopic] = useState('python_basics');
  const [achError, setAchError] = useState<string | null>(null);

  // ---------- Действия ----------
  const run = async (fn: () => Promise<void>) => {
    setBusy(true);
    setError('');
    try { await fn(); } catch (err) { setError((err as Error).message); } finally { setBusy(false); }
  };

  const toggleProgram = (id: number) =>
    setSelectedIds(
      selectedIds.includes(id) ? selectedIds.filter((x) => x !== id) : [...selectedIds, id],
    );

  const rebuild = (ids = selectedIds) => run(async () => {
    if (!ids.length) return;
    const apply = beginUpdate();
    const res = await api.buildPlan({ profile_id: profile.id, profile: profile.id ? undefined : profile, program_ids: ids });
    apply({ plan: res.plan, profile: res.profile });
    setTab('plan');
  });

  const changeHours = (h: number) => {
    setHoursDraft(h);
    if (!plan || h === profile.hours_per_week) return;
    run(async () => {
      const apply = beginUpdate();
      const res = await api.updatePlanHours(plan.id, h);
      apply(res);
    });
  };

  const toggleStep = (stepId: number, status: string) => plan && run(async () => {
    const apply = beginUpdate();
    const res = await api.toggleStep(plan.id, stepId, status === 'done' ? 'todo' : 'done');
    apply(res);
  });

  const overloadAction = async (opt: OverloadOption) => {
    if (opt.action === 'set_hours' && opt.target_hours) changeHours(opt.target_hours);
    else if (opt.action === 'switch_program' && opt.target_program_id) {
      setSelectedIds([opt.target_program_id]);
      await rebuild([opt.target_program_id]);
    } else if (opt.action === 'focus_program' && opt.target_program_id) {
      setSelectedIds([opt.target_program_id]);
      await rebuild([opt.target_program_id]);
    }
  };

  const addAchievement = (e: React.FormEvent) => {
    e.preventDefault();
    if (!profile.id) { setAchError('Сначала собери план.'); return; }
    setAchError(null);
    const repo = achProof.replace(/\/+$/, '').split('/').pop();
    const title = achKind === 'github' ? `Проект ${repo || 'на GitHub'}` : achKind === 'olympiad' ? 'Диплом олимпиады' : 'Сертификат курса';
    run(async () => {
      try {
        const apply = beginUpdate();
        const res = await api.addAchievement(profile.id!, {
          title, kind: achKind, proof_url_or_code: achProof, covered_topic_slugs: [achTopic],
        });
        apply({ achievements: [res.achievement, ...achievements], plan: res.plan, evaluation: res.evaluation });
        setAchProof('');
      } catch (err) {
        setAchError((err as Error).message);
      }
    });
  };

  const demoVerify = (id: number) => run(async () => {
    const apply = beginUpdate();
    const res = await api.demoVerifyAchievement(id);
    apply({ achievements: achievements.map((a) => (a.id === id ? res.achievement : a)), plan: res.plan });
  });

  // ---------- Граф общих тем по выбранным целям ----------
  const shared = useMemo(() => {
    const map: Record<string, { title: string; hours: number; n: number }> = {};
    let separate = 0;
    for (const c of evaluation.recommended.filter((p) => selectedIds.includes(p.id))) {
      for (const t of c.topics) {
        separate += t.hours;
        if (map[t.slug]) { map[t.slug].n += 1; map[t.slug].hours = Math.max(map[t.slug].hours, t.hours); }
        else map[t.slug] = { title: t.title, hours: t.hours, n: 1 };
      }
    }
    const merged = Object.values(map).reduce((a, b) => a + b.hours, 0);
    return {
      slugs: new Set(Object.entries(map).filter(([, v]) => v.n > 1).map(([k]) => k)),
      titles: Object.values(map).filter((v) => v.n > 1).map((v) => v.title),
      saved: Math.max(0, separate - merged),
    };
  }, [evaluation.recommended, selectedIds]);

  const planIds = plan?.selected_program_ids ?? [];
  const selectionChanged = selectedIds.length !== planIds.length || selectedIds.some((id) => !planIds.includes(id));

  const summary = [
    profile.role === 'spo' ? `СПО ${profile.fgos_code ?? ''}`.trim() : profile.grade ? `${profile.grade} класс` : null,
    profile.city,
    profile.budget_rub === 0 ? 'только бесплатно' : `до ${profile.budget_rub.toLocaleString('ru-RU')} ₽`,
    `${profile.hours_per_week} ч в неделю`,
  ].filter(Boolean).join(' · ');

  const changes = parseChanges(plan?.alert_message);

  // Подтверждения пересчёта («план пересчитан», «достижение учтено») показываем всплывающей
  // подсказкой: они информационные и не должны занимать место в плане. Риск по срокам и
  // просьбу «проверь цели» оставляем на странице — там кнопки разгрузки и постоянный статус.
  const alertKey = plan ? `${plan.id}|${plan.alert_title ?? ''}|${plan.alert_message ?? ''}` : '';
  const hasAlert = !!plan && !!(plan.alert_title || plan.status === 'overload');
  const pageAlert = hasAlert && (plan!.status === 'overload' || plan!.status === 'needs_review');
  const toastAlert = hasAlert && !pageAlert && !!plan!.alert_title && hiddenAlert !== alertKey;
  const closeAlert = useCallback(() => setHiddenAlert(alertKey), [alertKey]);

  return (
    <div>
      <div className="toast-region" role="status" aria-live="polite">
        {toastAlert && (
          <Toast
            title={plan!.alert_title!}
            message={plan!.alert_message}
            changes={changes}
            onClose={closeAlert}
          />
        )}
      </div>
      {onBack && <button className="back" onClick={onBack}>← Кабинет родителя</button>}
      <h1>{tab === 'compare' ? 'Твои варианты' : tab === 'portfolio' ? 'Достижения' : 'Мой план'}</h1>
      <p className="desc">
        {profile.label && profile.label !== 'Мой маршрут' ? `${profile.label} · ` : ''}{summary}{' '}
        <button className="link no-print" style={{ fontSize: 'inherit' }} onClick={onEditProfile}>Изменить</button>
      </p>

      {error && <p className="alert bad" role="alert">{error}</p>}
      {isExample && <p className="note" style={{ marginBottom: 14 }}>Пример маршрута</p>}

      {/* Риск по срокам и просьба сверить цели — единственный «громкий» элемент на странице */}
      {pageAlert && (
        <div className={`alert ${plan!.status === 'overload' ? 'bad' : ''}`} style={{ marginBottom: 28 }}>
          <strong>{plan!.alert_title || 'Не успеваем к дедлайну'}</strong>
          {changes.length > 0 ? (
            <>
              <ul>{changes.map((c) => <li key={c}>{c}</li>)}</ul>
              <span className="note">Выполненные шаги сохранены.</span>
            </>
          ) : (
            plan!.alert_message && <span>{plan!.alert_message}</span>
          )}
          {plan!.overload_options.length > 0 && (
            <div className="row" style={{ gap: 8 }}>
              {plan!.overload_options.map((o) => (
                <button key={o.id} className="ghost" disabled={busy} onClick={() => overloadAction(o)}>{o.label}</button>
              ))}
            </div>
          )}
        </div>
      )}

      <div className="tabs no-print" role="group" aria-label="Разделы маршрута">
        <button className={tab === 'plan' ? 'active' : ''} aria-pressed={tab === 'plan'} onClick={() => setTab('plan')}>
          План{plan ? ` ${plan.done_count}/${plan.total_steps}` : ''}
        </button>
        <button className={tab === 'compare' ? 'active' : ''} aria-pressed={tab === 'compare'} onClick={() => setTab('compare')}>Варианты</button>
        <button className={tab === 'portfolio' ? 'active' : ''} aria-pressed={tab === 'portfolio'} onClick={() => setTab('portfolio')}>Достижения</button>
      </div>

      {/* ============ ПЛАН ============ */}
      {tab === 'plan' && !plan && (
        <div className="panel warm">
          <h2 className="small-heading">План ещё не собран</h2>
          <p>Выбери 1–3 варианта — соберём из них один план.</p>
          <button className="btn auto" onClick={() => setTab('compare')}>Выбрать варианты →</button>
        </div>
      )}

      {tab === 'plan' && plan && (
        <div className="split">
          <div className="stack">
            <div className="stack" style={{ gap: 10 }}>
              <div className="line">
                <b>Выполнено {plan.done_count} из {plan.total_steps}</b>
                <span className={`meta ${plan.status === 'overload' ? 'bad' : ''}`}>
                  {plan.weeks_needed} нед. по плану
                </span>
              </div>
              <div className="track"><div style={{ width: `${plan.total_steps ? (plan.done_count * 100) / plan.total_steps : 0}%` }} /></div>
            </div>

            {plan.shared_topics.length > 0 && (
              <p className="note">
                <span className="tag y">Общая тема</span> готовишь один раз — засчитывается в несколько целей.
                Экономия <b>{plan.saved_hours} ч</b>.
              </p>
            )}

            {plan.steps.map((st) => (
              <div
                key={st.id}
                className={`task ${st.status === 'done' ? 'done' : ''} ${st.status === 'deferred' ? 'deferred' : ''} ${st.added_by_rule_change && st.status !== 'done' ? 'fresh' : ''}`}
              >
                <button
                  className="num"
                  disabled={busy || Boolean(st.covered_by_achievement)}
                  aria-pressed={st.status === 'done'}
                  aria-label={st.status === 'done' ? 'Снять отметку' : 'Отметить выполненным'}
                  onClick={() => toggleStep(st.id, st.status)}
                >
                  {st.status === 'done' ? '✓' : ''}
                </button>
                <div style={{ flex: 1 }}>
                  <h2 className="small-heading">{st.action_title}</h2>
                  <p>{st.deliverable}</p>
                  <div className="meta">
                    {st.status === 'deferred' ? 'Отложено' : st.status === 'done' ? 'Готово' : `Неделя ${st.week_number}`} · {st.hours} ч
                    {st.status === 'todo' && st.due_date && <> · до {fmtShort(st.due_date)}</>}
                    {st.is_shared && <> · <span className="tag y">Общая тема</span></>}
                    {st.added_by_rule_change && <> · <span className="tag y">Новое требование</span></>}
                    {st.covered_by_achievement && <> · <span className="ok">Зачтено портфолио</span></>}
                    {st.action_url && <> · <ExternalLink href={st.action_url}>{st.is_tbank_eco ? 'Курс Т-Образования' : 'Материал'} ↗</ExternalLink></>}
                  </div>
                </div>
              </div>
            ))}
          </div>

          <div className="stack no-print">
            <div className="panel warm">
              <h2 className="small-heading">Время в неделю</h2>
              <div className="big">{hoursDraft} ч</div>
              <input
                aria-label="Часов подготовки в неделю"
                type="range" min={1} max={25} value={hoursDraft}
                disabled={busy}
                onChange={(e) => setHoursDraft(Number(e.target.value))}

              />
              <button className="ghost" disabled={busy || hoursDraft === profile.hours_per_week} onClick={() => changeHours(hoursDraft)}>Обновить план</button>
            </div>

            <div className="panel">
              <h2 className="small-heading">Цели</h2>
              {plan.selected_programs.map((sp) => (
                <div key={sp.id} className="stack" style={{ gap: 2, width: '100%' }}>
                  <span className="meta">{TYPE_LABEL[sp.type] || sp.type}</span>
                  <b>{sp.institution}</b>
                  <span className="meta">
                    до {fmtDate(sp.deadline_date)} · <ExternalLink href={sp.source_url}>{sourceLabel(sp)}</ExternalLink>
                  </span>
                </div>
              ))}
              <div className="row">
                <button className="link" onClick={() => setTab('compare')}>Изменить цели</button>
                <button className="link" onClick={() => window.print()}>Распечатать</button>
              </div>
              {profile.role === 'school' && !isExample && profile.id && (
                <details className="bare">
                  <summary>Поделиться подборкой с родителем</summary>
                  <p className="note">Передадим направление, сроки и бюджет. Код действует 24 часа.</p>
                  <button className="ghost" disabled={busy || Boolean(shareCode)}
                    onClick={() => run(async () => setShareCode((await api.shareProfile(profile.id!)).code))}>Создать код</button>
                  {shareCode && <p className="share-code" role="status">{shareCode}</p>}
                </details>
              )}
            </div>
          </div>
        </div>
      )}

      {/* ============ СРАВНЕНИЕ СТРАТЕГИЙ ============ */}
      {tab === 'compare' && (
        <div className="stack">
          <div className="line" style={{ flexWrap: 'wrap' }}>
            <p>Выбери до трёх целей — объединим их в один план.</p>
            <button
              className="btn auto no-print"
              disabled={busy || !selectedIds.length}
              onClick={() => (plan && !selectionChanged ? setTab('plan') : rebuild())}
            >
              {busy ? 'Собираем…' : plan && !selectionChanged ? 'Открыть план →' : `Собрать план (${selectedIds.length}) →`}
            </button>
          </div>

          {shared.titles.length > 0 && (
            <div className="alert">
              <strong>Общие темы: {shared.titles.join(', ')}</strong>
              <span>Готовишься один раз — засчитывается во все выбранные цели. Экономия {shared.saved} ч.</span>
            </div>
          )}

          {evaluation.recommended.length === 0 && (
            <div className="panel warm">
              <h2 className="small-heading">Ничего не нашлось</h2>
              <p>В подборке нет программ по выбранным условиям.</p>
              <div className="row">
                <button className="btn auto" onClick={onEditProfile}>Изменить анкету</button>
                <button className="ghost" onClick={onOpenCatalog}>Открыть каталог</button>
              </div>
            </div>
          )}

          <div className="two">
            {shown.map((p) => {
              const on = selectedIds.includes(p.id);
              return (
                <article key={p.id} className={`goal ${on ? 'active' : ''}`}>
                  <div className="line">
                    <span className="meta">{p.is_synthetic ? 'Учебный пример' : TYPE_LABEL[p.type]} · {p.city}</span>
                    <label className="goal-select">
                      <input type="checkbox" checked={on} disabled={busy || (!on && selectedIds.length >= 3)}
                        aria-label={`Выбрать ${p.institution} — ${p.title}`} onChange={() => toggleProgram(p.id)} />
                      {on ? 'Выбрано' : 'Выбрать'}
                    </label>
                  </div>
                  <div>
                    <h2 className="small-heading">{p.institution}</h2>
                    <span className="meta">{p.title}</span>
                  </div>
                  <span className="meta">{p.required_hours} ч подготовки · {fmtRub(p.annual_cost_rub)} · до {fmtShort(p.deadline_date)}</span>
                  <details className="bare">
                    <summary>Почему подходит</summary>
                    <ul>{p.fit_reasons.slice(0, 3).map((r) => <li key={r}>{r}</li>)}</ul>
                    {p.topics.length > 0 && <p className="meta">{p.topics.map((t, i) => (
                      <span key={t.slug}>{i ? ', ' : ''}{on && shared.slugs.has(t.slug) ? <mark>{t.title}</mark> : t.title}</span>
                    ))}</p>}
                  </details>
                  {p.warnings[0] && <span className="meta warn">{p.warnings[0]}</span>}
                  <div className="foot">
                    <ExternalLink className="meta" href={p.source_url}>{sourceLabel(p)} · Источник ↗</ExternalLink>
                  </div>
                </article>
              );
            })}
          </div>

          {shown.length < evaluation.recommended.length && (
            <button className="ghost" style={{ alignSelf: 'flex-start' }} onClick={() => setShowAll(true)}>
              Показать все варианты ({evaluation.recommended.length})
            </button>
          )}

          {evaluation.rejected.length > 0 && (
            <details>
              <summary><span>Почему не подошли ещё {evaluation.rejected.length}</span><span className="plus">+</span></summary>
              <div className="stack" style={{ gap: 12 }}>
                {evaluation.rejected.map((p) => (
                  <div key={p.id}>
                    <b>{p.institution}</b> <span className="meta">— {p.title}</span>
                    <div className="meta bad">{p.rejection_reasons.join(' · ')}</div>
                  </div>
                ))}
              </div>
            </details>
          )}
        </div>
      )}

      {/* ============ ПОРТФОЛИО ============ */}
      {tab === 'portfolio' && (
        <div className="split">
          <form className="panel" onSubmit={addAchievement}>
            <h2 className="small-heading">Добавить достижение</h2>
            <label>
              Что добавляем
              <select value={achKind} onChange={(e) => setAchKind(e.target.value as typeof achKind)}>
                <option value="github">Проект на GitHub</option>
                <option value="olympiad">Диплом олимпиады</option>
                <option value="certificate">Сертификат курса</option>
              </select>
            </label>
            <label>
              {achKind === 'github' ? 'Ссылка на репозиторий' : 'Номер диплома или ссылка'}
              <input
                type="text" required value={achProof}
                onChange={(e) => setAchProof(e.target.value)}
                placeholder={achKind === 'github' ? 'https://github.com/user/project' : 'RSOSH-2026-10452'}
              />
            </label>
            <label>
              Какую тему закрывает
              <select value={achTopic} onChange={(e) => setAchTopic(e.target.value)}>
                {topics.map((t) => <option key={t.slug} value={t.slug}>{t.title}</option>)}
              </select>
            </label>
            {achError && <p className="note bad" role="alert">{achError}</p>}
            <button className="btn" disabled={busy} type="submit">{busy ? 'Проверяем…' : 'Проверить и добавить'}</button>
            <p className="note">Проверяем публичный репозиторий через GitHub. Диплом добавляется со статусом ожидания сверки.</p>
          </form>

          <div className="stack">
            {achievements.length === 0 && <p className="note">Пока нет достижений.</p>}
            {achievements.map((a) => {
              const [text, cls] = STATUS_TEXT[a.verification_status] ?? STATUS_TEXT.pending;
              return (
                <div key={a.id} className="panel" style={{ gap: 8 }}>
                  <div className="line" style={{ width: '100%' }}>
                    <b>{a.title}</b>
                    <span className={`meta ${cls}`}><span className={`light ${cls}`} />{text}</span>
                  </div>
                  <span className="meta">{a.verification_details}</span>
                  {a.bonus_points > 0 && <span className="meta"><b>+{a.bonus_points} баллов</b> к поступлению</span>}
                  {isExample && a.kind === 'olympiad' && a.verification_status === 'pending' && (
                    <button className="link" disabled={busy} onClick={() => demoVerify(a.id)}>Подтвердить из реестра (демо)</button>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
