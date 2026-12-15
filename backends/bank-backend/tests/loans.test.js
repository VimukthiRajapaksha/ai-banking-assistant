import assert from 'node:assert/strict';
import { after, beforeEach, describe, it } from 'node:test';

import {
  DECIDE, OWN, STAFF, SYSTEM, call, close, createApplication, jwt, newApplication, owner, pdf, recommendation, reset,
  setState, staff, state, system,
} from './helpers.js';

after(close);
beforeEach(() => {
  reset();
  delete process.env.BANK_BACKEND_ALLOW_NO_TOKEN;
  delete process.env.HOST;
  delete process.env.BANK_BACKEND_REQUIRED_PAPERS;
});

const ready = (id, over = {}) => setState(id, { status: 'READY_FOR_DECISION', recommendation: recommendation(), ...over });

describe('who is calling', () => {
  it('refuses a request with no token', async () => {
    assert.equal((await call('GET', '/applications', null)).status, 403);
  });
  it('lets a token-less caller in as system only when the local switch is on and the host is loopback', async () => {
    process.env.BANK_BACKEND_ALLOW_NO_TOKEN = 'true';
    assert.equal((await call('POST', '/applications', null, newApplication())).status, 201);
    process.env.HOST = '0.0.0.0';
    assert.equal((await call('GET', '/applications', null)).status, 403);
    delete process.env.BANK_BACKEND_ALLOW_NO_TOKEN;
    process.env.HOST = '127.0.0.1';
    assert.equal((await call('GET', '/applications', null)).status, 403);
  });
  it('refuses a token with only the decide scope, an unrelated scope, or no scope', async () => {
    for (const scope of [DECIDE, 'apex:bank:accounts:read', '']) {
      assert.equal((await call('GET', '/applications', jwt({ sub: 'x', scope }))).status, 403, scope);
    }
  });
  it('refuses an owner token with no sub', async () => {
    assert.equal((await call('GET', '/applications', jwt({ scope: OWN.join(' '), business_id: 'biz-greenleaf' }))).status, 403);
  });
  it('treats a token mixing owner and staff or system scopes as an owner', async () => {
    const id = await createApplication('owner-a');
    const mixed = jwt({ sub: 'owner-a', business_id: 'biz-greenleaf', scope: [...OWN, ...STAFF, DECIDE, ...SYSTEM].join(' ') });
    ready(id);
    assert.equal((await call('PATCH', `/applications/${id}`, mixed, { status: 'APPROVED', decision: {} })).status, 403);
    assert.equal((await call('GET', `/applications/${id}`, mixed)).body.recommendation, undefined);
  });
  it('treats a token with staff and system scopes as staff', async () => {
    const id = await createApplication();
    const both = jwt({ sub: 'officer-1', scope: [...STAFF, ...SYSTEM].join(' ') });
    ready(id);
    assert.equal((await call('GET', `/applications/${id}`, both)).body.recommendation.suggestion, 'APPROVE');
    assert.equal((await call('PATCH', `/applications/${id}`, both, { figures: { x: { value: 1 } } })).status, 403);
  });
});

