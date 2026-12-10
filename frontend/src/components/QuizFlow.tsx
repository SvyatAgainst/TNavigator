import type { Dispatch, SetStateAction } from 'react';
import type { CatalogMeta, QuizResult } from '../types';

interface QuestionsProps {
  quizStep: number;
  quizAnswers: number[];
  questions: CatalogMeta['quiz_questions'];
  loading: boolean;
  setQuizStep: (step: number) => void;
  setQuizAnswers: Dispatch<SetStateAction<number[]>>;
  onBack: () => void;
  onFinish: () => void;
}

export function QuizQuestions({
  quizStep, quizAnswers, questions, loading, setQuizStep, setQuizAnswers, onBack, onFinish,
}: QuestionsProps) {
  return (
    <>
      <button className="back" onClick={() => (quizStep > 0 ? setQuizStep(quizStep - 1) : onBack())}>
        ← {quizStep > 0 ? 'Предыдущий вопрос' : 'Назад'}
      </button>
      <div className="narrow">
        <div className="stack">
          <b>Вопрос {quizStep + 1} из {questions.length}</b>
          <div className="track"><div style={{ width: `${((quizStep + 1) * 100) / questions.length}%` }} /></div>
          <h1 className="question-title">{questions[quizStep].question}</h1>
          <div className="options">
            {questions[quizStep].options.map((opt, idx) => (
              <button
                key={idx}
                aria-pressed={quizAnswers[quizStep] === idx}
                className={`opt ${quizAnswers[quizStep] === idx ? 'active' : ''}`}
                onClick={() => setQuizAnswers((a) => a.map((v, i) => (i === quizStep ? idx : v)))}
              >
                <span className="dot" />
                <span>{opt}</span>
              </button>
            ))}
          </div>
          <button
            className="btn"
            disabled={loading || quizAnswers[quizStep] < 0}
            onClick={() => (quizStep < questions.length - 1 ? setQuizStep(quizStep + 1) : onFinish())}
          >
            {quizStep === questions.length - 1 ? 'Показать результат →' : 'Дальше →'}
          </button>
        </div>
      </div>
    </>
  );
}

interface ResultProps {
  quizResult: QuizResult;
  adviceAvailable: boolean;
  loading: boolean;
  onRequestAdvice?: () => void;
  onRestart: () => void;
  onCatalog: () => void;
  onChoose: (result: QuizResult['recommendations'][number]) => void;
}

export function QuizResults({
  quizResult, adviceAvailable, loading, onRequestAdvice, onRestart, onCatalog, onChoose,
}: ResultProps) {
  return (
    <>
      <button className="back" onClick={onRestart}>← Пройти ещё раз</button>
      <h1>{quizResult.headline}</h1>
      <p className="desc">{quizResult.explanation}</p>
      <div className="three">
        {quizResult.recommendations.map((rec) => (
          <div key={rec.industry_id} className="panel">
            <h2 className="small-heading">{rec.name}</h2>
            <p className="note">Задание на 30 минут: {rec.micro_task}</p>
            <button
              className="btn"
              onClick={() => onChoose(rec)}
            >
              Выбрать →
            </button>
          </div>
        ))}
      </div>
      {adviceAvailable && (
        <section className="panel block narrow" aria-label="Совет ИИ">
          {quizResult.ai_tip ? (
            <p role="status">{quizResult.ai_tip}</p>
          ) : onRequestAdvice ? (
            <button type="button" className="ghost auto" disabled={loading} onClick={onRequestAdvice}>
              {loading ? 'Готовим совет…' : 'Получить совет ИИ'}
            </button>
          ) : (
            <p className="note">Совет ИИ доступен после входа в аккаунт.</p>
          )}
        </section>
      )}
      <div className="block">
        <button className="link" onClick={onCatalog}>Все направления →</button>
      </div>
    </>
  );
}
