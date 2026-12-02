'use client';

import { Box, CardContent, Skeleton, Stack } from '@wso2/oxygen-ui';
import { GlassCard } from '../GlassCard';

/** The consent page's shape -- heading card, then sections -- without its
 * data, so the page appears at once and fills in where it will stay. */
export function ConsentDetailSkeleton() {
  return (
    <Stack spacing={2.5} aria-busy="true" aria-label="Loading consent">
      <Box>
        <Skeleton variant="rounded" width={130} height={30} />
      </Box>
      <GlassCard>
        <CardContent sx={{ p: { xs: 2, sm: 3 } }}>
          <Stack direction="row" spacing={2} alignItems="center">
            <Skeleton variant="circular" width={52} height={52} />
            <Box sx={{ flex: 1 }}>
              <Skeleton width="30%" />
              <Skeleton width="60%" height={36} />
            </Box>
            <Skeleton variant="rounded" width={90} height={32} />
          </Stack>
        </CardContent>
      </GlassCard>
      {[3, 4].map((rows) => (
        <GlassCard key={rows}>
          <CardContent sx={{ p: { xs: 2, sm: 3 } }}>
            <Skeleton width="20%" sx={{ mb: 1.5 }} />
            {Array.from({ length: rows }, (_, i) => (
              <Skeleton key={i} width={`${70 - i * 10}%`} />
            ))}
          </CardContent>
        </GlassCard>
      ))}
    </Stack>
  );
}
