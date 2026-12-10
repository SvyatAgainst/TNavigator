import { useEffect } from 'react';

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
 * поэтому пересчёт плана не сдвигает содержимое. Таймер не останавливается
 * на наведении и фокусе — уведомление уходит само по времени, а закрыть его
 * раньше можно кнопкой. Поэтому текст должен быть коротким и не критичным.
 */
export function Toast({ title, message, changes = [], onClose, duration = 9000 }: Props) {
  useEffect(() => {
    const timer = window.setTimeout(onClose, duration);
    return () => window.clearTimeout(timer);
  }, [duration, onClose]);

  return (
    <div className="toast">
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
