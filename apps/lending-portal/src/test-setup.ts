import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/react';
import { afterEach } from 'vitest';

// The settings config.ts requires, before any test file imports it.
window.configs = {
  VITE_AUTH__BASE_URL: 'https://idp.test',
  VITE_AUTH__CLIENT_ID: 'test-client',
  VITE_AUTH__AFTER_SIGN_IN_URL: 'http://localhost/oauth/callback',
  VITE_AUTH__AFTER_SIGN_OUT_URL: 'http://localhost',
  VITE_AUTH__LOGIN_SCOPES: 'openid',
  VITE_AUTH__AUDIENCE: 'urn:apex:lending',
  VITE_LOAN_API__BASE_URL: 'https://gw.test/apex-bank',
};

afterEach(() => cleanup());
