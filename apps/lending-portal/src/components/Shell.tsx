import { useEffect, useState, type ReactNode } from 'react';
import { AppShell, Box, Footer, useMediaQuery, useTheme } from '@wso2/oxygen-ui';
import { useSession } from '../session';
import { SideNav } from './layout/SideNav';
import { TopAppBar } from './layout/TopAppBar';

/** Read once per page load: the year cannot change mid-session in a way that matters. */
const COPYRIGHT_YEAR = new Date().getFullYear();

/** The same shell as the retail app (Oxygen UI's AppShell): header, side menu, content, footer. */
export function Shell({ children }: { children: ReactNode }) {
  const session = useSession();
  const theme = useTheme();
  // AppShell keeps its own collapsed state, which a Sidebar we drive ourselves never sees, so the phone behaviour is ours:
  // closed to start with on a narrow screen, and closed again after a choice is made.
  const mobile = useMediaQuery(theme.breakpoints.down('md'));
  const [navOpen, setNavOpen] = useState(!mobile);
  // A window that narrows to phone width, or a device turned on its side, closes the menu (and widening opens it).
  useEffect(() => setNavOpen(!mobile), [mobile]);
  return (
    <>
      <a href="#main-content" style={{ position: 'absolute', left: -9999, zIndex: 2000 }} onFocus={(e) => (e.currentTarget.style.left = '8px')} onBlur={(e) => (e.currentTarget.style.left = '-9999px')}>
        Skip to the page
      </a>
      <AppShell collapseOnSelectOnMobile>
        <AppShell.Navbar>
          <TopAppBar navOpen={navOpen} onToggleNav={() => setNavOpen((v) => !v)} />
        </AppShell.Navbar>
        {session.area === 'none' ? null : (
          <AppShell.Sidebar>
            <SideNav open={navOpen} area={session.area} onChosen={() => mobile && setNavOpen(false)} />
          </AppShell.Sidebar>
        )}
        <AppShell.Main>
          {/* AppShell's content area is a flex row: without these the page shrinks to its widest table. */}
          <Box id="main-content" tabIndex={-1} sx={{ flex: 1, minWidth: 0, pt: 4, pb: 8, px: { xs: 2, md: 4 }, outline: 'none' }}>
            {children}
          </Box>
        </AppShell.Main>
        <AppShell.Footer>
          <Footer>
            <Footer.Copyright>© {COPYRIGHT_YEAR} Apex Bank</Footer.Copyright>
          </Footer>
        </AppShell.Footer>
      </AppShell>
    </>
  );
}