describe('an owner creates', () => {
  it('stores the owner and answers with the owner view', async () => {
    const res = await call('POST', '/applications', owner(), newApplication());
    assert.equal(res.status, 201);
    assert.equal(res.body.status, 'SUBMITTED');
    assert.equal(state.applications.get(res.body.id).ownerId, 'owner-a');
    for (const hidden of ['ownerId', 'recommendation', 'figures', 'checklist', 'note', 'consent', 'decision']) {
      assert.equal(hidden in res.body, false, hidden);
    }
  });
  it('refuses an application for another business, or a token with no business_id', async () => {
    assert.equal((await call('POST', '/applications', owner('owner-a', 'biz-greenleaf'), newApplication({ businessId: 'biz-northside' }))).status, 403);
    assert.equal((await call('POST', '/applications', jwt({ sub: 'o', scope: OWN.join(' ') }), newApplication())).status, 403);
  });
  it('refuses without the own:create scope, and refuses staff', async () => {
    assert.equal((await call('POST', '/applications', owner('o', 'biz-greenleaf', ['apex:bank:loans:own:read']), newApplication())).status, 403);
    assert.equal((await call('POST', '/applications', staff(), newApplication())).status, 403);
  });
  it('keeps the original checks: consent, amounts, known business', async () => {
    const t = owner();
    assert.equal((await call('POST', '/applications', t, newApplication({ consent: { accounting: true, transactions: false } }))).status, 400);
    assert.equal((await call('POST', '/applications', t, newApplication({ amount: -1 }))).status, 400);
    assert.equal((await call('POST', '/applications', owner('o', 'biz-nope'), newApplication({ businessId: 'biz-nope' }))).status, 400);
  });
  it('lets a system caller create an application with no owner, invisible to owners', async () => {
    const res = await call('POST', '/applications', system(), newApplication());
    assert.equal(res.status, 201);
    assert.equal(res.body.ownerId, null);
    assert.equal((await call('GET', `/applications/${res.body.id}`, owner())).status, 404);
  });
});

describe('papers', () => {
  const bad = (documents) => call('POST', '/applications', owner(), newApplication({ documents }));
  it('accepts only PDFs, checked by their first bytes and size', async () => {
    assert.equal((await bad([{ name: 'a.html', contentType: 'text/html', content: Buffer.from('<script>').toString('base64') }])).status, 400);
    assert.equal((await bad([{ name: 'a.png', contentType: 'image/png', content: Buffer.from('x').toString('base64').padEnd(8, '=') }])).status, 400);
    assert.equal((await bad([{ name: 'a.pdf', contentType: 'application/pdf', content: Buffer.from('<html>1234').toString('base64') }])).status, 400);
    const big = Buffer.concat([Buffer.from('%PDF-'), Buffer.alloc(5_000_000)]).toString('base64');
    assert.equal((await bad([{ name: 'big.pdf', contentType: 'application/pdf', content: big }])).status, 400);
    assert.equal((await bad([{ name: 'a.pdf', contentType: 'application/pdf', content: '!!!' }])).status, 400);
    // PDF bytes declared as another type: the declared type is what a browser would trust
    assert.equal((await bad([{ name: 'a.html', contentType: 'text/html', content: pdf().content }])).status, 400);
  });
  it('serves a paper as an attachment with nosniff, to its owner and to staff only', async () => {
    const id = await createApplication('owner-a');
    const doc = state.applications.get(id).documents[0];
    const own = await call('GET', `/applications/${id}/documents/${doc.id}`, owner('owner-a'));
    assert.equal(own.status, 200);
    assert.match(own.headers.get('content-disposition'), /^attachment;/);
    assert.equal(own.headers.get('x-content-type-options'), 'nosniff');
    assert.equal((await call('GET', `/applications/${id}/documents/${doc.id}`, owner('owner-b', 'biz-northside'))).status, 404);
    assert.equal((await call('GET', `/applications/${id}/documents/${doc.id}`, staff())).status, 200);
  });
  it('lets an owner list and open papers by id', async () => {
    const id = await createApplication('owner-a');
    const view = (await call('GET', `/applications/${id}`, owner('owner-a'))).body;
    assert.deepEqual(Object.keys(view.documents[0]).sort(), ['contentType', 'id', 'name', 'size']);
  });
});

