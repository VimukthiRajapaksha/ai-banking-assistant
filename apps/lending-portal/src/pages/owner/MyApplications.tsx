import { Box, Button, Link, Table, TableBody, TableCell, TableContainer, TableHead, TableRow, Typography } from '@wso2/oxygen-ui';
import { CircleAlert, CircleCheck, Plus } from '@wso2/oxygen-ui-icons-react';
import { Link as RouterLink } from 'react-router';
import { useLoanClient } from '../../api/ClientContext';
import { DataPanel } from '../../components/DataPanel';
import { Pager, usePaging } from '../../components/Pager';
import { StatusChip } from '../../components/StatusChip';
import { FigureCard, Welcome } from '../../components/Welcome';
import { OWNER_CHIP, attentionItems, ownerCounts } from '../../domain/home';
import { formatAmount, formatYears, waiting } from '../../domain/money';
import { useLoad } from '../../hooks';
import { useSession } from '../../session';
import type { OwnerSummary } from '../../types';

const STEPS = [
  { title: 'Have three PDFs ready', body: 'Annual accounts, tax return and bank statements. PDF only, up to 5 MB each.' },
  { title: 'Tell us what you need', body: 'The amount, the term, and what the loan is for. About five minutes.' },
  { title: 'We check, a person decides', body: 'We check your papers first. A credit officer makes every decision.' },
];

function Attention({ items }: { items: OwnerSummary[] }) {
  return (
    <Box component="section" aria-labelledby="attention-title" sx={{ mb: 5 }}>
      <Typography id="attention-title" variant="h6" component="h2" sx={{ fontWeight: 700, mb: 2 }}>Needs your attention</Typography>
      <Box sx={{ border: '1px solid', borderColor: 'divider', borderRadius: 1, bgcolor: 'background.paper', overflow: 'hidden' }}>
        {items.map((a, i) => {
          const offer = a.status === 'APPROVED';
          return (
            <Box key={a.id} sx={{ display: 'flex', alignItems: 'center', gap: 2, px: 2.5, py: 1.75, borderTop: i ? '1px solid' : 0, borderColor: 'divider' }}>
              <Box sx={{ color: offer ? 'success.main' : 'warning.main', display: 'grid', placeItems: 'center' }}>
                {offer ? <CircleCheck size={22} /> : <CircleAlert size={22} />}
              </Box>
              <Box sx={{ flex: 1, minWidth: 0 }}>
                <Typography sx={{ fontWeight: 600 }}>
                  {offer ? 'Your offer is ready' : 'We need something more from you'}: {formatAmount(a.amount)} over {formatYears(a.termYears)}
                </Typography>
                <Typography variant="body2" color="text.secondary">
                  {a.id} · {offer ? `ready for ${waiting(a.statusSince)}` : `waiting for you for ${waiting(a.statusSince)}`}
                </Typography>
              </Box>
              <Button component={RouterLink} to={`/applications/${a.id}`} variant={offer ? 'contained' : 'outlined'} size="small" aria-label={`${offer ? 'View offer' : 'Upload papers'} for ${a.id}`}>
                {offer ? 'View offer' : 'Upload papers'}
              </Button>
            </Box>
          );
        })}
      </Box>
    </Box>
  );
}

export function MyApplications() {
  const api = useLoanClient();
  const session = useSession();
  const list = useLoad(() => api.listOwn(), 'own');
  const rows = list.data ?? [];
  const paging = usePaging(rows);
  const counts = ownerCounts(rows);
  const attention = attentionItems(rows);

  return (
    <>
      <Welcome
        name={session.name}
        subtitle="Here is where your business loan applications stand."
        card={list.data ? (
          <FigureCard label="Open applications" value={counts.open}>
            <Box sx={{ display: 'flex', gap: 2.5, flexWrap: 'wrap', mt: 0.5 }}>
              <Typography variant="body2" color="text.secondary"><b>{counts.reviewing}</b> under review</Typography>
              <Typography variant="body2" color="text.secondary"><b>{counts.offers}</b> {counts.offers === 1 ? 'offer' : 'offers'} waiting</Typography>
              <Typography variant="body2" color="text.secondary"><b>{counts.needPapers}</b> {counts.needPapers === 1 ? 'needs' : 'need'} papers</Typography>
            </Box>
          </FigureCard>
        ) : null}
      >
        <Button component={RouterLink} to="/apply" variant="contained" startIcon={<Plus size={18} />}>Apply for a business loan</Button>
      </Welcome>

      {attention.length > 0 ? <Attention items={attention} /> : null}

      <DataPanel
        id="applications"
        title="Your applications"
        loading={list.loading && !list.data}
        error={list.error}
        onRetry={list.reload}
        isEmpty={list.data?.length === 0}
        emptyMessage="You have no applications yet. Applying takes about five minutes."
      >
        <TableContainer>
          <Table aria-label="Your applications">
            <TableHead>
              <TableRow>
                <TableCell>Reference</TableCell>
                <TableCell align="right">Amount</TableCell>
                <TableCell>Term</TableCell>
                <TableCell>Where it is</TableCell>
                <TableCell>Since</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {paging.slice.map((a) => (
                <TableRow key={a.id} hover>
                  <TableCell sx={{ whiteSpace: 'nowrap' }}><Link component={RouterLink} to={`/applications/${a.id}`} underline="hover" sx={{ fontWeight: 600 }}>{a.id}</Link></TableCell>
                  <TableCell align="right" sx={{ fontWeight: 700, fontVariantNumeric: 'tabular-nums' }}>{formatAmount(a.amount)}</TableCell>
                  <TableCell>{formatYears(a.termYears)}</TableCell>
                  <TableCell><StatusChip label={OWNER_CHIP[a.status].label} tone={OWNER_CHIP[a.status].tone} /></TableCell>
                  <TableCell sx={{ color: 'text.secondary' }}>{waiting(a.statusSince)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>
        <Pager count={rows.length} paging={paging} />
      </DataPanel>

      <Box component="section" aria-labelledby="before-title">
        <Typography id="before-title" variant="h6" component="h2" sx={{ fontWeight: 700, mb: 2 }}>Before you apply</Typography>
        <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: 'repeat(3, 1fr)' }, gap: '1px', border: '1px solid', borderColor: 'divider', borderRadius: 1, bgcolor: 'divider', overflow: 'hidden' }}>
          {STEPS.map((s, i) => (
            <Box key={s.title} sx={{ p: 2.5, bgcolor: 'background.paper' }}>
              <Box sx={{ width: 26, height: 26, borderRadius: '50%', bgcolor: 'primary.light', color: 'primary.dark', display: 'grid', placeItems: 'center', fontWeight: 700, fontSize: 13, mb: 1.25 }}>{i + 1}</Box>
              <Typography sx={{ fontWeight: 600 }}>{s.title}</Typography>
              <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>{s.body}</Typography>
            </Box>
          ))}
        </Box>
      </Box>
    </>
  );
}
