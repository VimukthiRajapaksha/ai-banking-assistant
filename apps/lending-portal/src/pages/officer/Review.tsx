import { useEffect, useState, type ReactNode } from 'react';
import {
  Alert, Box, Button, Dialog, DialogActions, DialogContent, DialogTitle, Stack, Table, TableBody, TableCell, TableHead, TableRow,
  TextField, Typography,
} from '@wso2/oxygen-ui';
import { Link as RouterLink, useParams } from 'react-router';
import { useLoanClient } from '../../api/ClientContext';
import { AiNotice, ChipLabel, ErrorNote, Loading, PaperList, PlainText, Row, Section } from '../../components/common';
import { approvePayload, declinePayload, editPayload, effectiveRecommendation, sendBackPayload } from '../../domain/decision';
import { formatAmount, formatCover, formatDate, formatMonthly, formatPercent, formatRate, formatYears, waiting } from '../../domain/money';
import { STAFF_LABEL, officerActions, paperLabel } from '../../domain/status';
import { useLoad } from '../../hooks';
import type { Application } from '../../types';

type Which = 'approve' | 'decline' | 'sendBack' | null;

/** One dialog for the three decisions: it holds its own text and reports the payload to send. */
function ActionDialog({
  title, open, busy, error, onClose, onConfirm, confirmLabel, children, canConfirm,
}: {
  title: string; open: boolean; busy: boolean; error: string | null; onClose: () => void; onConfirm: () => void;
  confirmLabel: string; children: ReactNode; canConfirm: boolean;
}) {
  return (
    <Dialog open={open} onClose={() => !busy && onClose()} aria-labelledby="action-title" fullWidth maxWidth="sm">
      <DialogTitle id="action-title">{title}</DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ pt: 1 }}>
          {children}
          {error ? <Alert severity="error" role="alert">{error}</Alert> : null}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={busy}>Cancel</Button>
        <Button variant="contained" onClick={onConfirm} disabled={busy || !canConfirm}>{busy ? 'Working…' : confirmLabel}</Button>
      </DialogActions>
    </Dialog>
  );
}

function Recommendation({ app, onSaved }: { app: Application; onSaved: () => void }) {
  const api = useLoanClient();
  const rec = app.recommendation;
  const canEdit = officerActions(app.status).edit;
  const view = rec ? effectiveRecommendation(rec) : null;
  const [editing, setEditing] = useState(false);
  const [summary, setSummary] = useState('');
  const [conditions, setConditions] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!rec || !view) {
    return <Section title="Recommendation"><Typography color="text.secondary">The Credit agent has not made a recommendation.</Typography></Section>;
  }

  async function save() {
    setBusy(true);
    setError(null);
    try {
      await api.patch(app.id, editPayload({ summary, conditions }));
      setEditing(false);
      onSaved();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'The edit could not be saved.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <Section title="Recommendation">
      <Stack direction="row" spacing={1} alignItems="center" sx={{ mb: 1 }}>
        <ChipLabel color={rec.suggestion === 'APPROVE' ? 'success' : 'warning'}>Credit agent suggests: {rec.suggestion === 'APPROVE' ? 'Approve' : 'Decline'}</ChipLabel>
        {view.edited ? <ChipLabel color="info">Edited by you</ChipLabel> : null}
      </Stack>
      {view.staleEdit ? <Alert severity="info" sx={{ mb: 1 }}>The Credit agent wrote a new summary after your edit, so your earlier edit is not shown.</Alert> : null}
      {!editing ? (
        <Box>
          <Typography component="div"><PlainText>{view.summary}</PlainText></Typography>
          {view.conditions ? <Row label="Conditions"><PlainText>{view.conditions}</PlainText></Row> : null}
          {view.edited ? (
            <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>The agent's own text: <PlainText>{rec.summary}</PlainText></Typography>
          ) : null}
          {canEdit ? (
            <Button sx={{ mt: 1 }} onClick={() => { setSummary(view.summary); setConditions(view.conditions); setEditing(true); }}>Edit</Button>
          ) : null}
        </Box>
      ) : (
        <Stack spacing={2}>
          <TextField label="Summary" multiline minRows={4} value={summary} onChange={(e) => setSummary(e.target.value)} slotProps={{ htmlInput: { maxLength: 2000 } }} />
          <TextField label="Conditions" multiline minRows={2} value={conditions} onChange={(e) => setConditions(e.target.value)} slotProps={{ htmlInput: { maxLength: 1000 } }} />
          {error ? <Alert severity="error" role="alert">{error}</Alert> : null}
          <Stack direction="row" spacing={1}>
            <Button variant="contained" disabled={busy || summary.trim() === ''} onClick={() => void save()}>{busy ? 'Saving…' : 'Save my edit'}</Button>
            <Button disabled={busy} onClick={() => setEditing(false)}>Cancel</Button>
          </Stack>
        </Stack>
      )}
    </Section>
  );
}