describe('an owner reads', () => {
  it('only their own applications', async () => {
    const mine = await createApplication('owner-a');
    const theirs = await createApplication('owner-b', 'biz-northside');
    const list = (await call('GET', '/applications', owner('owner-a'))).body;
    assert.deepEqual(list.map((a) => a.id), [mine]);
    assert.equal((await call('GET', `/applications/${theirs}`, owner('owner-a'))).status, 404);
    assert.equal((await call('GET', `/applications/${mine}`, owner('owner-a'))).status, 200);
  });
  it('never sees what the agents wrote, and sees IN_REVIEW for the internal statuses', async () => {
    const id = await createApplication('owner-a');
    for (const status of ['ANALYSIS', 'READY_FOR_DECISION', 'MANUAL_WORK']) {
      setState(id, { status, recommendation: recommendation(), figures: { x: { value: 1 } }, checklist: { a: { status: 'PRESENT' } }, note: 'Referred to a person: the business matched the bank\'s screening.' });
      const body = (await call('GET', `/applications/${id}`, owner('owner-a'))).body;
      assert.equal(body.status, 'IN_REVIEW', status);
      for (const hidden of ['recommendation', 'figures', 'checklist', 'note', 'decision', 'toFix']) assert.equal(hidden in body, false, `${status}: ${hidden}`);
      assert.equal(JSON.stringify(body).includes('screening'), false);
    }
    const list = (await call('GET', '/applications?status=IN_REVIEW', owner('owner-a'))).body;
    assert.equal(list.length, 1);
    assert.equal(list[0].status, 'IN_REVIEW');
  });
  it('shows what to fix only while waiting, from the required papers and the papers on file', async () => {
    const id = await createApplication('owner-a');
    const docs = state.applications.get(id).documents;
    setState(id, { status: 'WAITING_FOR_OWNER', checklist: { annual_accounts: { status: 'PRESENT', documentId: docs[0].id }, tax_return: { status: 'UNREADABLE', documentId: docs[1].id, note: 'blurry, paper-derived text' } } });
    const body = (await call('GET', `/applications/${id}`, owner('owner-a'))).body;
    assert.deepEqual(body.toFix, [
      { paper: 'annual_accounts', status: 'PRESENT' },
      { paper: 'tax_return', status: 'UNREADABLE' },
      { paper: 'bank_statements', status: 'MISSING' },
    ]);
    assert.equal(JSON.stringify(body).includes('blurry'), false);
    setState(id, { checklist: { annual_accounts: { status: 'PRESENT', documentId: 'doc-gone' } } });
    assert.equal((await call('GET', `/applications/${id}`, owner('owner-a'))).body.toFix[0].status, 'MISSING');
    process.env.BANK_BACKEND_REQUIRED_PAPERS = 'passport';
    assert.deepEqual((await call('GET', `/applications/${id}`, owner('owner-a'))).body.toFix, [{ paper: 'passport', status: 'MISSING' }]);
    setState(id, { status: 'SUBMITTED' });
    assert.equal('toFix' in (await call('GET', `/applications/${id}`, owner('owner-a'))).body, false);
  });
  it('sees only the decision fields meant for them once decided', async () => {
    const id = await createApplication('owner-a');
    setState(id, { status: 'APPROVED', decision: { kind: 'APPROVED', decidedBy: 'officer-1', decidedAt: 'x', terms: { amount: 1, termYears: 5, rate: 0.085, monthlyRepayment: 2 }, conditions: 'c', note: 'n' } });
    const d = (await call('GET', `/applications/${id}`, owner('owner-a'))).body.decision;
    assert.deepEqual(Object.keys(d).sort(), ['conditions', 'kind', 'note', 'terms']);
  });
  it('needs the own:read scope', async () => {
    const id = await createApplication('owner-a');
    assert.equal((await call('GET', `/applications/${id}`, owner('owner-a', 'biz-greenleaf', ['apex:bank:loans:own:create']))).status, 403);
  });
});

