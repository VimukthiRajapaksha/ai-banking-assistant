import type { ReactNode } from 'react';
import { AppBar, Box, Button, Container, Stack, Toolbar, Typography } from '@wso2/oxygen-ui';
import { Link as RouterLink } from 'react-router';
import { useSession } from '../session';
import { Wordmark } from './brand/Wordmark';

export function Shell({ children }: { children: ReactNode }) {
  const session = useSession();
  return (
    <Box sx={{ minHeight: '100vh', display: 'flex', flexDirection: 'column' }}>
      <a href="#main" style={{ position: 'absolute', left: -9999 }} onFocus={(e) => (e.currentTarget.style.left = '8px')} onBlur={(e) => (e.currentTarget.style.left = '-9999px')}>
        Skip to the page
      </a>
      <AppBar position="static" color="transparent" elevation={0} component="header">
        <Toolbar>
          <Stack direction="row" alignItems="center" spacing={2} sx={{ flexGrow: 1 }}>
            <RouterLink to="/" aria-label="Business loans home" style={{ textDecoration: 'none', color: 'inherit' }}>
              <Wordmark size={22} />
            </RouterLink>
            <Typography variant="subtitle1" color="text.secondary">
              {session.area === 'officer' ? 'Credit officer workbench' : 'Business loans'}
            </Typography>
          </Stack>
          {session.name ? <Typography variant="body2" sx={{ mr: 2 }}>{session.name}</Typography> : null}
          <Button color="inherit" onClick={session.signOut}>Sign out</Button>
        </Toolbar>
      </AppBar>
      <Container component="main" id="main" maxWidth="lg" sx={{ py: 3, flexGrow: 1 }}>
        {children}
      </Container>
    </Box>
  );
}