export function Review() {
  const { id = '' } = useParams();
  const api = useLoanClient();
  const app = useLoad(async () => {
    const full = await api.getFull(id);
    const business = await api.business(full.businessId).catch(() => null);
    return { full, business };
  }, id);
  const [which, setWhich] = useState<Which>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [conditions, setConditions] = useState('');
  const [note, setNote] = useState('');
  const [reasons, setReasons] = useState('');

  const data = app.data?.full;

  // While the agents are still at work, look again every ten seconds, so a send-back or a new submission shows its result.
  const unfinished = data !== undefined && ['SUBMITTED', 'WAITING_FOR_OWNER', 'PAPERS_COMPLETE', 'ANALYSIS'].includes(data.status);
  const { reload } = app;
  useEffect(() => {
    if (!unfinished) return;
    const t = setInterval(reload, 10_000);
    return () => clearInterval(t);
  }, [unfinished, reload]);
  const business = app.data?.business;
  const actions = data ? officerActions(data.status) : null;
  const rec = data?.recommendation ?? null;
  const calc = rec?.affordability;

  function open(next: Exclude<Which, null>) {
    setError(null);
    setNote('');
    setReasons('');
    setConditions(rec ? effectiveRecommendation(rec).conditions : '');
    setWhich(next);
  }

  async function send(body: unknown) {
    setBusy(true);
    setError(null);
    try {
      await api.patch(id, body);
      setWhich(null);
      app.reload();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'That could not be done.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <Stack spacing={2}>
      <Box><Button component={RouterLink} to="/" size="small">← All applications</Button></Box>
      {app.loading && !data ? <Loading /> : null}
      {app.error && !data ? <ErrorNote message={app.error} onRetry={app.reload} /> : null}
      {data && actions ? (
        <>
          <Stack direction="row" spacing={2} alignItems="baseline" flexWrap="wrap">
            <Typography variant="h5" component="h1"><PlainText>{business?.name ?? data.businessId}</PlainText></Typography>
            <Typography color="text.secondary">{formatAmount(data.amount)} · {formatYears(data.termYears)} · <PlainText>{data.purpose}</PlainText></Typography>
            <ChipLabel color={data.status === 'READY_FOR_DECISION' ? 'success' : data.status === 'MANUAL_WORK' ? 'warning' : 'default'}>{STAFF_LABEL[data.status]}</ChipLabel>
          </Stack>
          <Typography variant="body2" color="text.secondary">
            Reference {data.id}{business ? ` · customer since ${formatDate(business.customerSince)}` : ''} · {STAFF_LABEL[data.status]} for {waiting(data.statusSince)}
          </Typography>

          {!actions.edit && !actions.decline ? (
            <Alert severity="info">
              {data.status === 'APPROVED' || data.status === 'DECLINED' || data.status === 'ACCEPTED'
                ? 'This application has been decided.'
                : 'The agents are still working on this application, so there is nothing to decide yet.'}
            </Alert>
          ) : null}
          {data.status === 'ANALYSIS' && Date.now() - Date.parse(data.statusSince) > 3 * 60_000 ? (
            <Alert severity="warning">
              The Credit agent has not finished this yet. If you sent it back, note that the agent runs at most three times an hour for one
              application, so a third send-back in an hour does nothing. It stays here until an operator re-runs it.
            </Alert>
          ) : null}
          {data.status === 'MANUAL_WORK' ? (
            <Alert severity="warning">This application was referred to a person{data.note ? ': ' : '.'}{data.note ? <PlainText>{data.note}</PlainText> : null}</Alert>
          ) : null}
          {data.note && data.status !== 'MANUAL_WORK' ? <Alert severity="info"><PlainText>{data.note}</PlainText></Alert> : null}

          <Recommendation app={data} onSaved={app.reload} />

          {rec && rec.reasons.length > 0 ? (
            <Section title="Findings" subtitle="Each reason with what it rests on. The evidence is written by the agent.">
              <Table size="small" aria-label="Findings">
                <TableHead><TableRow><TableCell>Finding</TableCell><TableCell>Evidence</TableCell></TableRow></TableHead>
                <TableBody>
                  {rec.reasons.map((r, i) => (
                    <TableRow key={i}><TableCell><PlainText>{r.point}</PlainText></TableCell><TableCell><PlainText>{r.evidence}</PlainText></TableCell></TableRow>
                  ))}
                </TableBody>
              </Table>
            </Section>
          ) : null}

          {calc ? (
            <Section title="Credit calculator" subtitle="Every number here comes from the bank's calculator, not from the AI. For the term applied for.">
              <Table size="small" aria-label="Credit calculator">
                <TableBody>
                  <TableRow><TableCell>Monthly repayment</TableCell><TableCell>{formatMonthly(calc.monthlyRepayment)}</TableCell></TableRow>
                  <TableRow><TableCell>Interest rate</TableCell><TableCell>{formatRate(calc.rate)} a year</TableCell></TableRow>
                  <TableRow><TableCell>Monthly cash left</TableCell><TableCell>{formatMonthly(calc.monthlyCash)} (over {calc.monthsCovered} months, one-offs of {formatAmount(calc.oneOffExcluded)} set aside)</TableCell></TableRow>
                  <TableRow><TableCell>Cash covers the repayment</TableCell><TableCell>{formatCover(calc.cashCover)} · {calc.verdict.replace('_', ' ').toLowerCase()}</TableCell></TableRow>
                  {calc.largestSource ? <TableRow><TableCell>Largest source of income</TableCell><TableCell><PlainText>{calc.largestSource}</PlainText> ({formatPercent(calc.largestSourcePercent)} of sales)</TableCell></TableRow> : null}
                  <TableRow><TableCell>Bank fees in the history</TableCell><TableCell>{calc.feeCount}</TableCell></TableRow>
                  {calc.reasonCodes.length > 0 ? <TableRow><TableCell>Reason codes</TableCell><TableCell>{calc.reasonCodes.join(', ')}</TableCell></TableRow> : null}
                  <TableRow><TableCell>Screening</TableCell><TableCell>{rec?.screening?.watchListMatch === false ? 'Screened: no match' : 'Not recorded'}</TableCell></TableRow>
                </TableBody>
              </Table>
            </Section>
          ) : null}

          {rec && !calc ? <Typography variant="body2" color="text.secondary">Screening: {rec.screening?.watchListMatch === false ? 'screened, no match' : 'not recorded'}</Typography> : null}

          <Section title="Papers">
            <Typography variant="body2" color="text.secondary" gutterBottom>What the Document agent found in each paper.</Typography>
            <Table size="small" aria-label="Papers checklist">
              <TableHead><TableRow><TableCell>Paper</TableCell><TableCell>Status</TableCell><TableCell>Agent's note</TableCell></TableRow></TableHead>
              <TableBody>
                {Object.entries(data.checklist).map(([paper, e]) => (
                  <TableRow key={paper}><TableCell>{paperLabel(paper)}</TableCell><TableCell>{e.status}</TableCell><TableCell>{e.note ? <PlainText>{e.note}</PlainText> : '—'}</TableCell></TableRow>
                ))}
              </TableBody>
            </Table>
            {Object.keys(data.figures).length > 0 ? (
              <Table size="small" aria-label="Figures" sx={{ mt: 2 }}>
                <TableHead><TableRow><TableCell>Figure</TableCell><TableCell>Value</TableCell><TableCell>Page</TableCell><TableCell>Confidence</TableCell></TableRow></TableHead>
                <TableBody>
                  {Object.entries(data.figures).map(([name, f]) => (
                    <TableRow key={name}><TableCell><PlainText>{name.replace(/_/g, ' ')}</PlainText></TableCell><TableCell>{f.value.toLocaleString('en-US')} <PlainText>{f.unit}</PlainText></TableCell><TableCell>{f.page}</TableCell><TableCell>{f.confidence}</TableCell></TableRow>
                  ))}
                </TableBody>
              </Table>
            ) : null}
            <Box sx={{ mt: 2 }}><PaperList applicationId={data.id} documents={data.documents} /></Box>
          </Section>

          {data.decision ? (
            <Section title="Decision">
              <Row label="Decided">{data.decision.kind === 'APPROVED' ? 'Approved' : 'Declined'} on {formatDate(data.decision.decidedAt)}</Row>
              {data.decision.terms ? <Row label="Terms">{formatAmount(data.decision.terms.amount)} over {formatYears(data.decision.terms.termYears)} at {formatRate(data.decision.terms.rate)}, {formatMonthly(data.decision.terms.monthlyRepayment)} a month</Row> : null}
              {data.decision.reasonsForOwner ? <Row label="Reasons the owner sees"><PlainText>{data.decision.reasonsForOwner}</PlainText></Row> : null}
            </Section>
          ) : null}

          {actions.decline || actions.approve ? (
            <Section title="Your decision">
              <Stack direction="row" spacing={2} flexWrap="wrap">
                {actions.approve ? <Button variant="contained" onClick={() => open('approve')}>Approve</Button> : null}
                {actions.decline ? <Button variant="outlined" color="error" onClick={() => open('decline')}>Decline</Button> : null}
                {actions.sendBack ? <Button onClick={() => open('sendBack')}>Send back to the agent with a note</Button> : null}
              </Stack>
            </Section>
          ) : null}
          <AiNotice officer />

          <ActionDialog
            title="Approve this loan?" open={which === 'approve'} busy={busy} error={error} confirmLabel="Approve" canConfirm
            onClose={() => setWhich(null)} onConfirm={() => void send(approvePayload({ conditions, note }))}
          >
            {calc ? (
              <Box>
                <Row label="Amount">{formatAmount(data.amount)}</Row>
                <Row label="Term">{formatYears(data.termYears)}</Row>
                <Row label="Interest rate">{formatRate(calc.rate)} a year</Row>
                <Row label="Monthly repayment">{formatMonthly(calc.monthlyRepayment)}</Row>
              </Box>
            ) : null}
            <TextField label="Conditions (optional)" multiline minRows={2} value={conditions} onChange={(e) => setConditions(e.target.value)} slotProps={{ htmlInput: { maxLength: 1000 } }} />
            <TextField label="A note for the owner (optional)" multiline minRows={2} value={note} onChange={(e) => setNote(e.target.value)} slotProps={{ htmlInput: { maxLength: 1000 } }} />
          </ActionDialog>
          <ActionDialog
            title="Decline this loan?" open={which === 'decline'} busy={busy} error={error} confirmLabel="Decline" canConfirm={reasons.trim() !== ''}
            onClose={() => setWhich(null)} onConfirm={() => void send(declinePayload({ reasonsForOwner: reasons, note }))}
          >
            <TextField label="Reasons the owner will see (plain words)" required multiline minRows={3} value={reasons} onChange={(e) => setReasons(e.target.value)} slotProps={{ htmlInput: { maxLength: 2000 } }} />
          </ActionDialog>
          <ActionDialog
            title="Send back to the agent" open={which === 'sendBack'} busy={busy} error={error} confirmLabel="Send back" canConfirm={note.trim() !== ''}
            onClose={() => setWhich(null)} onConfirm={() => void send(sendBackPayload(note))}
          >
            <Typography variant="body2" color="text.secondary">The Credit agent runs again and reads your note. It can only use what its tools show; it cannot see single transactions.</Typography>
            <TextField label="Note for the Credit agent" required multiline minRows={3} value={note} onChange={(e) => setNote(e.target.value)} slotProps={{ htmlInput: { maxLength: 1000 } }} />
          </ActionDialog>
        </>
      ) : null}
    </Stack>
  );
}
