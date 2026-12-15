import { useEffect } from 'react';
import { Box, CircularProgress, Typography } from '@wso2/oxygen-ui';
import { SignedOut, useAsgardeo } from '@asgardeo/react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router';
import { AutoSignIn } from './auth/AutoSignIn';
import { takeReturnTo } from './auth/returnTo';
import { clearSignInMarker } from './auth/signInMarker';
import { config, DEV_FAKE_AUTH } from './config';
import { Shell } from './components/Shell';
import { useSession } from './session';
import { Apply } from './pages/owner/Apply';
import { MyApplications } from './pages/owner/MyApplications';
import { OwnerApplicationPage } from './pages/owner/OwnerApplicationPage';
import { Queue } from './pages/officer/Queue';
import { Review } from './pages/officer/Review';

function CenteredScreen({ children }: { children: React.ReactNode }) {
  return <Box sx={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>{children}</Box>;
}

function NoAccess() {
  return (
    <Box sx={{ py: 6 }}>
      <Typography variant="h5" component="h1" gutterBottom>You don't have access yet</Typography>
      <Typography color="text.secondary">Your sign-in is not set up for business loans. Please ask your administrator for access.</Typography>
    </Box>
  );
}

/** Only used with the real sign-in: the callback route's housekeeping and the redirect to the identity server. */
function RealGate({ children }: { children: React.ReactNode }) {
  const { isInitialized, isSignedIn } = useAsgardeo();
  useEffect(() => {
    if (!isSignedIn) return;
    clearSignInMarker();
    // The callback route has served its purpose; replaceState, so the used code is not a history entry.
    if (window.location.pathname === config.auth.callbackPath) window.history.replaceState({}, '', takeReturnTo());
  }, [isSignedIn]);
  if (!isInitialized) return <CenteredScreen><CircularProgress /></CenteredScreen>;
  return (
    <>
      <SignedOut><CenteredScreen><AutoSignIn /></CenteredScreen></SignedOut>
      {isSignedIn ? children : null}
    </>
  );
}

export function Routed() {
  const session = useSession();
  if (!session.ready) return <CenteredScreen><CircularProgress /></CenteredScreen>;
  return (
    <BrowserRouter basename={import.meta.env.BASE_URL.replace(/\/$/, '') || undefined}>
      <Shell>
        {session.area === 'none' ? (
          <NoAccess />
        ) : session.area === 'owner' ? (
          <Routes>
            <Route path="/" element={<MyApplications />} />
            <Route path="/apply" element={<Apply />} />
            <Route path="/applications/:id" element={<OwnerApplicationPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        ) : (
          <Routes>
            <Route path="/" element={<Queue />} />
            <Route path="/review/:id" element={<Review />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        )}
      </Shell>
    </BrowserRouter>
  );
}

export function App() {
  // With the development fake sign-in there is no identity server: the provider has already chosen a person.
  if (DEV_FAKE_AUTH) return <Routed />;
  return <RealGate><Routed /></RealGate>;
}
