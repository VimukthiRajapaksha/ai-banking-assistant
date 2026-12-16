import type { ReactNode } from 'react';
import { Box, Paper, Typography } from '@wso2/oxygen-ui';
import { ErrorNote, Loading } from './common';

/** A titled panel that owns its own loading, error and empty states, as the retail app's DataSection does: a slow or failing
 * call shows inside its own panel and never blanks the rest of the page. */
export function DataPanel({
  title, id, action, loading, error, onRetry, isEmpty, emptyMessage = 'Nothing to show yet.', children,
}: {
  title: string;
  id: string;
  action?: ReactNode;
  loading: boolean;
  error: string | null;
  onRetry?: () => void;
  isEmpty?: boolean;
  emptyMessage?: string;
  children: ReactNode;
}) {
  return (
    <Box component="section" aria-labelledby={`${id}-title`} sx={{ mb: 5 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 1.5, mb: 2 }}>
        <Typography id={`${id}-title`} variant="h6" component="h2" sx={{ fontWeight: 700 }}>{title}</Typography>
        {action}
      </Box>
      <Paper variant="outlined" sx={{ overflow: 'hidden' }}>
        {loading ? <Loading /> : error ? <Box sx={{ p: 2 }}><ErrorNote message={error} onRetry={onRetry} /></Box>
          : isEmpty ? <Typography color="text.secondary" sx={{ p: 3 }}>{emptyMessage}</Typography>
          : children}
      </Paper>
    </Box>
  );
}
