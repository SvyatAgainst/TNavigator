import { useEffect, useRef, useState } from 'react';
import { api, SESSION_EXPIRED } from './api';
import { useNavigation, type Screen } from './app/navigation';
import { useProfileBundle } from './app/profileBundle';
import { QuizQuestions, QuizResults } from './components/QuizFlow';
import { AuthScreen } from './components/AuthScreen';
import { ErrorBoundary } from './components/ErrorBoundary';
import { DashboardPlan } from './components/DashboardPlan';
import { ParentDashboard } from './components/ParentDashboard';
import { NationalCatalog } from './components/NationalCatalog';
import { DemoConsole } from './components/DemoConsole';
import type { CatalogMeta, QuizResult, ProfileData, UserInfo } from './types';

type PresetKey = 'spo_combo' | 'school_it' | 'parent_view';

const thisYear = new Date().getFullYear();
const firstCampaign = thisYear + (new Date().getMonth() >= 8 ? 1 : 0);
const SKILLS = ['Python', 'SQL', 'Git', 'HTML/CSS', 'JavaScript', 'Алгоритмы'];

const DEFAULT_PROFILE: ProfileData = {
  label: 'Мой маршрут',
  role: 'school',
  grade: 9,
  fgos_code: null,
  industry: 'ИТ и связь',
  target_profession: null,
  goal_mode: 'college',
  city: 'Москва',
  format_pref: 'Любой',
  gpa: null,
  budget_rub: 0,
  hours_per_week: 5,
  target_year: firstCampaign,
  interests: [],
  skills: [],
  quiz_answers: [],
};

const PRESETS: { key: PresetKey; title: string; sub: string }[] = [
  { key: 'spo_combo', title: 'Студент ИТ-колледжа', sub: 'Вуз по внутренним испытаниям + стажировка Т-Банка' },
  { key: 'school_it', title: 'Школьник 9 класса', sub: 'ИТ-колледж на бюджет или курсы' },
  { key: 'parent_view', title: 'Родитель', sub: 'Стоимость, шансы на бюджет и нагрузка' },
];

const FAQ = [
  ['Нужна ли регистрация?', 'Нет. Выбери роль или открой пример — план и сравнение вариантов доступны сразу. Аккаунт нужен, только чтобы сохранить прогресс.'],
  ['Откуда данные о вузах и сроках?', 'У каждой записи есть источник. Если условия удалось сверить, показываем дату проверки. Изменения подтверждённых правил учитываются в плане.'],
  ['Что будет с выполненными шагами, если план изменится?', 'Они сохранятся. Меняешь время, цели или вуз меняет правила — план пересобирается, а сделанное остаётся сделанным.'],
  ['Куда уходят мои данные?', 'Отдельные оценки остаются в браузере. В профиль передаётся только средний балл. Подбор и пересчёт работают без ИИ.'],
];

