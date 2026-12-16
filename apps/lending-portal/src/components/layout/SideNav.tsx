import { Sidebar } from '@wso2/oxygen-ui';
import { FilePlus2, FileText, Inbox } from '@wso2/oxygen-ui-icons-react';
import { useLocation, useNavigate } from 'react-router';
import type { Area } from '../../domain/area';

interface NavItem { path: string; icon: React.ReactNode; label: string }

/** Only places that exist. An item with nothing behind it teaches people not to trust the menu. */
const ITEMS: Record<Exclude<Area, 'none'>, { category: string; items: NavItem[] }> = {
  owner: {
    category: 'Business loans',
    items: [
      { path: '/', icon: <FileText size={18} />, label: 'My applications' },
      { path: '/apply', icon: <FilePlus2 size={18} />, label: 'Apply for a loan' },
    ],
  },
  officer: {
    category: 'Credit desk',
    items: [{ path: '/', icon: <Inbox size={18} />, label: 'Applications' }],
  },
};

/** Oxygen UI's Sidebar, as the retail app uses it. It selects by id, not by link, so each item's id is its path and the
 * selection navigates; the active item follows the address, so a reload or the back button keeps it right. */
export function SideNav({ open, area, onChosen }: { open: boolean; area: Exclude<Area, 'none'>; onChosen?: () => void }) {
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const { category, items } = ITEMS[area];
  const active = items.some((i) => i.path === '/apply') && pathname === '/apply' ? '/apply' : '/';
  return (
    <Sidebar collapsed={!open} activeItem={active} onSelect={(id) => { navigate(id); onChosen?.(); }} aria-label="Main navigation">
      <Sidebar.Nav>
        <Sidebar.Category>
          <Sidebar.CategoryLabel>{category}</Sidebar.CategoryLabel>
          {items.map((item) => (
            <Sidebar.Item key={item.path} id={item.path}>
              <Sidebar.ItemIcon>{item.icon}</Sidebar.ItemIcon>
              <Sidebar.ItemLabel>{item.label}</Sidebar.ItemLabel>
            </Sidebar.Item>
          ))}
        </Sidebar.Category>
      </Sidebar.Nav>
    </Sidebar>
  );
}
