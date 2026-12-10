import { useLayoutEffect } from 'react';

/** Заголовки и лид-абзацы, которые плавно выезжают снизу при прокрутке. */
const REVEAL_SELECTOR = 'h1, h2, .desc, .hero p, .section-note';

/** Сколько соседних элементов могут появиться с задержкой друг за другом. */
const MAX_STAGGER = 3;
const STAGGER_MS = 500;

/**
 * Доля элемента, после которой он считается «появившимся».
 * Порог выше нуля нужен как гистерезис: спрятать текст можно только когда
 * он полностью ушёл за край экрана, иначе на границе он бы мигал.
 */
const REVEAL_RATIO = 0.12;

/**
 * Наблюдает за текстом внутри контейнера и переключает `is-revealed`:
 * элемент выезжает каждый раз, когда попадает в зону видимости при прокрутке,
 * и снова прячется, когда полностью уходит за край экрана.
 * Начальное скрытие задаётся CSS через класс `reveal-ready` на <html>,
 * поэтому без JS текст остаётся видимым.
 */
export function useTextReveal(containerId: string) {
  useLayoutEffect(() => {
    const container = document.getElementById(containerId);
    const supported = 'IntersectionObserver' in window;
    const allowed = !window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (!container || !supported || !allowed) return;

    const observer = new IntersectionObserver((entries) => {
      let index = 0;
      for (const entry of entries) {
        const element = entry.target as HTMLElement;
        // Полностью за краем экрана — прячем, чтобы в следующий раз сыграть заново.
        if (!entry.isIntersecting) {
          element.classList.remove('is-revealed');
          continue;
        }
        // Мёртвая зона между краем экрана и порогом: ничего не меняем.
        if (entry.intersectionRatio < REVEAL_RATIO) continue;
        if (element.classList.contains('is-revealed')) continue;
        element.style.setProperty('--reveal-delay', `${Math.min(index, MAX_STAGGER) * STAGGER_MS}ms`);
        element.classList.add('is-revealed');
        index += 1;
      }
    }, { threshold: [0, REVEAL_RATIO] });

    // Наблюдаемые узлы. Set, а не WeakSet: освобождаем удалённые из DOM элементы
    // вручную, чтобы они не копились при смене экранов.
    const observed = new Set<HTMLElement>();
    let frame = 0;

    const register = () => {
      frame = 0;
      // Экраны сменяются, старые узлы уходят из DOM — снимаем их с наблюдения.
      observed.forEach((element) => {
        if (element.isConnected) return;
        observer.unobserve(element);
        observed.delete(element);
      });
      container.querySelectorAll<HTMLElement>(REVEAL_SELECTOR).forEach((element) => {
        if (observed.has(element)) return;
        observed.add(element);
        observer.observe(element);
      });
    };

    register();
    const mutations = new MutationObserver(() => {
      if (frame) return;
      frame = requestAnimationFrame(register);
    });
    mutations.observe(container, { childList: true, subtree: true });

    return () => {
      if (frame) cancelAnimationFrame(frame);
      observer.disconnect();
      mutations.disconnect();
    };
  }, [containerId]);
}
