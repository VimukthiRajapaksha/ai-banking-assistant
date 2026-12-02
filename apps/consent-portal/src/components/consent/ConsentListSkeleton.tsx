'use client';

import { Box, Skeleton, Stack } from '@wso2/oxygen-ui';
import { GlassCard } from '../GlassCard';

/** A page of consent rows without their data: shown while the list is read
 * from the consent store, so navigating to it responds at once. */
export function ConsentListSkeleton({ rows = 5 }: { rows?: number }) {
  return (
    <Stack spacing={1.5} aria-busy="true" aria-label="Loading consents">
      <Skeleton width={220} height={40} />
      {Array.from({ length: rows }, (_, i) => (
        <GlassCard key={i}>
          <Stack direction="row" spacing={2} alignItems="center" sx={{ p: 2 }}>
            <Skeleton variant="circular" width={40} height={40} />
            <Box sx={{ flex: 1 }}>
              <Skeleton width="45%" />
              <Skeleton width="25%" />
            </Box>
            <Skeleton variant="rounded" width={80} height={26} />
          </Stack>
        </GlassCard>
      ))}
    </Stack>
  );
}
