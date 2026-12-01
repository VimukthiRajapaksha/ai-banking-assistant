import { useState } from 'react';
import { ColorSchemeToggle, Header, IconButton, Tooltip } from '@wso2/oxygen-ui';
import { Bell, Menu, Settings } from '@wso2/oxygen-ui-icons-react';
import { AccountMenu } from './AccountMenu';
import { Wordmark } from '../brand/Wordmark';
import { SettingsDialog } from '../settings/SettingsDialog';

/** Oxygen UI's Header, laid out the way the consent portal lays out its own --
 * toggle, brand, then actions -- so the two read as one product. */
export function TopAppBar({ onToggleNav, navOpen }: { onToggleNav: () => void; navOpen: boolean }) {
  const [settingsOpen, setSettingsOpen] = useState(false);

  return (
    <>
      <Header>
        {/* A hamburger both ways, as the consent portal's Oxygen version
            draws it -- this version's default chevron would be the one
            visible difference between the two headers. */}
        <Header.Toggle
          collapsed={!navOpen}
          onToggle={onToggleNav}
          expandLabel="Show menu"
          collapseLabel="Hide menu"
          expandIcon={<Menu size={20} />}
          collapseIcon={<Menu size={20} />}
        />
        <Header.Brand>
          {/* The logo slot, not BrandTitle: the title slot is hidden on narrow
              screens, and the wordmark is the logo. 18px semibold is
              BrandTitle's own type, which the consent portal sets the same. */}
          <Header.BrandLogo>
            <Wordmark size={18} weight={600} />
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
            <IconButton aria-label="Settings" onClick={() => setSettingsOpen(true)}>
              <Settings size={18} />
            </IconButton>
          </Tooltip>
          <AccountMenu />
        </Header.Actions>
      </Header>
      <SettingsDialog open={settingsOpen} onClose={() => setSettingsOpen(false)} />
    </>
  );
}
