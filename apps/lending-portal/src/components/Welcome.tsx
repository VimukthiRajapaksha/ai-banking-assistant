import type { ReactNode } from 'react';
import { Box, Typography } from '@wso2/oxygen-ui';

/** The big greeting row at the top of each landing page, with an optional card at its right: the retail dashboard's layout. */
export function Welcome({ name, subtitle, children, card }: { name?: string; subtitle: string; children?: ReactNode; card?: ReactNode }) {
  return (
    <Box sx={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: 4, mb: 5 }}>
      <Box>
        <Typography variant="h3" component="h1" sx={{ fontWeight: 800, fontSize: { xs: '2rem', md: '2.75rem' } }}>
          Welcome back{name ? `, ${name}` : ''}
        </Typography>
        <Typography color="text.secondary" sx={{ mt: 1 }}>{subtitle}</Typography>
        {children ? <Box sx={{ mt: 2.5 }}>{children}</Box> : null}
      </Box>
      {card}
    </Box>
  );
}

/** The frosted card with one big figure: "TOTAL BALANCE" in retail, "OPEN APPLICATIONS" here. */
export function FigureCard({ label, value, children }: { label: string; value: ReactNode; children?: ReactNode }) {
  return (
    <Box
      sx={{
        px: { xs: 4, md: 5 }, py: { xs: 3, md: 3.5 }, minWidth: { md: 320 }, borderRadius: 1,
        bgcolor: 'glass.fill', backdropFilter: 'blur(12px)', border: '1px solid', borderColor: 'divider',
      }}
    >
      <Typography variant="body2" color="primary.main" sx={{ fontWeight: 700, letterSpacing: 2, textTransform: 'uppercase' }}>{label}</Typography>
      <Typography variant="h2" component="p" sx={{ fontWeight: 900, fontVariantNumeric: 'tabular-nums', fontSize: { xs: '2.5rem', md: '3.25rem' } }}>{value}</Typography>
      {children}
    </Box>
  );
}
