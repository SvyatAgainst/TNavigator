import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

test('a guest can open a plan and refresh its URL without storing a token', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: /Студент ИТ-колледжа.*Вуз по внутренним/ }).click();
  await expect(page).toHaveURL(/\/dashboard$/);
  await expect(page.getByRole('heading', { name: 'Мой план' })).toBeVisible();
  expect(await page.evaluate(() => localStorage.getItem('tn_token'))).toBeNull();
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Мой план' })).toBeVisible();

  await page.route('**/api/profiles/*', (route) => route.fulfill({
    status: 401, json: { detail: 'Сессия истекла' },
  }));
  await page.reload();
  await expect(page).toHaveURL(/\/auth$/);
  await expect(page.getByRole('alert')).toHaveText('Сессия истекла. Войди снова.');
});

test('the catalog hides previous results immediately when a new search starts', async ({ page }) => {
  await page.goto('/catalog');
  const results = page.locator('.directory-list');
  await expect(results.getByRole('listitem').first()).toBeVisible();

  let release = () => {};
  const wait = new Promise<void>((resolve) => { release = resolve; });
  await page.route('**/api/catalog/search?**', async (route) => {
    await wait;
    await route.fulfill({ json: { items: [], total: 0, page_size: 25, regions: [] } });
  });

  await page.getByRole('searchbox').fill('другая программа');
  await expect(page.getByRole('status')).toContainText('Ищем');
  await expect(results.getByRole('listitem')).toHaveCount(0);
  release();
  await expect(page.getByRole('status')).toHaveText('0 записей');
});

test('the API client reports a timeout', async ({ page }) => {
  await page.goto('/auth');
  await page.route('**/api/slow', (route) => route.fulfill({ json: {} }));
  const message = await page.evaluate(async () => {
    const path = '/src/api.ts';
    const { request } = await import(path);
    window.fetch = (_input, options) => new Promise((_resolve, reject) => {
      options?.signal?.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError')), { once: true });
    });
    try { await request('/api/slow', { timeoutMs: 20 }); }
    catch (error) { return (error as Error).message; }
    return '';
  });
  expect(message).toBe('Сервис долго не отвечает. Попробуй ещё раз.');
});

test('catalog navigation and keyboard landmarks pass the accessibility smoke check', async ({ page }) => {
  await page.goto('/catalog');
  await page.keyboard.press('Tab');
  await expect(page.getByRole('link', { name: 'Перейти к содержимому' })).toBeFocused();
  await expect(page.getByRole('group', { name: 'Разделы каталога' }).getByRole('button', { pressed: true })).toHaveText('Вузы');
  const results = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze();
  expect(results.violations).toEqual([]);
});

test('a late refresh cannot overwrite the selected child', async ({ page }) => {
  await page.clock.install();
  await page.goto('/');
  await page.getByRole('button', { name: /Родитель.*Стоимость/ }).click();
  await expect(page.getByRole('button', { name: 'Александра' })).toHaveAttribute('aria-pressed', 'true');

  let release = () => {};
  let indicateRefresh = () => {};
  const wait = new Promise<void>((resolve) => { release = resolve; });
  const refreshStarted = new Promise<void>((resolve) => { indicateRefresh = resolve; });
  let first = true;
  await page.route('**/api/profiles/*', async (route) => {
    if (first) {
      first = false;
      indicateRefresh();
      await wait;
    }
    await route.continue().catch(() => undefined);
  });

  await page.clock.fastForward(46_000);
  await refreshStarted;
  try {
    await page.getByRole('button', { name: 'Максим' }).click();
    await expect(page.getByRole('button', { name: 'Максим' })).toHaveAttribute('aria-pressed', 'true');
  } finally {
    release();
  }
  await expect(page.getByText('4.35')).toBeVisible();
});

test('a signed-in user can request AI advice after seeing the quiz results', async ({ page }) => {
  const signup = await page.request.post('/api/auth/register', {
    headers: { 'X-TN-Browser': '1' },
    data: { email: 'browser-ai@example.org', password: 'test-browser-ai-2026', role: 'school' },
  });
  expect(signup.ok()).toBe(true);
  await page.route('**/api/catalog/meta', async (route) => {
    const response = await route.fetch();
    await route.fulfill({ response, json: { ...await response.json(), llm_available: true } });
  });
  const calls: boolean[] = [];
  await page.route('**/api/quiz/evaluate', async (route) => {
    const request = route.request().postDataJSON();
    calls.push(request.use_llm);
    const response = await route.fetch();
    if (request.use_llm) {
      await route.fulfill({ response, json: { ...await response.json(), ai_tip: 'Начни с небольшого проекта.' } });
    } else {
      await route.fulfill({ response });
    }
  });

  await page.goto('/');
  await page.getByRole('button', { name: 'Пройти тест' }).click();
  for (let question = 0; question < 3; question++) {
    await page.locator('.options button').first().click();
    await page.getByRole('button', { name: question === 2 ? /Показать результат/ : /Дальше/ }).click();
  }
  expect(calls).toEqual([false]);
  await page.getByRole('button', { name: 'Получить совет ИИ' }).click();
  await expect(page.getByRole('status')).toHaveText('Начни с небольшого проекта.');
  expect(calls).toEqual([false, true]);
});
