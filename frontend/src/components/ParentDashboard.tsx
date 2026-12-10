import { useState } from 'react';
import { chanceLevel, fmtDate, fmtRub } from '../format';
import type { ProfileData, EvaluationResult, PlanData, ProgramCard } from '../types';

interface Props {
  profiles: ProfileData[];
  activeProfile: ProfileData;
  evaluation: EvaluationResult;
  plan: PlanData | null;
  onSelectChild: (profileId: number) => Promise<void>;
  onOpenPlan: () => void;
  onEditChild: () => void;
  onAddChild?: () => void;
  onUpdateBudget: (budgetRub: number) => Promise<void>;
  onSoftenPace: (hours: number) => Promise<void>;
}

const STUDY_TYPES = ['college', 'vuz_vi', 'vuz_ege'];
const BUDGETS: [number, string][] = [[0, 'Только бесплатно'], [220000, 'До 220 тыс. ₽'], [450000, 'До 450 тыс. ₽']];

const childName = (p: ProfileData) => p.label.split('·')[0].trim() || p.label;

export function ParentDashboard({
  profiles, activeProfile, evaluation, plan, onSelectChild, onOpenPlan, onUpdateBudget, onSoftenPace, onEditChild, onAddChild,
}: Props) {
  const budget = activeProfile.budget_rub;
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const run = async (fn: () => Promise<void>) => {
    setBusy(true);
    setError('');
    try { await fn(); } catch (err) { setError((err as Error).message); } finally { setBusy(false); }
  };

  // Учебные варианты: подходящие + отсеянные только из-за цены (чтобы сравнить с платным)
  const onlyPrice = (p: ProgramCard) => p.rejection_reasons.every((r) => /Платное|Стоимость/.test(r));
  const study = [...evaluation.recommended, ...evaluation.rejected.filter(onlyPrice)]
    .filter((p) => STUDY_TYPES.includes(p.type));

  const isLocal = (p: ProgramCard) =>
    p.city.toLowerCase() === activeProfile.city.toLowerCase() || /онлайн|удалённо/i.test(p.city + p.format);
  const cheapest = (list: ProgramCard[]) => [...list].sort((a, b) => a.tco_year_rub - b.tco_year_rub)[0];

  const strategies = [
    { title: 'Бюджет в своём городе', pick: cheapest(study.filter((p) => p.annual_cost_rub === 0 && isLocal(p))) },
    { title: 'Бюджет в другом городе', pick: cheapest(study.filter((p) => p.annual_cost_rub === 0 && !isLocal(p))) },
    { title: 'Платное обучение', pick: cheapest(study.filter((p) => p.annual_cost_rub > 0)) },
  ];

  // Календарь дедлайнов — из реальных программ плана и подборки
  const today = new Date().toISOString().slice(0, 10);
  const seen = new Set<number>();
  const deadlines = [...(plan?.selected_programs ?? []), ...evaluation.recommended]
    .filter((p) => !seen.has(p.id) && seen.add(p.id) && p.deadline_date >= today)
    .sort((a, b) => a.deadline_date.localeCompare(b.deadline_date))
    .slice(0, 5);

  const hours = activeProfile.hours_per_week;
  const load = hours > 8
    ? { cls: 'bad', text: 'Высокая нагрузка' }
    : plan?.status === 'overload'
    ? { cls: 'warn', text: 'Не успевает к сроку' }
    : { cls: 'ok', text: 'Нормальный темп' };

  return (
    <div>
      <h1>Кабинет родителя</h1>
      <p className="desc">Сколько стоит учёба, какие шансы и когда подавать документы.</p>

      {error && <p className="alert bad" role="alert">{error}</p>}
      <div className="tabs">
        {profiles.length > 0 && (<>
          {profiles.map((p) => (
            <button
              key={p.id ?? p.label}
              className={p.id === activeProfile.id ? 'active' : ''}
              aria-pressed={p.id === activeProfile.id}
              disabled={busy}
              onClick={() => p.id && run(() => onSelectChild(p.id!))}
            >
              {childName(p)}
            </button>
          ))}
        </>)}
        <button onClick={onEditChild}>Изменить профиль</button>
        {onAddChild && profiles.length < 2 && <button onClick={onAddChild}>Добавить ребёнка</button>}
      </div>

      {/* Короткая сводка */}
      <div className="three">
        <div className="stat">
          <span className="meta">Средний балл</span>
          <span className="big">{activeProfile.gpa?.toFixed(2) ?? '—'}</span>
          <span className="meta">{activeProfile.grade ? `${activeProfile.grade} класс · ` : ''}{activeProfile.city}</span>
        </div>
        <div className="stat">
          <span className="meta">Нагрузка</span>
          <span className="big">{hours} ч<span className="meta" style={{ fontSize: 16 }}> / нед</span></span>
          <span className={`meta ${load.cls}`}><span className={`light ${load.cls}`} />{load.text}</span>
          {hours > 8 && plan && (
            <button className="link" disabled={busy} onClick={() => run(() => onSoftenPace(Math.min(hours, 6)))}>
              Смягчить темп
            </button>
          )}
        </div>
        <div className="stat">
          <span className="meta">План ребёнка</span>
          <span className="big">{plan ? `${plan.done_count} из ${plan.total_steps}` : '—'}</span>
          <button className="link" style={{ alignSelf: 'flex-start' }} onClick={onOpenPlan}>Открыть план →</button>
        </div>
      </div>

      {/* Финансовое сравнение стратегий (TCO) */}
      <section className="block">
        <h2>Сколько это стоит</h2>
        <p className="desc">Обучение за год плюс жильё, транспорт и питание за 10 месяцев.</p>
        <div className="row" style={{ gap: 8, marginBottom: 20 }}>
          <span className="meta">Бюджет семьи:</span>
          {BUDGETS.map(([v, label]) => (
            <button
              key={v}
              className={`ghost ${budget === v ? 'on' : ''}`}
              disabled={busy}
              onClick={() => run(() => onUpdateBudget(v))}
            >
              {label}
            </button>
          ))}
        </div>

        <div className="three">
          {strategies.map(({ title, pick }, i) => (
            <div key={title} className={`panel ${i === 0 ? 'warm' : ''}`} style={{ gap: 10 }}>
              <span className="meta">{title}</span>
              {pick ? (
                <>
                  <span className="big">{pick.tco_year_rub.toLocaleString('ru-RU')} ₽</span>
                  <span className="meta">
                    в год: учёба {fmtRub(pick.annual_cost_rub).toLowerCase()} + жизнь {pick.living_cost_10m_rub.toLocaleString('ru-RU')} ₽
                  </span>
                  <b>{pick.institution}</b>
                  <span className="meta">{pick.city}</span>
                  <span className={`meta ${chanceLevel(pick.budget_chance)}`} style={{ marginTop: 'auto' }}>
                    <span className={`light ${chanceLevel(pick.budget_chance)}`} />
                    {pick.annual_cost_rub === 0 ? `По проходному баллу: ${pick.budget_chance.toLowerCase()}` : budget >= pick.annual_cost_rub ? 'В рамках бюджета семьи' : 'Дороже бюджета семьи'}
                  </span>
                </>
              ) : (
                <span className="meta">Подходящих вариантов нет</span>
              )}
            </div>
          ))}
        </div>

        {study.length > 0 && (
          <details style={{ marginTop: 18 }}>
            <summary><span>Все варианты ({study.length})</span><span className="plus">+</span></summary>
            <div className="scroll">
              <table className="table">
                <thead>
                  <tr><th>Где учиться</th><th>Учёба</th><th>Жизнь, 10 мес.</th><th>Итого в год</th><th>Ориентир по баллу</th></tr>
                </thead>
                <tbody>
                  {[...study].sort((a, b) => a.tco_year_rub - b.tco_year_rub).map((p) => (
                    <tr key={p.id}>
                      <td><b>{p.institution}</b><div className="meta">{p.city}</div></td>
                      <td>{fmtRub(p.annual_cost_rub)}</td>
                      <td>{p.living_cost_10m_rub.toLocaleString('ru-RU')} ₽</td>
                      <td><b>{p.tco_year_rub.toLocaleString('ru-RU')} ₽</b></td>
                      <td><span className={`light ${chanceLevel(p.budget_chance)}`} />{p.budget_chance}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        )}
      </section>

      {/* Дедлайны + памятка */}
      <section className="block two">
        <div className="stack">
          <h2 style={{ marginBottom: 4 }}>Ближайшие сроки</h2>
          {deadlines.length === 0 && <p className="note">Сроков пока нет.</p>}
          {deadlines.map((p) => (
            <div key={p.id} className="line" style={{ borderBottom: '1px solid #eceef2', paddingBottom: 12, alignItems: 'flex-start' }}>
              <span><b>{p.institution}</b><br /><span className="meta">подача документов</span></span>
              <span style={{ whiteSpace: 'nowrap' }}>{fmtDate(p.deadline_date)}</span>
            </div>
          ))}
        </div>

        <div>
          <h2>Памятка</h2>
          <details>
            <summary><span>Какие нужны документы</span><span className="plus">+</span></summary>
            <ul>
              <li>Паспорт и СНИЛС</li>
              <li>Аттестат или диплом СПО</li>
              <li>Медсправка и фотографии — если указаны в правилах приёма</li>
              <li>Дипломы олимпиад — если есть</li>
            </ul>
          </details>
          <details>
            <summary><span>Бюджетные места и льготы</span><span className="plus">+</span></summary>
            <p>Места бывают общие, целевые, особая квота и отдельная квота. Победители перечневых олимпиад могут поступать без экзаменов или получить доп. баллы.</p>
          </details>
          <details>
            <summary><span>Отсрочка: колледж → вуз</span><span className="plus">+</span></summary>
            <p>Проверьте основания для отсрочки отдельно перед поступлением в вуз. Уточнить статус можно в военкомате.</p>
          </details>
          <details>
            <summary><span>Поступление после колледжа без ЕГЭ</span><span className="plus">+</span></summary>
            <p>Внутренние испытания вуза доступны, только если специальность колледжа профильная. Иначе нужен запасной путь через ЕГЭ.</p>
          </details>
          <p className="note" style={{ marginTop: 12 }}>Окончательные условия подтверждает приёмная комиссия.</p>
        </div>
      </section>
    </div>
  );
}
