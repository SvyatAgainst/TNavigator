import type { ComponentProps } from 'react';

export function safeExternalUrl(value: string | null | undefined): string | null {
  if (!value || !/^https:\/\//i.test(value)) return null;
  try {
    const url = new URL(value);
    return url.protocol === 'https:' && url.hostname && !url.username && !url.password ? url.href : null;
  } catch {
    return null;
  }
}

export function ExternalLink({ href, children, ...props }: ComponentProps<'a'>) {
  const url = href === '/synthetic-vuz' ? href : safeExternalUrl(href);
  return url ? <a {...props} href={url} target="_blank" rel="noreferrer">{children}</a> : <>{children}</>;
}
