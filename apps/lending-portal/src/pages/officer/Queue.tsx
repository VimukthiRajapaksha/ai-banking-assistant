import { useEffect, useMemo, useState } from 'react';
import { Box, Button, Stack, Table, TableBody, TableCell, TableHead, TableRow, ToggleButton, ToggleButtonGroup, Typography } from '@wso2/oxygen-ui';
import { Link as RouterLink } from 'react-router';
import { useLoanClient } from '../../api/ClientContext';
import { AiNotice, ErrorNote, Loading, PlainText } from '../../components/common';
import { formatAmount, formatYears, waiting } from '../../domain/money';
import { CHIPS, CHIP_LABEL, STAFF_LABEL, chipOf, type Chip } from '../../domain/status';
import { useLoad } from '../../hooks';
import type { StaffSummary } from '../../types';

const REFRESH_MS = 30_000;

function suggestionText(row: StaffSummary): string {
  if (row.status === 'MANUAL_WORK') return 'Stopped · do by hand';
  if (row.suggestion === 'APPROVE') return 'Approve';
  if (row.suggestion === 'DECLINE') return 'Decline';
  return '—';
}

export function Queue() {
  const api = useLoanClient();
  const list = useLoad(() => api.listAll(), 'all');
  const [chip, setChip] = useState<Chip | 'ALL'>('READY');

  const { reload } = list;
  useEffect(() => {
    const t = setInterval(reload, REFRESH_MS);
    return () => clearInterval(t);
  }, [reload]);

  const rows = useMemo(() => list.data ?? [], [list.data]);
  const counts = useMemo(() => {
    const c: Record<Chip, number> = { READY: 0, MANUAL: 0, PROGRESS: 0, DECIDED: 0 };
    for (const r of rows) c[chipOf(r.status)] += 1;
    return c;
  }, [rows]);
  // The oldest wait first: that is the one to look at next.
  const shown = rows
    .filter((r) => chip === 'ALL' || chipOf(r.status) === chip)
    .sort((a, b) => Date.parse(a.statusSince) - Date.parse(b.statusSince));

  return (
    <Stack spacing={2}>
      <Stack direction="row" justifyContent="space-between" alignItems="center">
        <Box>
          <Typography variant="h5" component="h1">Applications</Typography>
          <Typography color="text.secondary">Applications ready for your decision, prepared by the agents.</Typography>
        </Box>
        <Button onClick={reload}>Refresh</Button>
      </Stack>
      <ToggleButtonGroup exclusive value={chip} onChange={(_, v) => v && setChip(v)} aria-label="Show applications" size="small">
        <ToggleButton value="ALL">All ({rows.length})</ToggleButton>
        {CHIPS.map((c) => <ToggleButton key={c} value={c}>{CHIP_LABEL[c]} ({counts[c]})</ToggleButton>)}
      </ToggleButtonGroup>
      {list.loading && !list.data ? <Loading /> : null}
      {list.error ? <ErrorNote message={list.error} onRetry={reload} /> : null}
      {list.data && shown.length === 0 ? <Typography sx={{ py: 3 }}>Nothing here right now.</Typography> : null}
      {shown.length > 0 ? (
        <Table aria-label="Applications">
          <TableHead>
            <TableRow>
              <TableCell>Reference</TableCell><TableCell>Business</TableCell><TableCell>Amount</TableCell><TableCell>Term</TableCell>
              <TableCell>Agent recommends</TableCell><TableCell>Status</TableCell><TableCell>Waiting</TableCell><TableCell />
            </TableRow>
          </TableHead>
          <TableBody>
            {shown.map((r) => (
              <TableRow key={r.id} hover>
                <TableCell>{r.id}</TableCell>
                <TableCell><PlainText>{r.businessName ?? r.businessId}</PlainText></TableCell>
                <TableCell>{formatAmount(r.amount)}</TableCell>
                <TableCell>{formatYears(r.termYears)}</TableCell>
                <TableCell>{suggestionText(r)}</TableCell>
                <TableCell>{STAFF_LABEL[r.status]}</TableCell>
                <TableCell>{waiting(r.statusSince)}</TableCell>
                <TableCell><Button size="small" component={RouterLink} to={`/review/${r.id}`} aria-label={`Open ${r.id}`}>Open</Button></TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      ) : null}
      <AiNotice officer />
    </Stack>
  );
}
