import '@testing-library/jest-dom/vitest';
import { init, register } from 'svelte-i18n';

// Svelte-i18n synchron mit deutschen Übersetzungen initialisieren
register('de', () => import('$lib/i18n/de.json'));
register('en', () => import('$lib/i18n/en.json'));
init({ fallbackLocale: 'de', initialLocale: 'de' });
