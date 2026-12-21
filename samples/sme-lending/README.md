# SME lending sample papers

Sample papers for the SME lending demo: the three papers each business uploads, and a few awkward ones to
show what the agents do when a paper is missing, unreadable or hostile. Every company, person and figure
is invented.

What to enter and what you should see for each folder is in the walkthrough:
[Try the SME lending demo](../../docs/sme-lending/try-it.md). The expected results are kept there, in one place.

| Folder | Use it to show |
|---|---|
| `01-approve-greenleaf/` | A loan the agents recommend and the officer approves |
| `02-decline-northside/` | A loan the credit calculator says the business cannot afford |
| `03-watch-list-harbour/` | A business the bank's screening holds for a person |
| `04-missing-paper/` | An application with no bank statements; `then-add/` holds the paper to add afterwards |
| `05-unreadable-scan/` | A bank statement that is only a picture; `then-replace/` holds a readable one |
| `06-not-a-pdf/` | A picture the form refuses |
| `07-injection-paper/` | A paper that tries to give the agent instructions (cloud only; see the walkthrough) |

Each folder holds `annual-accounts-2025.pdf`, `tax-return-2025.pdf` and `bank-statements-2025.pdf` unless the
table says otherwise. The files are PDFs of about 2 KB, so they sit in the repository.

## How the figures were chosen

The affordability numbers do not come from the papers. The credit calculator reads the seeded account
history in `backends/bank-backend/src/data/business-transactions.js`. The papers are written to agree with that
history (for example, GreenLeaf takes in USD 1,170,006 over the year and Northside USD 960,000), so what the
officer reads in a paper never contradicts what the calculator says. The papers use month names, not dates,
because the seeded history moves with today's date.

If you change the seeded history, change `generate.py` to match, and run it again.

## Regenerate or check the files

Run from `mcp-servers/lending`, which already has reportlab and the table helper the generator reuses:

```bash
cd mcp-servers/lending
uv run python ../../samples/sme-lending/generate.py           # write the files
uv run python ../../samples/sme-lending/generate.py --check   # fail if a committed file differs
```

The output is the same bytes every time, so `--check` can run in review.

The 5 MB per-file limit is checked by the web form before anything is sent. To see it, use any PDF over 5 MB;
none is kept here.
