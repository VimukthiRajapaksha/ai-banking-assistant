import type { Recommendation } from '../types';

const clean = (o: Record<string, string | undefined>) => Object.fromEntries(Object.entries(o).filter(([, v]) => v !== undefined && v.trim() !== ''));

/** The bodies the officer's actions send. The backend builds an approval's terms and stamps who decided and when. */
export const approvePayload = (input: { conditions?: string; note?: string }) => ({ status: 'APPROVED' as const, decision: clean(input) });
export const declinePayload = (input: { reasonsForOwner: string; note?: string }) => ({ status: 'DECLINED' as const, decision: clean(input) });
export const sendBackPayload = (note: string) => ({ status: 'ANALYSIS' as const, note });
export const editPayload = (input: { summary?: string; conditions?: string }) => ({ recommendation: { officerEdit: input } });

/** The recommendation as the officer should read it: their own edit, but only while it rests on the agent's current summary. */
export function effectiveRecommendation(rec: Recommendation): { summary: string; conditions: string; edited: boolean; staleEdit: boolean } {
  const edit = rec.officerEdit;
  const current = edit !== undefined && edit.basedOnSummary === rec.summary;
  return {
    summary: current ? edit.summary : rec.summary,
    conditions: current ? edit.conditions : (rec.conditions ?? ''),
    edited: current,
    staleEdit: edit !== undefined && !current,
  };
}
