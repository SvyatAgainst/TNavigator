import { useEffect, useState } from 'react';

interface Props {
  title: string;
  message?: string | null;
  /** Разобранные пункты изменений: показываем списком вместо сплошного текста. */
  changes?: string[];
  onClose: () => void;
  /** Через сколько миллисекунд уведомление исчезнет само. */
  duration?: number;
}

/**
 * Всплывающее подтверждение в углу экрана: не занимает место в разметке,
 * поэтому пересчёт плана не сдвигает содержимое. Таймер останавливается
 * при наведении и фокусе — успеть прочитать длинный текст можно всегда.
 */
export function Toast({ title, message, changes = [], onClose, duration = 9000 }: Props) {
  const [paused, setPaused] = useState(false);

  useEffect(() => {
    if (paused) return;
    const timer = window.setTimeout(onClose, duration);
    return () => window.clearTimeout(timer);
  }, [paused, duration, onClose]);

  return (
    <div
      className="toast"
      onPointerEnter={() => setPaused(true)}
      onPointerLeave={() => setPaused(false)}
      onFocus={() => setPaused(true)}
      onBlur={() => setPaused(false)}
    >
      <div className="toast-body">
        <strong>{title}</strong>
        {changes.length > 0
          ? <ul>{changes.map((c) => <li key={c}>{c}</li>)}</ul>
          : message && <span>{message}</span>}
      </div>
      <button className="toast-close" aria-label="Закрыть уведомление" onClick={onClose}>×</button>
    </div>
  );
}
