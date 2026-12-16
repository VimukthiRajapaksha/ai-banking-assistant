import { useEffect, useMemo, useState } from 'react';
import { Box, Button, Table, TableBody, TableCell, TableContainer, TableHead, TableRow, ToggleButton, ToggleButtonGroup, Typography } from '@wso2/oxygen-ui';
import { Link as RouterLink } from 'react-router';
import { useLoanClient } from '../../api/ClientContext';
import { PlainText } from '../../components/common';
import { DataPanel } from '../../components/DataPanel';
import { Pager, usePaging } from '../../components/Pager';
import { StatusChip } from '../../components/StatusChip';
import { Welcome } from '../../components/Welcome';
import { STAFF_TONE, isOverADay, longWait, officerTiles } from '../../domain/home';
import { formatAmount, formatYears, waiting } from '../../domain/money';
import { CHIPS, CHIP_LABEL, STAFF_LABEL, chipOf, type Chip } from '../../domain/status';
import { useLoad } from '../../hooks';
import { useSession } from '../../session';
import type { StaffSummary } from '../../types';

const REFRESH_MS = 30_000;

function Suggestion({ row }: { row: StaffSummary }) {
  if (row.status === 'MANUAL_WORK') return <StatusChip label="Stopped · do by hand" tone="warning" />;
  if (row.suggestion === 'APPROVE') return <StatusChip label="Approve" tone="success" />;
  if (row.suggestion === 'DECLINE') return <StatusChip label="Decline" tone="error" />;
  return <>—</>;
}

function Tile({ label, value, hint }: { label: string; value: string | number; hint?: string }) {
  return (
    <Box sx={{ p: 2.5, border: '1px solid', borderColor: 'divider', borderRadius: 1, bgcolor: 'background.paper' }}>
      <Typography variant="caption" color="text.secondary" sx={{ fontWeight: 700, letterSpacing: 1.5, textTransform: 'uppercase' }}>{label}</Typography>
      <Typography variant="h4" component="p" sx={{ fontWeight: 800, fontVariantNumeric: 'tabular-nums', mt: 0.5 }}>{value}</Typography>
      <Typography variant="body2" color="text.secondary" sx={{ minHeight: '1.5em' }}>{hint ?? ' '}</Typography>
    </Box>
  );
}

export function Queue() {
  const api = useLoanClient();
  const session = useSession();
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
  const tiles = useMemo(() => officerTiles(rows), [rows]);
  // The oldest wait first: that is the one to look at next.
  const shown = useMemo(
    () => rows.filter((r) => chip === 'ALL' || chipOf(r.status) === chip).sort((a, b) => Date.parse(a.statusSince) - Date.parse(b.statusSince)),
    [rows, chip],
  );
  const paging = usePaging(shown, chip);

  return (
    <>
      <Welcome name={session.name} subtitle="Applications prepared by the agents, waiting for a person to decide." />
      {list.data ? (
        <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr 1fr', md: 'repeat(4, 1fr)' }, gap: 2, mb: 5 }}>
          <Tile label="Ready for decision" value={tiles.ready} hint={tiles.overADay ? `${tiles.overADay} waiting over a day` : undefined} />
          <Tile label="Do by hand" value={tiles.manual} hint="Stopped for a person" />
          <Tile label="In progress" value={tiles.progress} hint="With the agents or the owner" />
          <Tile label="Oldest waiting" value={tiles.oldest ? longWait(tiles.oldest.ms) : '—'} hint={tiles.oldest?.id} />
        </Box>
      ) : null}

      <DataPanel
        id="queue"
        title="Applications"
        loading={list.loading && !list.data}
        error={list.error}
        onRetry={reload}
        isEmpty={list.data !== null && shown.length === 0}
        emptyMessage="Nothing here right now."
        action={(
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5, flexWrap: 'wrap' }}>
            {/* On a phone the five filters do not fit in a row: let them scroll sideways rather than wrap into a heap. */}
            <Box sx={{ maxWidth: '100%', overflowX: 'auto' }}>
              <ToggleButtonGroup exclusive value={chip} onChange={(_, v) => v && setChip(v)} aria-label="Show applications" size="small" sx={{ '& .MuiToggleButton-root': { whiteSpace: 'nowrap' } }}>
                <ToggleButton value="ALL">All ({rows.length})</ToggleButton>
                {CHIPS.map((c) => <ToggleButton key={c} value={c}>{CHIP_LABEL[c]} ({counts[c]})</ToggleButton>)}
              </ToggleButtonGroup>
            </Box>
            <Button onClick={reload}>Refresh</Button>
          </Box>
        )}
      >
        <TableContainer>
          <Table aria-label="Applications">
            <TableHead>
              <TableRow>
                <TableCell>Reference</TableCell><TableCell>Business</TableCell><TableCell align="right">Amount</TableCell><TableCell>Term</TableCell>
                <TableCell>Agent recommends</TableCell><TableCell>Status</TableCell><TableCell>Waiting</TableCell><TableCell />
              </TableRow>
            </TableHead>
            <TableBody>
              {paging.slice.map((r) => (
                <TableRow key={r.id} hover>
                  <TableCell sx={{ color: 'text.secondary', whiteSpace: 'nowrap' }}>{r.id}</TableCell>
                  <TableCell sx={{ fontWeight: 600 }}><PlainText>{r.businessName ?? r.businessId}</PlainText></TableCell>
                  <TableCell align="right" sx={{ fontWeight: 700, fontVariantNumeric: 'tabular-nums' }}>{formatAmount(r.amount)}</TableCell>
                  <TableCell sx={{ whiteSpace: 'nowrap' }}>{formatYears(r.termYears)}</TableCell>
                  <TableCell><Suggestion row={r} /></TableCell>
                  <TableCell><StatusChip label={STAFF_LABEL[r.status]} tone={STAFF_TONE[r.status]} /></TableCell>
                  <TableCell sx={{ whiteSpace: 'nowrap' }}>
                    {chipOf(r.status) === 'READY' && isOverADay(r.statusSince)
                      ? <StatusChip label={waiting(r.statusSince)} tone="warning" />
                      : waiting(r.statusSince)}
                  </TableCell>
                  <TableCell align="right"><Button size="small" variant="outlined" component={RouterLink} to={`/review/${r.id}`} aria-label={`Open ${r.id}`}>Open</Button></TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>
        <Pager count={shown.length} paging={paging} />
      </DataPanel>
    </>
  );
}
