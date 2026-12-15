import { Box, Button, Stack, Table, TableBody, TableCell, TableHead, TableRow, Typography } from '@wso2/oxygen-ui';
import { Link as RouterLink } from 'react-router';
import { useLoanClient } from '../../api/ClientContext';
import { AiNotice, ErrorNote, Loading } from '../../components/common';
import { OWNER_COPY } from '../../domain/status';
import { formatAmount, formatYears, waiting } from '../../domain/money';
import { useLoad } from '../../hooks';

export function MyApplications() {
  const api = useLoanClient();
  const list = useLoad(() => api.listOwn(), 'own');
  return (
    <Stack spacing={2}>
      <Stack direction="row" justifyContent="space-between" alignItems="center">
        <Typography variant="h5" component="h1">Your loan applications</Typography>
        <Button component={RouterLink} to="/apply" variant="contained">Apply for a business loan</Button>
      </Stack>
      {list.loading && !list.data ? <Loading /> : null}
      {list.error ? <ErrorNote message={list.error} onRetry={list.reload} /> : null}
      {list.data && list.data.length === 0 ? (
        <Box sx={{ py: 4 }}>
          <Typography>You have no applications yet. Applying takes about five minutes.</Typography>
        </Box>
      ) : null}
      {list.data && list.data.length > 0 ? (
        <Table aria-label="Your applications">
          <TableHead>
            <TableRow><TableCell>Reference</TableCell><TableCell>Amount</TableCell><TableCell>Term</TableCell><TableCell>Where it is</TableCell><TableCell>Since</TableCell></TableRow>
          </TableHead>
          <TableBody>
            {list.data.map((a) => (
              <TableRow key={a.id} hover>
                <TableCell><RouterLink to={`/applications/${a.id}`}>{a.id}</RouterLink></TableCell>
                <TableCell>{formatAmount(a.amount)}</TableCell>
                <TableCell>{formatYears(a.termYears)}</TableCell>
                <TableCell>{OWNER_COPY[a.status].title}</TableCell>
                <TableCell>{waiting(a.statusSince)}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      ) : null}
      <AiNotice />
    </Stack>
  );
}