describe('an owner adds papers and accepts', () => {
  it('adds papers while waiting, which sends the application back to SUBMITTED', async () => {
    const id = await createApplication('owner-a');
    setState(id, { status: 'WAITING_FOR_OWNER' });
    const res = await call('POST', `/applications/${id}/papers`, owner('owner-a'), { documents: [pdf('bank2.pdf')] });
    assert.equal(res.status, 200);
    assert.equal(res.body.status, 'SUBMITTED');
    assert.equal(res.body.documents.length, 4);
    assert.ok(state.applications.get(id).statusSince);
  });
  it('refuses papers in any other status, for another owner, with no papers, or a non-PDF', async () => {
    const id = await createApplication('owner-a');
    assert.equal((await call('POST', `/applications/${id}/papers`, owner('owner-a'), { documents: [pdf()] })).status, 409);
    setState(id, { status: 'WAITING_FOR_OWNER' });
    assert.equal((await call('POST', `/applications/${id}/papers`, owner('owner-b', 'biz-northside'), { documents: [pdf()] })).status, 404);
    assert.equal((await call('POST', `/applications/${id}/papers`, owner('owner-a'), { documents: [] })).status, 400);
    assert.equal((await call('POST', `/applications/${id}/papers`, owner('owner-a'), { documents: [{ name: 'a', contentType: 'image/png', content: 'AAAA' }] })).status, 400);
    assert.equal((await call('POST', `/applications/${id}/papers`, owner('owner-a', 'biz-greenleaf', ['apex:bank:loans:own:read']), { documents: [pdf()] })).status, 403);
    assert.equal((await call('POST', `/applications/${id}/papers`, staff(), { documents: [pdf()] })).status, 403);
    assert.equal((await call('POST', `/applications/${id}/papers`, system(), { documents: [pdf()] })).status, 403);
  });
  it('accepts an approved offer, and only that', async () => {
    const id = await createApplication('owner-a');
    assert.equal((await call('POST', `/applications/${id}/acceptance`, owner('owner-a'))).status, 409);
    setState(id, { status: 'APPROVED', decision: { kind: 'APPROVED' } });
    assert.equal((await call('POST', `/applications/${id}/acceptance`, owner('owner-b', 'biz-northside'))).status, 404);
    assert.equal((await call('POST', `/applications/${id}/acceptance`, staff())).status, 403);
    const res = await call('POST', `/applications/${id}/acceptance`, owner('owner-a'));
    assert.equal(res.status, 200);
    assert.equal(res.body.status, 'ACCEPTED');
    assert.equal((await call('POST', `/applications/${id}/acceptance`, owner('owner-a'))).status, 409);
  });
  it('never lets an owner PATCH', async () => {
    const id = await createApplication('owner-a');
    for (const body of [{ status: 'READY_FOR_DECISION' }, { note: 'x' }, { figures: { a: { value: 1 } } }]) {
      assert.equal((await call('PATCH', `/applications/${id}`, owner('owner-a'), body)).status, 403);
    }
  });
});

describe('staff reads', () => {
  it('everything, with a summary that carries the suggestion, the business name and when the status changed', async () => {
    const id = await createApplication('owner-a');
    ready(id);
    const full = (await call('GET', `/applications/${id}`, staff())).body;
    assert.equal(full.recommendation.suggestion, 'APPROVE');
    const row = (await call('GET', '/applications', staff())).body[0];
    assert.equal(row.suggestion, 'APPROVE');
    assert.equal(row.businessName, 'GreenLeaf Packaging Ltd');
    assert.ok(row.statusSince);
    assert.equal((await call('GET', '/applications', staff('o', ['apex:bank:loans:staff:edit']))).status, 403);
  });
});

