import type { FormEvent } from 'react';

interface Props {
  authMode: 'login' | 'register';
  authEmail: string;
  authName: string;
  authPass: string;
  authError: string | null;
  loading: boolean;
  onSubmit: (event: FormEvent) => void;
  setAuthMode: (mode: 'login' | 'register') => void;
  setAuthEmail: (email: string) => void;
  setAuthName: (name: string) => void;
  setAuthPass: (password: string) => void;
}

export function AuthScreen({
  authMode, authEmail, authName, authPass, authError, loading,
  onSubmit, setAuthMode, setAuthEmail, setAuthName, setAuthPass,
}: Props) {
  return (
    <div className="stack" style={{ maxWidth: 560, margin: '24px auto' }}>
      <div className="panel">
        <h1 style={{ marginBottom: 0 }}>{authMode === 'login' ? 'Вход' : 'Регистрация'}</h1>
        <form className="stack" style={{ width: '100%' }} onSubmit={onSubmit}>
          {authMode === 'register' && (
            <label>
              Как к тебе обращаться
              <input type="text" required value={authName} onChange={(e) => setAuthName(e.target.value)} placeholder="Артём" />
            </label>
          )}
          <label>
            Email
            <input type="email" required value={authEmail} onChange={(e) => setAuthEmail(e.target.value)} />
          </label>
          <label>
            Пароль
            <input type="password" autoComplete={authMode === 'login' ? 'current-password' : 'new-password'} required minLength={authMode === 'register' ? 8 : undefined} value={authPass} onChange={(e) => setAuthPass(e.target.value)} />
          </label>
          {authError && <p role="alert" className="note bad">{authError}</p>}
          <button className="btn" disabled={loading} type="submit">
            {authMode === 'login' ? 'Войти →' : 'Создать аккаунт →'}
          </button>
        </form>
        <button className="link" onClick={() => setAuthMode(authMode === 'login' ? 'register' : 'login')}>
          {authMode === 'login' ? 'Нет аккаунта? Зарегистрироваться' : 'Уже есть аккаунт? Войти'}
        </button>
      </div>
      <p className="note">Нужны только email и имя — никаких телефонов и документов.</p>
    </div>
  );
}