export default function App() {
  const { screen, navigate: goTo } = useNavigation();
  const previousScreen = useRef(screen);
  const [meta, setMeta] = useState<CatalogMeta | null>(null);
  const [user, setUser] = useState<UserInfo | null>(null);
  const [profiles, setProfiles] = useState<ProfileData[]>([]);
  const { profile, evaluation, plan, achievements, setProfile, load: loadBundle,
    select: selectBundle, poll: pollBundle, beginMutation: beginBundleUpdate } = useProfileBundle(DEFAULT_PROFILE);
  const [dashTab, setDashTab] = useState<'plan' | 'compare'>('plan');

  const [quizStep, setQuizStep] = useState(0);
  const [quizAnswers, setQuizAnswers] = useState<number[]>([-1, -1, -1]);
  const [quizOutcome, setQuizOutcome] = useState<{
    result: QuizResult;
    answers: number[];
    role: ProfileData['role'];
  } | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [industryId, setIndustryId] = useState(7);
  const [catalogBack, setCatalogBack] = useState<Screen>('home');

  const [quizBack, setQuizBack] = useState<Screen>('home');
  const [formBack, setFormBack] = useState<Screen>('school');
  const [parentFlow, setParentFlow] = useState(false);
  const [isExample, setIsExample] = useState(false);
  const [error, setError] = useState('');
  const [metaError, setMetaError] = useState(false);
  const [restoring, setRestoring] = useState(true);

  // Локальный калькулятор аттестата: оценки не покидают браузер
  const [grades, setGrades] = useState('');
  const [importCode, setImportCode] = useState('');

  const [authMode, setAuthMode] = useState<'login' | 'register'>('login');
  const [authEmail, setAuthEmail] = useState('');
  const [authPass, setAuthPass] = useState('');
  const [authName, setAuthName] = useState('');
  const [authError, setAuthError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const loadMeta = () => {
    setMetaError(false);
    api.getMeta().then(setMeta).catch(() => setMetaError(true));
  };

  const navigate = (next: Screen) => {
    setError('');
    goTo(next);
  };

  useEffect(() => {
    loadMeta();
    localStorage.removeItem('tn_token');
    sessionStorage.removeItem('tn_previous');
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    const expire = () => {
      controller.abort();
      localStorage.removeItem('tn_profile');
      setUser(null);
      setIsExample(false);
      setProfiles([]);
      setParentFlow(false);
      selectBundle({ profile: DEFAULT_PROFILE, evaluation: null, plan: null, achievements: [] });
      setRestoring(false);
      setAuthMode('login');
      setAuthError('Сессия истекла. Войди снова.');
      goTo('auth', true);
    };
    window.addEventListener(SESSION_EXPIRED, expire);
    api.getSession(controller.signal).then(async (session) => {
      if (controller.signal.aborted) return;
      setUser(session.user);
      setIsExample(session.is_example);
      setParentFlow(session.user?.role === 'parent' || session.profiles.some((p) => p.role === 'parent'));
      setProfiles(session.profiles);
      const id = Number(localStorage.getItem('tn_profile'));
      if (!session.user && session.profiles.length === 0 && id) {
        expire();
        return;
      }
      const active = session.profiles.find((p) => p.id === id) ?? session.profiles[0];
      if (active?.id) await loadBundle(active.id, controller.signal);
    }).catch((err) => {
      if (!controller.signal.aborted) setError((err as Error).message);
    }).finally(() => {
      if (!controller.signal.aborted) setRestoring(false);
    });
    return () => {
      controller.abort();
      window.removeEventListener(SESSION_EXPIRED, expire);
    };
  }, [goTo, loadBundle, selectBundle]);

  useEffect(() => {
    if ((screen === 'dashboard' || screen === 'parent') && !restoring && !user && profiles.length === 0 && !error) {
      goTo('auth', true);
    }
  }, [screen, restoring, user, profiles.length, goTo, error]);

  useEffect(() => {
    if (screen === 'quizResult' && !quizOutcome) goTo('quiz', true);
  }, [screen, quizOutcome, goTo]);

  useEffect(() => {
    if (previousScreen.current === screen) return;
    previousScreen.current = screen;
    const main = document.getElementById('content');
    const heading = main?.querySelector<HTMLElement>('h1, h2');
    if (heading) heading.tabIndex = -1;
    (heading ?? main)?.focus({ preventScroll: true });
  }, [screen]);

  useEffect(() => {
    const id = profile.id;
    if (!id || (screen !== 'dashboard' && screen !== 'parent')) return;
    const controller = new AbortController();
    let pending = false;
    const refresh = async () => {
      if (pending || document.visibilityState !== 'visible') return;
      pending = true;
      try { await pollBundle(id, controller.signal); }
      catch { /* The next refresh can recover without hiding the current plan. */ }
      finally { pending = false; }
    };
    document.addEventListener('visibilitychange', refresh);
    const interval = window.setInterval(refresh, 45000);
    return () => {
      controller.abort();
      window.clearInterval(interval);
      document.removeEventListener('visibilitychange', refresh);
    };
  }, [profile.id, screen, pollBundle]);

  const run = async (action: () => Promise<void>) => {
    setLoading(true);
    setError('');
    try { await action(); }
    catch (err) { setError((err as Error).message); }
    finally { setLoading(false); }
  };

  const scrollTo = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: 'smooth' });

  const isParent = parentFlow || user?.role === 'parent';
  const hasProfile = profiles.length > 0;

  // ---------- Действия ----------
  const loadPreset = (key: PresetKey) => run(async () => {
    const res = await api.loadPreset(key);
    if (!isExample) {
      const previous = localStorage.getItem('tn_profile');
      if (previous) sessionStorage.setItem('tn_previous_profile', previous);
    }
    setUser(res.user);
    setIsExample(true);
    setParentFlow(key === 'parent_view');
    setProfiles(res.profiles);
    localStorage.setItem('tn_profile', String(res.active_profile.id));
    selectBundle({ ...res, profile: res.active_profile });
    setDashTab('plan');
    navigate(key === 'parent_view' ? 'parent' : 'dashboard');
  });

  const closeExample = async () => {
    await api.logout(true);
    const previous = sessionStorage.getItem('tn_previous_profile');
    sessionStorage.removeItem('tn_previous_profile');
    localStorage.removeItem('tn_profile');
    const session = await api.getSession();
    setUser(session.user);
    setIsExample(false);
    setProfiles(session.profiles);
    const active = session.profiles.find((item) => item.id === Number(previous)) ?? session.profiles[0];
    const id = active?.id;
    if (id) localStorage.setItem('tn_profile', String(id));
    return session;
  };

  const prepareRole = async (role: 'school' | 'spo' | 'parent') => {
    if (isExample) await closeExample();
    setParentFlow(role === 'parent');
    setGrades('');
    setSearchQuery('');
    selectBundle({
      profile: {
        ...DEFAULT_PROFILE,
        role,
        grade: role === 'spo' ? null : 9,
        goal_mode: role === 'spo' ? 'combo' : 'college',
        label: role === 'parent' ? 'Ребёнок' : 'Мой маршрут',
      },
      plan: null, evaluation: null, achievements: [],
    });
    setFormBack('home');
  };

  const selectRole = (role: 'school' | 'spo' | 'parent') => run(async () => {
    await prepareRole(role);
    navigate(role === 'spo' ? 'student' : role === 'parent' ? 'form' : 'school');
  });

  const startQuiz = () => run(async () => {
    if (screen === 'home') await prepareRole('school');
    if (screen !== 'quizResult') setQuizBack(screen);
    setQuizAnswers([-1, -1, -1]);
    setQuizStep(0);
    navigate('quiz');
  });

  const openCatalog = (from: Screen) => {
    setCatalogBack(from);
    navigate('catalog');
  };

  const finishQuiz = () => run(async () => {
    const result = await api.evaluateQuiz(quizAnswers, profile.role);
    setQuizOutcome({ result, answers: quizAnswers, role: profile.role });
    setProfile((p) => ({ ...p, interests: result.detected_interests, quiz_answers: quizAnswers }));
    navigate('quizResult');
  });

  const requestQuizAdvice = () => {
    if (!quizOutcome) return;
    void run(async () => {
      const { ai_tip: advice } = await api.evaluateQuiz(quizOutcome.answers, quizOutcome.role, true);
      if (!advice) throw new Error('ИИ пока недоступен. Попробуй ещё раз.');
      setQuizOutcome((current) => current === quizOutcome
        ? { ...current, result: { ...current.result, ai_tip: advice } }
        : current);
    });
  };

  const chooseIndustry = (name: string, job?: string) => {
    setProfile((p) => ({
      ...p,
      industry: name,
      target_profession: job ?? (p.industry === name ? p.target_profession : null),
    }));
  };

  const openExistingPlan = async () => {
    const id = Number(localStorage.getItem('tn_profile')) || profiles[0]?.id;
    if (!id) { navigate('home'); return; }
    await run(async () => {
      if (!await loadBundle(id)) return;
      const target = profiles.find((p) => p.id === id);
      navigate(target?.role === 'parent' || user?.role === 'parent' ? 'parent' : 'dashboard');
    });
  };

  const openForm = (from: Screen) => {
    setFormBack(from);
    navigate('form');
  };

  const submitForm = (e: React.FormEvent) => {
    e.preventDefault();
    void run(async () => {
      const res = await api.upsertProfile(profile);
      if (!await loadBundle(res.profile.id!)) return;
      setProfiles((prev) => [...prev.filter((p) => p.id !== res.profile.id), res.profile]);
      setDashTab('compare');
      navigate(isParent ? 'parent' : 'dashboard');
    });
  };

  const importChild = (event: React.FormEvent) => {
    event.preventDefault();
    void run(async () => {
      const res = await api.importProfile(importCode.trim());
      if (!await loadBundle(res.profile.id!)) return;
      setProfiles((prev) => [...prev, res.profile]);
      setImportCode('');
      navigate('parent');
    });
  };

  const refreshActive = async () => {
    if (profile.id) await loadBundle(profile.id);
  };

  const updateBudget = async (budget_rub: number) => {
    const apply = beginBundleUpdate(profile.id);
    const res = await api.upsertProfile({ ...profile, budget_rub });
    apply({ profile: res.profile, evaluation: res.evaluation });
  };

  const softenPace = async (hours: number) => {
    if (!plan) return;
    const apply = beginBundleUpdate(profile.id);
    apply(await api.updatePlanHours(plan.id, hours));
  };

  const submitAuth = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setAuthError(null);
    try {
      if (authMode === 'register') {
        const res = await api.register(authEmail, authPass, authName || 'Друг', isParent ? 'parent' : profile.role, isExample ? undefined : profile.id);
        setUser(res.user);
        setIsExample(false);
        sessionStorage.removeItem('tn_previous_profile');
        setParentFlow(res.user.role === 'parent');
        setProfiles(res.profiles);
        await loadBundle(res.profile.id!);
        setDashTab('plan');
        navigate(res.user.role === 'parent' ? 'parent' : 'dashboard');
      } else {
        const res = await api.login(authEmail, authPass);
        setUser(res.user);
        setIsExample(false);
        sessionStorage.removeItem('tn_previous_profile');
        setParentFlow(res.user.role === 'parent');
        setProfiles(res.profiles);
        if (res.profiles[0]?.id) await loadBundle(res.profiles[0].id);
        setDashTab('plan');
        navigate(res.user.role === 'parent' ? 'parent' : 'dashboard');
      }
      setAuthPass('');
    } catch (err) {
      setAuthError((err as Error).message);
    } finally {
      setLoading(false);
    }
  };

  const logout = () => run(async () => {
    if (isExample) {
      const session = await closeExample();
      setParentFlow(session.user?.role === 'parent' || session.profiles.some((p) => p.role === 'parent'));
    } else {
      await api.logout();
      localStorage.removeItem('tn_profile');
      setUser(null);
      setProfiles([]);
      setParentFlow(false);
    }
    selectBundle({ profile: DEFAULT_PROFILE, evaluation: null, plan: null, achievements: [] });
    navigate('home');
  });

  const industry = meta?.industries.find((i) => i.id === industryId);
  const calcGrades = grades.split(/[^0-9]+/).map(Number).filter((n) => n >= 2 && n <= 5);
  const calcGpa = calcGrades.length ? calcGrades.reduce((a, b) => a + b, 0) / calcGrades.length : null;
  const isSpo = profile.role === 'spo';

  // ---------- Разметка ----------
  return (
    <div id="top" className="shell">
      <a className="skip-link" href="#content">Перейти к содержимому</a>
      <header>
        <button className="logo" onClick={() => navigate('home')}>
          <img src="/assets/logo.jpg" alt="" />
          <span>Т-Навигация</span>
        </button>
        <nav className="main-nav" aria-label="Основная навигация">
          <button onClick={() => navigate('directory')} aria-current={screen === 'directory' ? 'page' : undefined}>Каталог</button>
          {hasProfile && <button onClick={openExistingPlan}>{isParent ? 'Кабинет' : 'Мой план'}</button>}
        </nav>
        <div className="row">
          {user ? <button className="small" disabled={loading} onClick={logout}>{isExample ? 'Закрыть пример' : 'Выйти'}</button> : (
            <button className="small" onClick={() => { setAuthMode('login'); setAuthError(null); navigate('auth'); }}>Войти</button>
          )}
        </div>
      </header>

      <main id="content" tabIndex={-1}>
      {error && <p className="alert bad global-alert" role="alert">{error}</p>}
      {restoring && ['dashboard', 'parent'].includes(screen) && <p role="status">Загружаем маршрут…</p>}
      {!meta && ['quiz', 'catalog', 'industry', 'form'].includes(screen) && (
        <div className="stack narrow">
          <button className="back" onClick={() => navigate('home')}>← На главную</button>
          {metaError ? <><p role="alert">Каталог направлений недоступен.</p><button className="ghost" onClick={loadMeta}>Повторить</button></> :
            <p role="status">Загружаем направления…</p>}
        </div>
      )}

      {screen === 'home' && (
        <>
          <section className="hero">
            <div className="hero-copy">
              <h1>Куда пойти<br />учиться?</h1>
              <p>Подбери колледж, вуз или стажировку и составь план подготовки.</p>
              <div className="row">
                <button className="btn auto" onClick={() => scrollTo('roles')}>Подобрать маршрут</button>
                <button className="hero-link" onClick={() => navigate('directory')}>Открыть каталог →</button>
              </div>
            </div>
            <img src="/assets/hero-transparent.webp" alt="" fetchPriority="high" />
          </section>

          <section id="roles" className="block">
            <h2>Выбери свою роль</h2>
            <div className="three">
              {([
                ['school', 'Школьник', 'Найти направление и варианты учёбы'],
                ['spo', 'Студент СПО', 'Поступить в вуз или найти стажировку'],
                ['parent', 'Родитель', 'Сравнить расходы и сроки'],
              ] as const).map(([role, title, description]) => (
                <button key={role} className="role" disabled={loading} onClick={() => selectRole(role)}>
                  <span><strong>{title}</strong><span className="meta">{description}</span></span>
                  <span className="arrow" aria-hidden="true">→</span>
                </button>
              ))}
            </div>
          </section>

          <section className="block home-guide">
            <div>
              <h2>Как это работает</h2>
              <ol className="how-list">
                <li>Выбери цель и укажи условия</li>
                <li>Сравни подходящие варианты</li>
                <li>Собери план и отмечай шаги</li>
              </ol>
            </div>
            <div className="panel warm">
              <h3>Пока не знаешь, кем стать?</h3>
              <p>Три вопроса помогут выбрать направление.</p>
              <button className="btn auto" onClick={startQuiz}>Пройти тест</button>
            </div>
          </section>

          {meta?.demo_enabled && <section className="block">
            <h2>Посмотреть пример</h2>
            <p className="section-note">Готовые маршруты без регистрации</p>
            <div className="example-list">
              {PRESETS.map((preset) => (
                <button key={preset.key} disabled={loading} onClick={() => loadPreset(preset.key)}>
                  <span><strong>{preset.title}</strong><span className="meta">{preset.sub}</span></span>
                  <span className="arrow" aria-hidden="true">→</span>
                </button>
              ))}
            </div>
          </section>}

          <section id="faq" className="block faq">
            <h2>Частые вопросы</h2>
            {FAQ.map(([q, a]) => (
              <details key={q}>
                <summary><span>{q}</span><span className="plus" aria-hidden="true">+</span></summary>
                <p>{a}</p>
              </details>
            ))}
          </section>
        </>
      )}

      {screen === 'directory' && <ErrorBoundary><NationalCatalog /></ErrorBoundary>}

      {screen === 'school' && (
        <section className="narrow">
          <button className="back" onClick={() => navigate('home')}>← На главную</button>
          <h1>Знаешь, кем хочешь стать?</h1>
          <div className="options">
            <button className="role" onClick={() => openCatalog('school')}>
              <span><strong>Уже знаю</strong><span className="meta">Найти профессию или направление</span></span><span aria-hidden="true">→</span>
            </button>
            <button className="role" onClick={startQuiz}>
              <span><strong>Пока выбираю</strong><span className="meta">Ответить на три вопроса об интересах</span></span><span aria-hidden="true">→</span>
            </button>
          </div>
        </section>
      )}

      {screen === 'student' && (
        <section className="narrow">
          <button className="back" onClick={() => navigate('home')}>← На главную</button>
          <h1>Что планируешь после колледжа?</h1>
          <div className="options">
            {([
              ['vuz', 'Поступить в вуз', 'Проверим, доступны ли внутренние испытания'],
              ['internship', 'Найти стажировку', 'Подберём отборы и задачи для портфолио'],
              ['combo', 'Вуз и стажировка', 'Объединим общие темы в одном плане'],
            ] as const).map(([mode, title, description]) => (
              <button key={mode} className="role"
                onClick={() => { setProfile((p) => ({ ...p, goal_mode: mode })); openForm('student'); }}>
                <span><strong>{title}</strong><span className="meta">{description}</span></span><span aria-hidden="true">→</span>
              </button>
            ))}
          </div>
        </section>
      )}

      {screen === 'quiz' && meta && (
        <QuizQuestions
          {...{ quizStep, quizAnswers, setQuizStep, setQuizAnswers, loading }}
          questions={meta.quiz_questions}
          onBack={() => navigate(quizBack)}
          onFinish={finishQuiz}
        />
      )}
      {screen === 'quizResult' && quizOutcome && (
        <QuizResults
          quizResult={quizOutcome.result}
          adviceAvailable={Boolean(meta?.llm_available)}
          onRequestAdvice={user && !isExample ? requestQuizAdvice : undefined}
          loading={loading}
          onRestart={startQuiz}
          onCatalog={() => openCatalog('quizResult')}
          onChoose={(rec) => {
            setIndustryId(rec.industry_id);
            chooseIndustry(rec.name, rec.jobs[0]);
            openForm('quizResult');
          }}
        />
      )}

      {/* ============ КАТАЛОГ ============ */}
      {screen === 'catalog' && meta && (
        <>
          <button className="back" onClick={() => navigate(catalogBack)}>← Назад</button>
          <h1>Все направления</h1>
          <input
            type="search"
            className="search"
            aria-label="Найди профессию или специальность"
            placeholder="Найди профессию или специальность"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
          <div className="catalog">
            {(() => {
              const q = searchQuery.trim().toLowerCase().replaceAll('ё', 'е');
              const list = meta.industries.filter((ind) =>
                [ind.name, ...ind.jobs].join(' ').toLowerCase().replaceAll('ё', 'е').includes(q),
              );
              if (!list.length) return <p className="note" style={{ gridColumn: '1/-1' }}>Ничего не нашли. Попробуй другое слово.</p>;
              return list.map((ind) => (
                <button key={ind.id} className="cat" onClick={() => { setIndustryId(ind.id); navigate('industry'); }}>
                  <img src={`/assets/${ind.icon}.jpg`} alt="" loading="lazy" decoding="async" />
                  <span>{ind.name}</span>
                  <span className="arrow">›</span>
                </button>
              ));
            })()}
          </div>
        </>
      )}

      {/* ============ НАПРАВЛЕНИЕ ============ */}
      {screen === 'industry' && industry && (
        <>
          <button className="back" onClick={() => navigate('catalog')}>← Все направления</button>
          <h1>{industry.name}</h1>
          <p className="desc">Выбери профессию, чтобы составить план.</p>
          <div className="grid">
            {industry.jobs.map((job) => (
              <button
                key={job}
                aria-pressed={profile.target_profession === job}
                className={`opt ${profile.target_profession === job ? 'active' : ''}`}
                onClick={() => chooseIndustry(industry.name, job)}
              >
                <span className="dot" />
                <span>{job}</span>
              </button>
            ))}
          </div>
          <div className="block stack">
            <div className="panel warm">
              <h2 className="small-heading">Попробуй задание</h2>
              <p>{industry.task}</p>
            </div>
            <button className="btn" onClick={() => { chooseIndustry(industry.name); openForm('industry'); }}>
              Составить план →
            </button>
          </div>
        </>
      )}

      {/* ============ АНКЕТА ============ */}
      {screen === 'form' && meta && (
        <>
          <button className="back" onClick={() => navigate(formBack)}>← Назад</button>
          <h1>{isParent ? 'Профиль ребёнка' : 'Условия подбора'}</h1>
          <div className="narrow">
            <form className="stack" onSubmit={submitForm}>
              <div className="fields">
                {isParent && <label className="full">Имя или подпись профиля
                  <input type="text" required maxLength={120} value={profile.label} onChange={(e) => setProfile({ ...profile, label: e.target.value })} />
                </label>}
                {isSpo ? (
                  <>
                    <label className="full">
                      Код специальности СПО
                      <input type="text" list="fgos" pattern="[0-9]{2}[.][0-9]{2}[.][0-9]{2}" placeholder="Например, 09.02.07"
                        value={profile.fgos_code ?? ''} onChange={(e) => setProfile({ ...profile, fgos_code: e.target.value || null })} />
                      <datalist id="fgos">{meta.fgos_specialties.map((f) => <option key={f.code} value={f.code}>{f.name}</option>)}</datalist>
                      <span className="meta">Можно пропустить. Код нужен для проверки права на внутренние испытания.</span>
                    </label>
                    <label className="full">
                      Направление
                      <select value={profile.industry} onChange={(e) => setProfile({ ...profile, industry: e.target.value })}>
                        {meta.industries.map(({name}) => <option key={name}>{name}</option>)}
                      </select>
                    </label>
                  </>
                ) : (
                  <>
                    <label>
                      Направление
                      <select value={profile.industry} onChange={(e) => setProfile({ ...profile, industry: e.target.value, target_profession: null })}>
                        {meta.industries.map(({name}) => <option key={name}>{name}</option>)}
                      </select>
                    </label>
                    <label>
                      Класс
                      <select value={profile.grade || 9} onChange={(e) => setProfile({ ...profile, grade: Number(e.target.value), goal_mode: Number(e.target.value) < 10 ? 'college' : profile.goal_mode })}>
                        {[7, 8, 9, 10, 11].map((g) => <option key={g} value={g}>{g} класс</option>)}
                      </select>
                    </label>
                  </>
                )}

                {!isSpo && (profile.grade ?? 9) >= 10 && (
                  <label>
                    Куда поступать
                    <select value={profile.goal_mode} onChange={(e) => setProfile({ ...profile, goal_mode: e.target.value as 'college' | 'vuz' })}>
                      <option value="college">В колледж</option>
                      <option value="vuz">В вуз</option>
                    </select>
                  </label>
                )}

                <label>
                  Город
                  <input type="text" list="cities" maxLength={120} value={profile.city} onChange={(e) => setProfile({ ...profile, city: e.target.value })} />
                  <datalist id="cities">{meta.cities.map((c) => <option key={c} value={c} />)}</datalist>
                </label>

                {isSpo ? (
                  <label>
                    Формат
                    <select value={profile.format_pref} onChange={(e) => setProfile({ ...profile, format_pref: e.target.value })}>
                      {['Любой', 'Очно', 'Онлайн'].map((f) => <option key={f}>{f}</option>)}
                    </select>
                  </label>
                ) : (
                  <label>
                    Средний балл
                    <input
                      type="number" step="0.01" min="2" max="5"
                      value={profile.gpa ?? ''}
                      placeholder="Можно пропустить"
                      onChange={(e) => setProfile({ ...profile, gpa: e.target.value ? Number(e.target.value) : null })}
                    />
                  </label>
                )}

                {!isSpo && (
                  <details className="bare full">
                    <summary>Посчитать средний балл по оценкам</summary>
                    <div className="row">
                      <input
                        type="text"
                        aria-label="Оценки через пробел"
                        placeholder="5 4 5 5 4 …"
                        value={grades}
                        onChange={(e) => setGrades(e.target.value)}
                        style={{ flex: 1, marginTop: 0 }}
                      />
                      <button
                        type="button"
                        className="ghost"
                        disabled={calcGpa === null}
                        onClick={() => calcGpa && setProfile({ ...profile, gpa: Number(calcGpa.toFixed(2)) })}
                      >
                        {calcGpa ? `Подставить ${calcGpa.toFixed(2)}` : 'Подставить'}
                      </button>
                    </div>
                    <p className="note" style={{ paddingTop: 8 }}>Считается в браузере — оценки никуда не отправляются.</p>
                  </details>
                )}

                <label>
                  Бюджет на обучение
                  <input type="number" min={0} step={1} required value={profile.budget_rub} onChange={(e) => setProfile({ ...profile, budget_rub: Number(e.target.value) })} />
                  <span className="meta">₽ в год. 0 — только бесплатные варианты</span>
                </label>

                {(isSpo ? profile.goal_mode !== 'internship' : isParent || (profile.grade ?? 9) < 9) && (
                  <label>
                    Год поступления
                    <select value={profile.target_year} onChange={(e) => setProfile({ ...profile, target_year: Number(e.target.value) })}>
                      {Array.from({ length: 5 }, (_, i) => firstCampaign + i).map((y) => <option key={y} value={y}>Лето {y}</option>)}
                    </select>
                  </label>
                )}

                <label className={isSpo ? '' : 'full'}>
                  Время на подготовку: {profile.hours_per_week} ч в неделю
                  <input
                    type="range" min={2} max={profile.hours_per_week > 10 ? 25 : 10}
                    value={profile.hours_per_week}
                    onChange={(e) => setProfile({ ...profile, hours_per_week: Number(e.target.value) })}
                  />
                </label>

                {isSpo && (
                  <div className="full">
                    <label>Что уже умеешь</label>
                    <div className="row" style={{ gap: 8, marginTop: 8 }}>
                      {SKILLS.map((s) => {
                        const on = profile.skills.includes(s);
                        return (
                          <button
                            type="button"
                            key={s}
                            className={`ghost ${on ? 'on' : ''}`}
                            onClick={() => setProfile({ ...profile, skills: on ? profile.skills.filter((x) => x !== s) : [...profile.skills, s] })}
                          >
                            {s}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                )}
              </div>

              <button className="btn" disabled={loading} type="submit">
                {loading ? 'Подбираем…' : 'Показать варианты →'}
              </button>
              <p className="note">Без регистрации. Условия приёма сверяй на сайте учебного заведения.</p>
            </form>
            {isParent && !isExample && !profile.id && (
              <details className="block">
                <summary>Добавить по коду ребёнка</summary>
                <form className="stack" onSubmit={importChild}>
                  <label>Код подборки
                    <input type="text" required minLength={12} maxLength={80}
                      value={importCode} onChange={(e) => setImportCode(e.target.value)} />
                  </label>
                  <button className="ghost" type="submit" disabled={loading}>Импортировать</button>
                </form>
              </details>
            )}
          </div>
        </>
      )}

      {/* ============ ПЛАН ============ */}
      {screen === 'dashboard' && evaluation && (
        <ErrorBoundary key={profile.id}><DashboardPlan
          key={`${profile.id ?? 'new'}-${dashTab}`}
          initialTab={dashTab}
          profile={profile}
          evaluation={evaluation}
          plan={plan}
          achievements={achievements}
          topics={meta?.topics || []}
          beginUpdate={() => beginBundleUpdate(profile.id)}
          onEditProfile={() => openForm('dashboard')}
          onOpenCatalog={() => navigate('directory')}
          isExample={isExample}
          onBack={isParent ? () => navigate('parent') : undefined}
        /></ErrorBoundary>
      )}
      {screen === 'dashboard' && !evaluation && !restoring && (
        <div className="panel warm" style={{ maxWidth: 640, margin: '40px auto' }}>
          <h2 style={{ marginBottom: 0 }}>Плана пока нет</h2>
          <p>Выбери роль на главной или открой готовый пример.</p>
          <button className="btn" onClick={() => navigate('home')}>На главную →</button>
        </div>
      )}

      {/* ============ РОДИТЕЛЬ ============ */}
      {screen === 'parent' && evaluation && (
        <ErrorBoundary key={profile.id}><ParentDashboard
          key={profile.id}
          profiles={profiles.filter((p) => isExample || p.role === 'parent')}
          onEditChild={() => openForm('parent')}
          onAddChild={isExample ? undefined : () => { setProfile({ ...DEFAULT_PROFILE, role: 'parent', label: 'Ребёнок' }); setGrades(''); openForm('parent'); }}
          activeProfile={profile}
          evaluation={evaluation}
          plan={plan}
          onSelectChild={(id) => run(async () => { await loadBundle(id); })}
          onOpenPlan={() => { setDashTab('plan'); navigate('dashboard'); }}
          onUpdateBudget={updateBudget}
          onSoftenPace={softenPace}
        /></ErrorBoundary>
      )}

      {screen === 'parent' && !evaluation && !restoring && (
        <div className="stack narrow">
          <h1>Кабинет родителя</h1>
          <button className="btn auto" onClick={() => selectRole('parent')}>Добавить профиль</button>
        </div>
      )}

      {/* ============ СТЕНД ЗАЩИТЫ ============ */}
      {screen === 'demo' && meta && !meta.demo_enabled && <h1>Стенд отключён</h1>}
      {screen === 'demo' && meta?.demo_enabled && (
        <DemoConsole onAgentUpdated={refreshActive} onOpenSpoPlan={() => loadPreset('spo_combo')} />
      )}

      {screen === 'auth' && (
        <AuthScreen
          {...{ authMode, authEmail, authName, authPass, authError, loading, setAuthMode, setAuthEmail, setAuthName, setAuthPass }}
          onSubmit={submitAuth}
        />
      )}

      </main>
      <footer>
        <span className="meta">Т-Навигация</span>
        <div className="row">
          {meta?.demo_enabled && <button className="link" onClick={() => navigate('demo')}>Стенд защиты</button>}
          <button className="link" onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}>Наверх ↑</button>
        </div>
      </footer>
    </div>
  );
}