describe('staff changes, from the right status only', () => {
  const edit = (id, officerEdit, token = staff()) => call('PATCH', `/applications/${id}`, token, { recommendation: { officerEdit } });

  it('edits the recommendation beside the agent\'s text, stamped by the backend', async () => {
    const id = await createApplication();
    ready(id);
    const res = await edit(id, { summary: 'Officer wording.' });
    assert.equal(res.status, 200);
    const rec = res.body.recommendation;
    assert.equal(rec.summary, 'The business can carry the repayment.');
    assert.deepEqual({ ...rec.officerEdit, at: 'x' }, { summary: 'Officer wording.', conditions: 'Review in a year.', at: 'x', by: 'officer-1', basedOnSummary: 'The business can carry the repayment.' });
    // a later edit of one field keeps what the officer last wrote in the other
    assert.equal((await edit(id, { conditions: 'None.' })).body.recommendation.officerEdit.summary, 'Officer wording.');
    // but once the agent writes a new summary, the old edit no longer applies
    setState(id, { recommendation: { ...state.applications.get(id).recommendation, summary: 'A new agent summary.' } });
    assert.equal((await edit(id, { conditions: 'Again.' })).body.recommendation.officerEdit.summary, 'A new agent summary.');
  });
  it('edits only in READY_FOR_DECISION, and only the summary and the conditions', async () => {
    const id = await createApplication();
    ready(id, { status: 'ANALYSIS' });
    assert.equal((await edit(id, { summary: 'x' })).status, 409);
    ready(id);
    assert.equal((await edit(id, { suggestion: 'DECLINE' })).status, 403);
    assert.equal((await edit(id, { summary: 'x', at: 'forged', by: 'someone' })).status, 403);
    assert.equal((await edit(id, {})).status, 403);
    assert.equal((await call('PATCH', `/applications/${id}`, staff(), { recommendation: { summary: 'x' } })).status, 403);
    assert.equal((await edit(id, { summary: 5 })).status, 400);
    assert.equal(state.applications.get(id).recommendation.summary, 'The business can carry the repayment.');
  });
  it('sends back from READY_FOR_DECISION with a note, and from nowhere else', async () => {
    const id = await createApplication();
    ready(id);
    assert.equal((await call('PATCH', `/applications/${id}`, staff(), { status: 'ANALYSIS' })).status, 403);
    assert.equal((await call('PATCH', `/applications/${id}`, staff(), { status: 'ANALYSIS', note: '' })).status, 400);
    const res = await call('PATCH', `/applications/${id}`, staff(), { status: 'ANALYSIS', note: 'Look at the fees again.' });
    assert.equal(res.status, 200);
    assert.equal(res.body.status, 'ANALYSIS');
    assert.equal(res.body.note, 'Look at the fees again.');
    for (const status of ['MANUAL_WORK', 'ANALYSIS', 'SUBMITTED', 'APPROVED']) {
      setState(id, { status });
      assert.equal((await call('PATCH', `/applications/${id}`, staff(), { status: 'ANALYSIS', note: 'x' })).status, 409, status);
    }
  });
  it('approves with terms the backend builds, and stamps who and when', async () => {
    const id = await createApplication();
    ready(id);
    const res = await call('PATCH', `/applications/${id}`, staff('officer-1'), { status: 'APPROVED', decision: { conditions: 'Monthly accounts.', note: 'Fine.' } });
    assert.equal(res.status, 200);
    assert.equal(res.body.status, 'APPROVED');
    assert.deepEqual(res.body.decision.terms, { amount: 250000, termYears: 5, rate: 0.085, monthlyRepayment: 5129.13 });
    assert.equal(res.body.decision.decidedBy, 'officer-1');
    assert.ok(res.body.decision.decidedAt);
    assert.equal(res.body.decision.kind, 'APPROVED');
  });
  it('refuses an approval that sends its own terms or stamps', async () => {
    const id = await createApplication();
    ready(id);
    for (const decision of [{ terms: { rate: 0.01 } }, { decidedBy: 'someone' }, { kind: 'DECLINED' }]) {
      assert.equal((await call('PATCH', `/applications/${id}`, staff(), { status: 'APPROVED', decision })).status, 400, JSON.stringify(decision));
    }
  });
  it('needs the decide scope, a status that allows it, an assessment, and someone other than the owner', async () => {
    const id = await createApplication('owner-a');
    ready(id);
    const noDecide = staff('officer-1', STAFF);
    assert.equal((await call('PATCH', `/applications/${id}`, noDecide, { status: 'APPROVED' })).status, 403);
    assert.equal((await call('PATCH', `/applications/${id}`, noDecide, { status: 'DECLINED', decision: { reasonsForOwner: 'x' } })).status, 403);
    const sameAsOwner = staff('owner-a');
    assert.equal((await call('PATCH', `/applications/${id}`, sameAsOwner, { status: 'APPROVED' })).status, 403);
    setState(id, { recommendation: recommendation({ affordability: undefined }) });
    assert.equal((await call('PATCH', `/applications/${id}`, staff(), { status: 'APPROVED' })).status, 409);
    for (const status of ['SUBMITTED', 'ANALYSIS', 'MANUAL_WORK', 'APPROVED', 'DECLINED', 'ACCEPTED']) {
      setState(id, { status, recommendation: recommendation() });
      assert.equal((await call('PATCH', `/applications/${id}`, staff(), { status: 'APPROVED' })).status, 409, status);
    }
  });
  it('declines from READY_FOR_DECISION or MANUAL_WORK with reasons for the owner', async () => {
    const id = await createApplication();
    ready(id);
    assert.equal((await call('PATCH', `/applications/${id}`, staff(), { status: 'DECLINED' })).status, 400);
    assert.equal((await call('PATCH', `/applications/${id}`, staff(), { status: 'DECLINED', decision: { reasonsForOwner: 'x', terms: {} } })).status, 400);
    const res = await call('PATCH', `/applications/${id}`, staff(), { status: 'DECLINED', decision: { reasonsForOwner: 'The repayment is more than monthly cash.' } });
    assert.equal(res.status, 200);
    assert.deepEqual(Object.keys(res.body.decision).sort(), ['decidedAt', 'decidedBy', 'kind', 'reasonsForOwner']);
    const other = await createApplication('owner-b', 'biz-harbour');
    setState(other, { status: 'MANUAL_WORK' });
    assert.equal((await call('PATCH', `/applications/${other}`, staff(), { status: 'DECLINED', decision: { reasonsForOwner: 'Referred.' } })).status, 200);
    setState(other, { status: 'ANALYSIS' });
    assert.equal((await call('PATCH', `/applications/${other}`, staff(), { status: 'DECLINED', decision: { reasonsForOwner: 'x' } })).status, 409);
  });
  it('does not re-decide a decided application, and replaces the decision whole', async () => {
    const id = await createApplication();
    ready(id);
    await call('PATCH', `/applications/${id}`, staff(), { status: 'APPROVED', decision: { conditions: 'c' } });
    assert.equal((await call('PATCH', `/applications/${id}`, staff(), { status: 'DECLINED', decision: { reasonsForOwner: 'x' } })).status, 409);
    setState(id, { status: 'READY_FOR_DECISION' });
    const res = await call('PATCH', `/applications/${id}`, staff(), { status: 'DECLINED', decision: { reasonsForOwner: 'x' } });
    assert.equal('terms' in res.body.decision, false);
    assert.equal('conditions' in res.body.decision, false);
  });
  it('can write nothing else: not figures, checklist, documents, other statuses, or a decision alone', async () => {
    const id = await createApplication();
    ready(id);
    const attempts = [
      { figures: { turnover: { value: 1 } } }, { checklist: { a: { status: 'PRESENT' } } }, { documents: [pdf()] },
      { status: 'ACCEPTED' }, { status: 'PAPERS_COMPLETE' }, { status: 'READY_FOR_DECISION' }, { decision: { kind: 'APPROVED' } },
      { note: 'hi' }, { amount: 1 }, { status: 'APPROVED', amount: 1 },
    ];
    for (const body of attempts) assert.equal((await call('PATCH', `/applications/${id}`, staff(), body)).status, 403, JSON.stringify(body));
  });
  it('needs the staff:edit scope', async () => {
    const id = await createApplication();
    ready(id);
    assert.equal((await edit(id, { summary: 'x' }, staff('o', ['apex:bank:loans:staff:read', DECIDE]))).status, 403);
  });
});

