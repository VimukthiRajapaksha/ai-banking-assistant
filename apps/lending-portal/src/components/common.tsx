import type { ReactNode } from 'react';
import { Alert, Box, Button, Card, CardContent, Chip, CircularProgress, Stack, Typography } from '@wso2/oxygen-ui';
import { ApiError } from '../api/loanClient';
import { downloadBlob } from '../download';
import { formatDate } from '../domain/money';
import type { DocumentInfo } from '../types';
import { useLoanClient } from '../api/ClientContext';
import { useSession } from '../session';
import { useState } from 'react';

/** Agent- and paper-derived text (summaries, evidence, notes, file names, business names) goes through React's
 * escaping only: no markdown, no HTML, no auto-links. `pre-wrap` keeps the line breaks the writer typed. */
export function PlainText({ children }: { children: ReactNode }) {
  return <Typography component="span" sx={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>{children}</Typography>;
}

export function Loading({ label = 'Loading' }: { label?: string }) {
  return (
    <Box role="status" aria-live="polite" sx={{ display: 'flex', alignItems: 'center', gap: 1.5, p: 3 }}>
      <CircularProgress size={20} />
      <Typography color="text.secondary">{label}…</Typography>
    </Box>
  );
}

export function ErrorNote({ message, onRetry }: { message: string; onRetry?: () => void }) {
  const session = useSession();
  const ended = /sign in again/i.test(message);
  return (
    <Alert
      severity="error"
      action={ended
        ? <Button color="inherit" size="small" onClick={session.signOut}>Sign in again</Button>
        : onRetry ? <Button color="inherit" size="small" onClick={onRetry}>Try again</Button> : undefined}
    >
      {message}
    </Alert>
  );
}

export function Section({ title, subtitle, children, headingLevel = 2 }: { title: string; subtitle?: string; children: ReactNode; headingLevel?: 2 | 3 }) {
  return (
    <Card variant="outlined" component="section" aria-label={title}>
      <CardContent>
        <Typography variant="h6" component={`h${headingLevel}` as 'h2'} gutterBottom={!subtitle}>{title}</Typography>
        {subtitle ? <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>{subtitle}</Typography> : null}
        {children}
      </CardContent>
    </Card>
  );
}

export function AiNotice({ officer = false }: { officer?: boolean }) {
  return (
    <Typography variant="body2" color="text.secondary" sx={{ mt: 2 }}>
      {officer
        ? "The Document and Credit agents prepared this file. Every number comes from the bank's calculator, not from the AI. You decide."
        : 'AI helps us prepare your application. A person makes every decision.'}
    </Typography>
  );
}

export function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <Stack direction="row" spacing={2} sx={{ py: 0.75 }}>
      <Typography variant="body2" color="text.secondary" sx={{ minWidth: 180 }}>{label}</Typography>
      <Typography variant="body2" component="div">{children}</Typography>
    </Stack>
  );
}

/** A list of papers; each can be downloaded (the file is fetched with the token and saved, never shown inline). */
export function PaperList({ applicationId, documents }: { applicationId: string; documents: DocumentInfo[] }) {
  const api = useLoanClient();
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  if (documents.length === 0) return <Typography variant="body2" color="text.secondary">No papers.</Typography>;
  return (
    <Box>
      <Stack component="ul" spacing={0.5} sx={{ listStyle: 'none', p: 0, m: 0 }}>
        {documents.map((d) => (
          <Stack component="li" key={d.id} direction="row" spacing={1.5} alignItems="center">
            <PlainText>{d.name}</PlainText>
            <Typography variant="caption" color="text.secondary">{Math.max(1, Math.round(d.size / 1000))} KB</Typography>
            <Button
              size="small"
              disabled={busy === d.id}
              aria-label={`Download ${d.name}`}
              onClick={async () => {
                setBusy(d.id);
                setError(null);
                try {
                  downloadBlob(await api.paper(applicationId, d.id), d.name);
                } catch (e) {
                  setError(e instanceof ApiError ? e.message : 'The file could not be downloaded.');
                } finally {
                  setBusy(null);
                }
              }}
            >
              Download
            </Button>
          </Stack>
        ))}
      </Stack>
      {error ? <ErrorNote message={error} /> : null}
    </Box>
  );
}

export function ChipLabel({ children, color = 'default' }: { children: ReactNode; color?: 'default' | 'primary' | 'success' | 'warning' | 'error' | 'info' }) {
  // The label always says the status in words, so colour is never the only signal.
  return <Chip size="small" color={color} label={children} />;
}

export { formatDate };
