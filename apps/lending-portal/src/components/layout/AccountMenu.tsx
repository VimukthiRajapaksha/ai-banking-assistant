import { UserMenu } from '@wso2/oxygen-ui';
import { LogOut } from '@wso2/oxygen-ui-icons-react';
import { useSession } from '../../session';

const ROLE = { owner: 'Business owner', officer: 'Credit officer', none: undefined } as const;

/** The account menu behind the avatar: who is signed in, in what role, and the way out. Oxygen UI's own UserMenu, as in the
 * retail app, so focus handling and the avatar's initials come from the library. */
export function AccountMenu() {
  const session = useSession();
  // The identity server may send no name at all. "Your account" says that honestly; a "?" would say we do not know who it is.
  const name = session.fullName ?? session.name ?? '';
  // Two letters, as the retail avatar has: the first and last of the name's words.
  const words = name.trim().split(/\s+/).filter(Boolean);
  const initial = (words.length > 1 ? words[0][0] + words[words.length - 1][0] : (words[0]?.slice(0, 1) ?? '')).toUpperCase();
  return (
    <UserMenu>
      <UserMenu.Trigger name={name} avatar={initial || undefined} aria-label="Account menu" />
      <UserMenu.Header name={name || 'Your account'} email={session.email ?? ''} avatar={initial || undefined} role={ROLE[session.area]} />
      <UserMenu.Divider />
      <UserMenu.Logout icon={<LogOut size={18} />} label="Sign out" onClick={session.signOut} />
    </UserMenu>
  );
}
