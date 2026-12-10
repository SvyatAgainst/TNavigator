import { useCallback, useEffect, useState } from 'react';

const paths = {
  home: '/',
  school: '/school',
  student: '/student',
  quiz: '/quiz',
  quizResult: '/quiz/result',
  catalog: '/directions',
  industry: '/industry',
  form: '/form',
  dashboard: '/dashboard',
  parent: '/parent',
  demo: '/demo-console',
  auth: '/auth',
  directory: '/catalog',
};

export type Screen = keyof typeof paths;
const routes = new Map(Object.entries(paths).map(([screen, path]) => [path, screen as Screen]));

export function readScreen(pathname: string): Screen {
  return routes.get(pathname.replace(/\/+$/, '') || '/') ?? 'home';
}

export function useNavigation() {
  const [screen, setScreen] = useState(() => readScreen(window.location.pathname));

  useEffect(() => {
    const onPop = () => setScreen(readScreen(window.location.pathname));
    window.addEventListener('popstate', onPop);
    return () => window.removeEventListener('popstate', onPop);
  }, []);

  const navigate = useCallback((next: Screen, replace = false) => {
    if (window.location.pathname !== paths[next]) {
      if (replace) window.history.replaceState(null, '', paths[next]);
      else window.history.pushState(null, '', paths[next]);
    }
    setScreen(next);
    window.scrollTo({ top: 0 });
  }, []);

  return { screen, navigate };
}
