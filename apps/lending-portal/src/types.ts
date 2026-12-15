/** The shapes the loan API returns (backends/bank-backend/openapi.yaml). */

/** What an owner sees: ANALYSIS, READY_FOR_DECISION and MANUAL_WORK all arrive as IN_REVIEW. */
export type OwnerStatus =
  | 'SUBMITTED' | 'WAITING_FOR_OWNER' | 'PAPERS_COMPLETE' | 'IN_REVIEW' | 'APPROVED' | 'DECLINED' | 'ACCEPTED';

export type StaffStatus =
  | 'SUBMITTED' | 'WAITING_FOR_OWNER' | 'PAPERS_COMPLETE' | 'ANALYSIS' | 'READY_FOR_DECISION'
  | 'APPROVED' | 'DECLINED' | 'ACCEPTED' | 'MANUAL_WORK';

export interface DocumentInfo { id: string; name: string; contentType: string; size: number }

export interface Terms { amount: number; termYears: number; rate: number; monthlyRepayment: number }

export interface OwnerDecision {
  kind: 'APPROVED' | 'DECLINED';
  terms?: Terms;
  conditions?: string;
  note?: string;
  reasonsForOwner?: string;
}

export type PaperState = 'PRESENT' | 'MISSING' | 'UNREADABLE';

export interface OwnerApplication {
  id: string;
  businessId: string;
  amount: number;
  termYears: number;
  purpose: string;
  description: string | null;
  status: OwnerStatus;
  statusSince: string;
  documents: DocumentInfo[];
  toFix?: { paper: string; status: PaperState }[];
  decision?: OwnerDecision;
  createdAt: string;
  updatedAt: string;
}

export interface OwnerSummary { id: string; amount: number; termYears: number; status: OwnerStatus; statusSince: string; updatedAt: string }

export interface StaffSummary {
  id: string;
  businessId: string;
  businessName: string | null;
  amount: number;
  termYears: number;
  status: StaffStatus;
  statusSince: string;
  suggestion: 'APPROVE' | 'DECLINE' | null;
  updatedAt: string;
}

export interface Affordability {
  monthlyCash: number;
  monthsCovered: number;
  oneOffExcluded: number;
  largestSource: string | null;
  largestSourcePercent: number;
  feeCount: number;
  monthlyRepayment: number;
  rate: number;
  cashCover: number;
  verdict: 'COMFORTABLE' | 'TIGHT' | 'NOT_AFFORDABLE';
  reasonCodes: string[];
}

export interface Recommendation {
  suggestion: 'APPROVE' | 'DECLINE';
  summary: string;
  reasons: { point: string; evidence: string }[];
  conditions?: string;
  screening?: { watchListMatch: boolean };
  affordability?: Affordability;
  officerEdit?: { summary: string; conditions: string; at: string; by: string; basedOnSummary: string };
}

export interface ChecklistEntry { status: PaperState; documentId?: string; note?: string }
export interface Figure { value: number; unit: string; documentId: string; page: number; confidence: 'HIGH' | 'MEDIUM' | 'LOW' }

export interface Application {
  id: string;
  ownerId: string | null;
  businessId: string;
  amount: number;
  termYears: number;
  purpose: string;
  description: string | null;
  consent: { accounting: boolean; transactions: boolean; at: string };
  status: StaffStatus;
  statusSince: string;
  documents: DocumentInfo[];
  checklist: Record<string, ChecklistEntry>;
  figures: Record<string, Figure>;
  recommendation: Recommendation | null;
  decision: (OwnerDecision & { decidedAt: string; decidedBy: string }) | null;
  note: string | null;
  createdAt: string;
  updatedAt: string;
}

export interface Business { id: string; name: string; customerSince: string; watchListMatch: boolean }

export interface Upload { name: string; contentType: 'application/pdf'; content: string }
