import { Box, Button, Dialog, IconButton, Typography } from '@wso2/oxygen-ui';
import { FingerprintPattern, Settings, X } from '@wso2/oxygen-ui-icons-react';
import { clearLocalSession, signOutUrl } from '../../auth/signOut';
import { SettingSection } from './SettingSection';

/** Settings, which today means one thing: the passkey that authorises payments.
 *
 * A dialog rather than a dashboard card because this is account administration,
 * not account information -- it belongs behind the settings control, next to
 * the things a customer changes rather than the things they read.
 *
 * Passkeys are set up on the identity provider's sign-in page, not here: its
 * "Sign in with a passkey" path offers "Set up a passkey on this device" after
 * the password. The same passkey then signs the customer in and confirms
 * payments. So this only explains the steps and starts them by signing out;
 * this app holds no secret and no password, and runs no enrolment ceremony.
 */
export function SettingsDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  function signOutToSetUp() {
    clearLocalSession();
    window.location.assign(signOutUrl());
  }

  return (
    <Dialog open={open} onClose={onClose} maxWidth="xs" fullWidth>
      <Box sx={{ p: 3, display: 'flex', flexDirection: 'column', gap: 2 }}>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
          <Settings size={20} />
          <Typography variant="h6" sx={{ flex: 1 }}>
            Settings
          </Typography>
          <IconButton aria-label="Close settings" onClick={onClose} size="small">
            <X size={18} />
          </IconButton>
        </Box>

        <SettingSection
          icon={<FingerprintPattern size={20} />}
          title="Passkey"
          description="Sign in and confirm payments with your fingerprint, face or screen lock. Set it up once on each device you use."
        >
          <Typography component="ol" variant="body2" sx={{ m: 0, pl: 2.5, display: 'grid', gap: 0.5 }}>
            <li>Sign out.</li>
            <li>On the sign-in page, choose Sign in with a passkey and enter your username.</li>
            <li>Choose Set up a passkey on this device, then enter your password.</li>
          </Typography>
          <Button variant="contained" onClick={signOutToSetUp} sx={{ alignSelf: 'flex-start' }}>
            Sign out to set one up
          </Button>
        </SettingSection>
      </Box>
    </Dialog>
  );
}
