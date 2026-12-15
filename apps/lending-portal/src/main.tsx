import { StrictMode, type ReactNode } from 'react';
import { createRoot } from 'react-dom/client';
import { CssBaseline, OxygenUIThemeProvider } from '@wso2/oxygen-ui';
import { AsgardeoProvider } from '@asgardeo/react';
import { App } from './App';
import { LoanClientProvider } from './api/ClientContext';
import { config } from './config';
import { AsgardeoSessionProvider } from './session';
import { theme } from './theme';
import './index.css';

function Themed({ children }: { children: ReactNode }) {
  return (
    <OxygenUIThemeProvider theme={theme}>
      <CssBaseline />
      <LoanClientProvider>{children}</LoanClientProvider>
    </OxygenUIThemeProvider>
  );
}

const root = createRoot(document.getElementById('root')!);

// The check is written out here, not read from config.ts, so the bundler sees `import.meta.env.DEV` (false in a build)
// at the branch itself and removes the fake sign-in from a production build.
if (import.meta.env.DEV && import.meta.env.VITE_DEV_FAKE_AUTH === 'true') {
  void import('./dev/FakeSessionProvider').then(({ FakeSessionProvider }) => {
    root.render(
      <StrictMode>
        <OxygenUIThemeProvider theme={theme}>
          <CssBaseline />
          <FakeSessionProvider>
            <Themed>
              <App />
            </Themed>
          </FakeSessionProvider>
        </OxygenUIThemeProvider>
      </StrictMode>,
    );
  });
} else {
  root.render(
    <StrictMode>
      <AsgardeoProvider
        baseUrl={config.auth.baseUrl}
        clientId={config.auth.clientId}
        afterSignInUrl={config.auth.afterSignInUrl}
        afterSignOutUrl={config.auth.afterSignOutUrl}
        scopes={config.auth.loginScopes}
        // ThunderID issues scopes per resource indicator (RFC 8707). Without this the token falls back to the
        // server-wide default resource and carries none of the lending scopes: the gateway then answers 403 on
        // every call while the sign-in itself looks perfect.
        signInOptions={{ resource: config.auth.audience }}
        // ThunderID, which the SDK knows as AsgardeoV2, with discovery on so every endpoint (end_session included)
        // comes from the server's own document. See apps/portal/src/main.tsx for the whole story.
        platform="AsgardeoV2"
        discovery={{ wellKnown: { enabled: true } }}
        storage="sessionStorage"
        // ThunderID does not echo the nonce back in the id_token; signature, issuer and audience are still checked.
        tokenValidation={{ idToken: { validateIssuer: true, clockTolerance: 30, validate: false } }}
        preferences={{ resolveFromMeta: false, user: { fetchOrganizations: false, fetchUserProfile: false } }}
      >
        <OxygenUIThemeProvider theme={theme}>
          <CssBaseline />
          <AsgardeoSessionProvider>
            <LoanClientProvider>
              <App />
            </LoanClientProvider>
          </AsgardeoSessionProvider>
        </OxygenUIThemeProvider>
      </AsgardeoProvider>
    </StrictMode>,
  );
}
