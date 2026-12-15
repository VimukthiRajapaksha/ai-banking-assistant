import { useId, useRef, useState } from 'react';
import { Alert, Box, Button, Checkbox, FormControlLabel, Stack, TextField, Typography } from '@wso2/oxygen-ui';
import { useNavigate } from 'react-router';
import { ApiError } from '../../api/loanClient';
import { useLoanClient } from '../../api/ClientContext';
import { AiNotice, Section } from '../../components/common';
import { checkFiles, toUpload } from '../../domain/files';
import { useSession } from '../../session';

/** After a timeout: the id of an application of this owner's created since `since`, if the first try was saved after all. */
async function findJustSaved(api: ReturnType<typeof useLoanClient>, since: number): Promise<string | null> {
  try {
    const mine = await api.listOwn();
    return mine.find((a) => Date.parse(a.statusSince) >= since - 2000)?.id ?? null;
  } catch {
    return null;
  }
}

const MAX_PURPOSE = 300;
const MAX_DESCRIPTION = 2000;

export function Apply() {
  const api = useLoanClient();
  const { businessId } = useSession();
  const navigate = useNavigate();
  const [amount, setAmount] = useState('');
  const [term, setTerm] = useState('5');
  const [purpose, setPurpose] = useState('');
  const [description, setDescription] = useState('');
  const [files, setFiles] = useState<File[]>([]);
  const [accounting, setAccounting] = useState(false);
  const [transactions, setTransactions] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const [timedOut, setTimedOut] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const fileHelp = useId();

  const amountNumber = Number(amount);
  const termNumber = Number(term);
  const fileProblem = checkFiles(files);
  const problems = [
    !businessId ? 'Your sign-in is not linked to a business, so an application cannot be made.' : null,
    !(amountNumber > 0) ? 'Enter the amount you want to borrow.' : null,
    !(termNumber > 0) ? 'Enter the term in years.' : null,
    purpose.trim() === '' ? 'Tell us what the loan is for.' : null,
    files.length === 0 ? 'Add your papers as PDF files.' : null,
    fileProblem,
    !accounting || !transactions ? 'Please agree to both uses of your data.' : null,
  ].filter((p): p is string => p !== null);

  async function submit() {
    if (problems.length > 0 || sending || !businessId) return;
    setSending(true);
    setError(null);
    setTimedOut(false);
    const startedAt = Date.now();
    try {
      const documents = await Promise.all(files.map(toUpload));
      const created = await api.create({
        businessId, amount: amountNumber, termYears: termNumber, purpose: purpose.trim(),
        ...(description.trim() ? { description: description.trim() } : {}), documents,
      });
      navigate(`/applications/${created.id}`);
    } catch (e) {
      // A POST is never retried by the app: a timeout can still mean the application was saved. Look for it first.
      if (e instanceof ApiError && (e.status === 504 || e.status === 0)) {
        const saved = await findJustSaved(api, startedAt);
        if (saved) {
          navigate(`/applications/${saved}`);
          return;
        }
        setTimedOut(true);
      }
      setError(e instanceof Error ? e.message : 'Something went wrong. Please try again.');
      setSending(false);
    }
  }

  return (
    <Stack spacing={2} component="form" noValidate onSubmit={(e) => { e.preventDefault(); void submit(); }}>
      <Typography variant="h5" component="h1">Apply for a business loan</Typography>
      <Typography color="text.secondary">Takes about five minutes.</Typography>

      <Section title="1. Loan details">
        <Stack spacing={2}>
          <TextField label="Amount (USD)" type="number" required value={amount} onChange={(e) => setAmount(e.target.value)} slotProps={{ htmlInput: { min: 1, step: 1000 } }} />
          <TextField label="Term (years)" type="number" required value={term} onChange={(e) => setTerm(e.target.value)} slotProps={{ htmlInput: { min: 1, max: 30, step: 1 } }} />
          <TextField label="What is the loan for?" required value={purpose} onChange={(e) => setPurpose(e.target.value)} slotProps={{ htmlInput: { maxLength: MAX_PURPOSE } }} helperText="For example: equipment" />
          <TextField label="Tell us more (optional)" multiline minRows={3} value={description} onChange={(e) => setDescription(e.target.value)} slotProps={{ htmlInput: { maxLength: MAX_DESCRIPTION } }} />
        </Stack>
      </Section>

      <Section title="2. Upload your papers" subtitle="Your annual accounts, your tax return and your bank statements, as PDF files.">
        <Box>
          <input
            ref={input} type="file" accept="application/pdf,.pdf" multiple hidden aria-describedby={fileHelp}
            onChange={(e) => { setFiles([...files, ...Array.from(e.target.files ?? [])]); e.target.value = ''; }}
          />
          <Button variant="outlined" onClick={() => input.current?.click()}>Choose PDF files</Button>
          <Typography id={fileHelp} variant="caption" color="text.secondary" sx={{ display: 'block', mt: 0.5 }}>Each file up to 5 MB, 10 MB in all.</Typography>
          <Stack component="ul" spacing={0.5} sx={{ listStyle: 'none', p: 0, mt: 1 }}>
            {files.map((f, i) => (
              <Stack component="li" key={`${f.name}-${i}`} direction="row" spacing={1} alignItems="center">
                <Typography variant="body2" sx={{ overflowWrap: 'anywhere' }}>{f.name}</Typography>
                <Button size="small" aria-label={`Remove ${f.name}`} onClick={() => setFiles(files.filter((_, j) => j !== i))}>Remove</Button>
              </Stack>
            ))}
          </Stack>
          {fileProblem ? <Alert severity="warning" sx={{ mt: 1 }}>{fileProblem}</Alert> : null}
        </Box>
      </Section>

      <Section title="3. Your permission" subtitle="Apex uses this data only to assess this loan. You can withdraw your permission at any time.">
        <Stack>
          <FormControlLabel control={<Checkbox checked={accounting} onChange={(e) => setAccounting(e.target.checked)} />} label="Apex may read the accounting records in the papers I upload (revenue, costs and debts)." />
          <FormControlLabel control={<Checkbox checked={transactions} onChange={(e) => setTransactions(e.target.checked)} />} label="Apex may read the last 12 months of transactions on my Apex business account." />
        </Stack>
      </Section>

      {error ? (
        <Alert severity="error" role="alert">
          {error}
          {timedOut ? ' We looked and could not find it, but it may still arrive. Please check "Your loan applications" before you try again.' : null}
        </Alert>
      ) : null}
      {problems.length > 0 ? (
        <Typography variant="body2" color="text.secondary" id="apply-problems">Before you submit: {problems.join(' ')}</Typography>
      ) : null}
      <Stack direction="row" spacing={2}>
        <Button type="submit" variant="contained" disabled={problems.length > 0 || sending} aria-describedby="apply-problems">
          {sending ? 'Sending…' : 'Submit application'}
        </Button>
      </Stack>
      <AiNotice />
    </Stack>
  );
}
