import { Chip } from '@wso2/oxygen-ui';
import type { Tone } from '../domain/home';

/** A small outlined chip, as the retail tables draw theirs, coloured when the colour says something. */
export function StatusChip({ label, tone = 'default' }: { label: string; tone?: Tone }) {
  return <Chip label={label} size="small" variant="outlined" color={tone} />;
}