describe('a system caller keeps the original behaviour', () => {
  it('merges objects one level deep and adds papers', async () => {
    const id = await createApplication();
    const t = system();
    await call('PATCH', `/applications/${id}`, t, { figures: { a: { value: 1 } } });
    const res = await call('PATCH', `/applications/${id}`, t, { figures: { b: { value: 2 } }, documents: [pdf('x.pdf')] });
    assert.deepEqual(Object.keys(res.body.figures).sort(), ['a', 'b']);
    assert.equal(res.body.documents.length, 4);
  });
  it('stamps statusSince only when the status changes', async () => {
    const id = await createApplication();
    const before = state.applications.get(id).statusSince;
    await new Promise((r) => setTimeout(r, 5));
    await call('PATCH', `/applications/${id}`, system(), { status: 'SUBMITTED' });
    assert.equal(state.applications.get(id).statusSince, before);
    await call('PATCH', `/applications/${id}`, system(), { status: 'PAPERS_COMPLETE' });
    assert.notEqual(state.applications.get(id).statusSince, before);
  });
  it('still needs decide for a decision, and stamps who decided', async () => {
    const id = await createApplication();
    assert.equal((await call('PATCH', `/applications/${id}`, system(), { status: 'APPROVED' })).status, 403);
    assert.equal((await call('PATCH', `/applications/${id}`, system(), { decision: { kind: 'APPROVED' } })).status, 403);
    const res = await call('PATCH', `/applications/${id}`, system([...SYSTEM, DECIDE]), { status: 'APPROVED', decision: { kind: 'APPROVED', decidedBy: 'forged' } });
    assert.equal(res.status, 200);
    assert.equal(res.body.decision.decidedBy, 'mcp-client');
  });
  it('still refuses nulls, unknown fields and an empty body, and 404s an unknown id', async () => {
    const id = await createApplication();
    assert.equal((await call('PATCH', `/applications/${id}`, system(), { note: null })).status, 400);
    assert.equal((await call('PATCH', `/applications/${id}`, system(), { ownerId: 'x' })).status, 400);
    assert.equal((await call('PATCH', `/applications/${id}`, system(), {})).status, 400);
    assert.equal((await call('PATCH', '/applications/app-00000000', system(), { note: 'x' })).status, 404);
  });
  it('clears a note with an empty string, as the Credit agent\'s save does', async () => {
    const id = await createApplication();
    await call('PATCH', `/applications/${id}`, system(), { note: 'look again' });
    assert.equal((await call('PATCH', `/applications/${id}`, system(), { note: '' })).body.note, '');
  });
});

