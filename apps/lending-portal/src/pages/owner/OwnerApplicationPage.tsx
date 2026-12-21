import { useRef, useState } from 'react';
import {
  Alert, Box, Button, Dialog, DialogActions, DialogContent, DialogTitle, Stack, Typography,
} from '@wso2/oxygen-ui';
import { Link as RouterLink, useParams } from 'react-router';
import { useLoanClient } from '../../api/ClientContext';
import { ApiError } from '../../api/loanClient';
import { AiNotice, ChipLabel, ErrorNote, Loading, PaperList, PlainText, Row, Section } from '../../components/common';
import { checkFiles, toUpload } from '../../domain/files';
import { formatAmount, formatMonthly, formatRate, formatYears } from '../../domain/money';
import { isTakingLonger, shouldPoll } from '../../domain/poll';
import { OWNER_COPY, ownerSteps, paperAction, paperLabel } from '../../domain/status';
import { usePolled } from '../../hooks';
import type { OwnerApplication } from '../../types';

function Steps({ status }: { status: OwnerApplication['status'] }) {
  return (
    <Box component="ol" aria-label="Progress" sx={{ display: 'flex', gap: 3, listStyle: 'none', p: 0, m: 0, flexWrap: 'wrap' }}>
      {ownerSteps(status).map((s) => (
        <Box component="li" key={s.key} aria-current={s.state === 'current' ? 'step' : undefined}>
          <Typography variant="body2" sx={{ fontWeight: s.state === 'current' ? 700 : 400, color: s.state === 'todo' ? 'text.disabled' : 'text.primary' }}>
            {s.state === 'done' ? '✓ ' : s.state === 'current' ? '● ' : '○ '}{s.label}
            <span style={{ position: 'absolute', left: -9999 }}>{s.state === 'done' ? ' (done)' : s.state === 'current' ? ' (now)' : ' (not yet)'}</span>
          </Typography>
        </Box>
      ))}
    </Box>
  );
}

function ActionNeeded({ app, onDone }: { app: OwnerApplication; onDone: () => void }) {
  const api = useLoanClient();
  const [files, setFiles] = useState<File[]>([]);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const input = useRef<HTMLInputElement>(null);
  const problem = checkFiles(files);

  async function send() {
    if (files.length === 0 || problem || sending) return;
    setSending(true);
    setError(null);
    try {
      await api.addPapers(app.id, await Promise.all(files.map(toUpload)));
      setFiles([]);
      onDone();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'The papers could not be sent.');
    } finally {
      setSending(false);
    }
  }

  return (
    <Section title="What to fix" subtitle="We need these papers before we can go on.">
      <Stack component="ul" spacing={1} sx={{ listStyle: 'none', p: 0, m: 0 }}>
        {(app.toFix ?? []).map((p) => (
          <Stack component="li" key={p.paper} direction="row" spacing={2} alignItems="baseline">
            <Typography sx={{ minWidth: 180, fontWeight: 600 }}>{paperLabel(p.paper)}</Typography>
            <ChipLabel color={p.status === 'PRESENT' ? 'success' : 'warning'}>{p.status === 'PRESENT' ? 'Received' : p.status === 'UNREADABLE' ? 'Could not read' : 'Missing'}</ChipLabel>
            {/* The chip already says "Received"; the line underneath is for what the owner has to do. */}
            {p.status === 'PRESENT' ? null : <Typography variant="body2" color="text.secondary">{paperAction(p.status)}</Typography>}
          </Stack>
        ))}
      </Stack>
      <Box sx={{ mt: 2 }}>
        <input ref={input} type="file" accept="application/pdf,.pdf" multiple hidden onChange={(e) => { setFiles([...files, ...Array.from(e.target.files ?? [])]); e.target.value = ''; }} />
        <Button variant="outlined" onClick={() => input.current?.click()}>Choose PDF files</Button>
        <Stack component="ul" sx={{ listStyle: 'none', p: 0, mt: 1 }}>
          {files.map((f, i) => (
            <Stack component="li" key={`${f.name}-${i}`} direction="row" spacing={1} alignItems="center">
              <Typography variant="body2">{f.name}</Typography>
              <Button size="small" aria-label={`Remove ${f.name}`} onClick={() => setFiles(files.filter((_, j) => j !== i))}>Remove</Button>
            </Stack>
          ))}
        </Stack>
        {problem ? <Alert severity="warning" sx={{ mt: 1 }}>{problem}</Alert> : null}
        {error ? <Alert severity="error" role="alert" sx={{ mt: 1 }}>{error}</Alert> : null}
        <Button variant="contained" sx={{ mt: 1 }} disabled={files.length === 0 || Boolean(problem) || sending} onClick={() => void send()}>
          {sending ? 'Sending…' : 'Send these papers'}
        </Button>
      </Box>
    </Section>
  );
}

