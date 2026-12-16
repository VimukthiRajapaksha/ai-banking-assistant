import { ColorSchemeToggle, Header, IconButton, Tooltip } from '@wso2/oxygen-ui';
import { Bell, Menu, Settings } from '@wso2/oxygen-ui-icons-react';
import { Link as RouterLink } from 'react-router';
import { AccountMenu } from './AccountMenu';
import { Wordmark } from '../brand/Wordmark';

/** The retail app's header, so the two read as one product: menu toggle, the wordmark, then the colour scheme, the two
 * icons the retail header has, and the account menu. The colour choice is stored by Oxygen's theme provider in the browser's
 * localStorage, so it is still there after a reload or the next sign-in. */
export function TopAppBar({ onToggleNav, navOpen }: { onToggleNav: () => void; navOpen: boolean }) {
  return (
    <Header>
      <Header.Toggle
        collapsed={!navOpen}
        onToggle={onToggleNav}
        expandLabel="Show menu"
        collapseLabel="Hide menu"
        expandIcon={<Menu size={20} />}
        collapseIcon={<Menu size={20} />}
      />
      <Header.Brand>
        <Header.BrandLogo>
          <RouterLink to="/" aria-label="ApexBank home" style={{ color: 'inherit', textDecoration: 'none', display: 'inline-flex' }}>
            <Wordmark size={18} weight={600} />
          </RouterLink>
        </Header.BrandLogo>
      </Header.Brand>
      <Header.Spacer />
      <Header.Actions>
        <ColorSchemeToggle />
        <Tooltip title="Notifications">
          <IconButton aria-label="Notifications">
            <Bell size={18} />
          </IconButton>
        </Tooltip>
        <Tooltip title="Settings">
          <IconButton aria-label="Settings">
            <Settings size={18} />
          </IconButton>
        </Tooltip>
        <AccountMenu />
      </Header.Actions>
    </Header>
  );
}
