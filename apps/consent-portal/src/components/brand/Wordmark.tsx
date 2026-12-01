'use client';

import { Box } from '@wso2/oxygen-ui';
import { withBase } from '@/lib/basePath';

const logo = (file: string) => `url(${withBase(`/${file}`)})`;
/** The bank's name with the logo standing in for its "A": the one place the
 * brand is drawn, so the top bar and the sign-in page cannot drift apart.
 * The bank portal keeps an identical copy -- the two apps share no package.
 *
 * The logo PNG is 96x96 with the glyph at x 12-85, y 12-83. The mark is sized
 * to that glyph alone and the image scaled and shifted to crop the padding, so
 * the gap after it is a letter gap, not padding. Its height is Inter's cap
 * height (0.727em), so it sits on the baseline at the size of a capital.
 *
 * The logo is blue at 40-100% opacity, so on screen it reads lighter than its
 * colour; "pex" takes the mark's average rendered colour so "Apex" reads as
 * one blue. Dark mode has its own, brighter mark for the same reason.
 *
 * Read out as "ApexBank": without the label a screen reader would say "pexBank".
 */
export function Wordmark({ size, weight = 800 }: { size: number; weight?: number }) {
  const h = 'calc(1em * 0.727)';
  return (
    <Box
      component="span"
      role="img"
      aria-label="ApexBank"
      sx={{
        display: 'inline-flex',
        alignItems: 'baseline',
        fontSize: size,
        fontWeight: weight,
        letterSpacing: '-0.02em',
        lineHeight: 1.2,
        color: 'text.primary',
        whiteSpace: 'nowrap',
      }}
    >
      <Box
        component="span"
        aria-hidden
        sx={{
          display: 'inline-block',
          height: h,
          width: `calc(${h} * 74 / 72)`,
          mr: '0.02em',
          backgroundImage: logo('apex-logo.png'),
          backgroundRepeat: 'no-repeat',
          backgroundSize: `calc(${h} * 96 / 72) calc(${h} * 96 / 72)`,
          backgroundPosition: `calc(${h} * -12 / 72) calc(${h} * -12 / 72)`,
          "html[data-color-scheme='dark'] &": { backgroundImage: logo('apex-logo-dark.png') },
        }}
      />
      <Box component="span" aria-hidden sx={{ color: '#5087db', "html[data-color-scheme='dark'] &": { color: '#6585bf' } }}>
        pex
      </Box>
      <Box component="span" aria-hidden>
        Bank
      </Box>
    </Box>
  );
}