function Offer({ app, onAccepted }: { app: OwnerApplication; onAccepted: () => void }) {
  const api = useLoanClient();
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const terms = app.decision?.terms;

  async function accept() {
    setBusy(true);
    setError(null);
    try {
      await api.accept(app.id);
      setConfirm(false);
      onAccepted();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'The offer could not be accepted.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <Section title="Your offer">
      {terms ? (
        <Box>
          <Row label="Amount">{formatAmount(terms.amount)}</Row>
          <Row label="Term">{formatYears(terms.termYears)}</Row>
          <Row label="Interest rate">{formatRate(terms.rate)} a year</Row>
          <Row label="Monthly repayment">{formatMonthly(terms.monthlyRepayment)}</Row>
        </Box>
      ) : null}
      {app.decision?.conditions ? <Row label="Conditions"><PlainText>{app.decision.conditions}</PlainText></Row> : null}
      {app.decision?.note ? <Row label="A note from your credit officer"><PlainText>{app.decision.note}</PlainText></Row> : null}
      {error ? <Alert severity="error" role="alert" sx={{ mt: 1 }}>{error}</Alert> : null}
      <Stack direction="row" spacing={2} sx={{ mt: 2 }}>
        <Button variant="contained" onClick={() => setConfirm(true)}>Accept this offer</Button>
        <Button component="a" href="mailto:business@apexbank.example">Talk to us</Button>
      </Stack>
      <Dialog open={confirm} onClose={() => !busy && setConfirm(false)} aria-labelledby="accept-title">
        <DialogTitle id="accept-title">Accept this offer?</DialogTitle>
        <DialogContent>
          <Typography>
            {terms ? `${formatAmount(terms.amount)} over ${formatYears(terms.termYears)} at ${formatRate(terms.rate)} a year.` : 'You are about to accept the offer.'}
          </Typography>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setConfirm(false)} disabled={busy}>Not yet</Button>
          <Button variant="contained" onClick={() => void accept()} disabled={busy}>{busy ? 'Accepting…' : 'Yes, accept'}</Button>
        </DialogActions>
      </Dialog>
    </Section>
  );
}

export function OwnerApplicationPage() {
  const { id = '' } = useParams();
  const api = useLoanClient();
  const app = usePolled(() => api.getOwn(id), id, (a) => shouldPoll(a.status));
  const data = app.data;

  return (
    <Stack spacing={2}>
      <Box><Button component={RouterLink} to="/" size="small">← Your applications</Button></Box>
      {app.loading && !data ? <Loading /> : null}
      {app.error && !data ? <ErrorNote message={app.error} onRetry={app.reload} /> : null}
      {data ? (
        <>
          <Stack direction="row" spacing={2} alignItems="baseline" flexWrap="wrap">
            <Typography variant="h5" component="h1">{OWNER_COPY[data.status].title}</Typography>
            <Typography variant="body2" color="text.secondary">Reference {data.id}</Typography>
          </Stack>
          {/* Announces a change of status to a screen reader without moving focus. */}
          <Box role="status" aria-live="polite">
            <Typography color="text.secondary">{OWNER_COPY[data.status].body}</Typography>
          </Box>
          {app.error ? <Alert severity="warning">We could not refresh just now. We will keep trying.</Alert> : null}
          <Steps status={data.status} />
          {isTakingLonger(data.status, data.statusSince) ? (
            <Alert severity="info">This is taking longer than usual. We will keep checking, and you do not need to do anything.</Alert>
          ) : null}

          {data.status === 'WAITING_FOR_OWNER' ? <ActionNeeded app={data} onDone={app.reload} /> : null}
          {data.status === 'APPROVED' ? <Offer app={data} onAccepted={app.reload} /> : null}
          {data.status === 'DECLINED' ? (
            <Section title="Why">
              <PlainText>{data.decision?.reasonsForOwner ?? 'A credit officer reviewed your application and decided not to offer this loan.'}</PlainText>
              <Typography variant="body2" color="text.secondary" sx={{ mt: 1.5 }}>
                Things that could help: more recent accounts, a smaller amount or a longer term. You can talk to us about it.
              </Typography>
              <Button component="a" href="mailto:business@apexbank.example" sx={{ mt: 1 }}>Talk to us</Button>
            </Section>
          ) : null}
          {data.status === 'ACCEPTED' ? (
            <Section title="You have accepted this offer">
              <Typography>We will be in touch about the next steps.</Typography>
            </Section>
          ) : null}

          <Section title="Your application">
            <Row label="Amount">{formatAmount(data.amount)}</Row>
            <Row label="Term">{formatYears(data.termYears)}</Row>
            <Row label="Purpose"><PlainText>{data.purpose}</PlainText></Row>
            {data.description ? <Row label="More detail"><PlainText>{data.description}</PlainText></Row> : null}
            <Box sx={{ mt: 1 }}><Typography variant="body2" color="text.secondary" gutterBottom>Papers</Typography>
              <PaperList applicationId={data.id} documents={data.documents} />
            </Box>
          </Section>
          <AiNotice />
        </>
      ) : null}
    </Stack>
  );
}