describe('the full status table and the remaining edges', () => {
  const ALL = ['SUBMITTED', 'WAITING_FOR_OWNER', 'PAPERS_COMPLETE', 'ANALYSIS', 'READY_FOR_DECISION', 'APPROVED', 'DECLINED', 'ACCEPTED', 'MANUAL_WORK'];
  const refusedFrom = async (allowed, body, token = staff()) => {
    const id = await createApplication();
    for (const status of ALL.filter((x) => !allowed.includes(x))) {
      setState(id, { status, recommendation: recommendation(), decision: null });
      const res = await call('PATCH', `/applications/${id}`, token, body);
      assert.equal(res.status, 409, `${JSON.stringify(body)} from ${status}`);
    }
    for (const status of allowed) {
      setState(id, { status, recommendation: recommendation(), decision: null });
      assert.equal((await call('PATCH', `/applications/${id}`, token, body)).status, 200, `${JSON.stringify(body)} from ${status}`);
    }
  };
  it('edits only from READY_FOR_DECISION', () => refusedFrom(['READY_FOR_DECISION'], { recommendation: { officerEdit: { summary: 'x' } } }));
  it('sends back only from READY_FOR_DECISION', () => refusedFrom(['READY_FOR_DECISION'], { status: 'ANALYSIS', note: 'again' }));
  it('approves only from READY_FOR_DECISION', () => refusedFrom(['READY_FOR_DECISION'], { status: 'APPROVED' }));
  it('declines only from READY_FOR_DECISION and MANUAL_WORK', () => refusedFrom(['READY_FOR_DECISION', 'MANUAL_WORK'], { status: 'DECLINED', decision: { reasonsForOwner: 'No.' } }));
  it('refuses a self-decision for a decline too', async () => {
    const id = await createApplication('owner-a');
    ready(id);
    assert.equal((await call('PATCH', `/applications/${id}`, staff('owner-a'), { status: 'DECLINED', decision: { reasonsForOwner: 'x' } })).status, 403);
  });
  it('refuses a decision of null, an incomplete assessment, and a staff token with no sub', async () => {
    const id = await createApplication();
    ready(id);
    assert.equal((await call('PATCH', `/applications/${id}`, staff(), { status: 'APPROVED', decision: null })).status, 400);
    setState(id, { recommendation: recommendation({ affordability: { verdict: 'TIGHT' } }) });
    assert.equal((await call('PATCH', `/applications/${id}`, staff(), { status: 'APPROVED' })).status, 409);
    setState(id, { recommendation: recommendation() });
    const nosub = jwt({ scope: [...STAFF, DECIDE].join(' ') });
    assert.equal((await call('PATCH', `/applications/${id}`, nosub, { status: 'APPROVED' })).status, 403);
    assert.equal((await call('PATCH', `/applications/${id}`, nosub, { recommendation: { officerEdit: { summary: 'x' } } })).status, 403);
  });
  it('shows an owner list that leaves out the staff fields, and names only owner statuses in its error', async () => {
    await createApplication('owner-a');
    const row = (await call('GET', '/applications', owner('owner-a'))).body[0];
    assert.deepEqual(Object.keys(row).sort(), ['amount', 'id', 'status', 'statusSince', 'termYears', 'updatedAt']);
    const bad = await call('GET', '/applications?status=NOPE', owner('owner-a'));
    assert.equal(bad.status, 400);
    assert.ok(bad.body.error.includes('IN_REVIEW') && !bad.body.error.includes('MANUAL_WORK'));
  });
  it('lets the system path add PDFs only', async () => {
    const id = await createApplication();
    const html = { name: 'x.html', contentType: 'text/html', content: pdf().content };
    assert.equal((await call('PATCH', `/applications/${id}`, system(), { documents: [html] })).status, 400);
    assert.equal((await call('PATCH', `/applications/${id}`, system(), { documents: [pdf('ok.pdf')] })).status, 200);
  });
  it('reads scopes from a list, from scp, and from both claims together', async () => {
    const id = await createApplication('owner-a');
    const asList = jwt({ sub: 'owner-a', business_id: 'biz-greenleaf', scope: OWN });
    assert.equal((await call('GET', `/applications/${id}`, asList)).status, 200);
    const viaScp = jwt({ sub: 'owner-a', business_id: 'biz-greenleaf', scp: OWN });
    assert.equal((await call('GET', `/applications/${id}`, viaScp)).status, 200);
    ready(id);
    const split = jwt({ sub: 'officer-1', scope: [...STAFF, DECIDE].join(' '), scp: OWN });
    assert.equal((await call('PATCH', `/applications/${id}`, split, { status: 'APPROVED' })).status, 403);
  });
  it('lets no token in unless the header is absent, even with the local switch on', async () => {
    process.env.BANK_BACKEND_ALLOW_NO_TOKEN = 'true';
    const res = await fetch(`${(await import('./helpers.js')).base}/applications`, { headers: { Authorization: 'Bearer not.a.jwt' } });
    assert.equal(res.status, 403);
    assert.equal((await call('GET', '/applications', null)).status, 200);
  });
  it('answers the same for an unknown business and a business that is not the owner\'s, and caps long text', async () => {
    const t = owner('owner-a', 'biz-greenleaf');
    assert.equal((await call('POST', '/applications', t, newApplication({ businessId: 'biz-nope' }))).status, 403);
    assert.equal((await call('POST', '/applications', t, newApplication({ businessId: 'biz-northside' }))).status, 403);
    assert.equal((await call('POST', '/applications', t, newApplication({ purpose: 'x'.repeat(301) }))).status, 400);
    assert.equal((await call('POST', '/applications', t, newApplication({ description: 'x'.repeat(2001) }))).status, 400);
  });
});
