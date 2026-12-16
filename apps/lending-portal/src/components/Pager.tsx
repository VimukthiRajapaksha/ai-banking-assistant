import { useEffect, useState } from 'react';
import { TablePagination } from '@wso2/oxygen-ui';

/** Paging held in the browser: both lists arrive whole from the loan API, a few dozen rows at most. */
export function usePaging<T>(rows: readonly T[], resetKey: string = '') {
  const [page, setPage] = useState(0);
  const [rowsPerPage, setRowsPerPage] = useState(10);
  useEffect(() => setPage(0), [resetKey, rowsPerPage]);
  // A refresh can leave fewer rows than the page we are on.
  const last = Math.max(0, Math.ceil(rows.length / rowsPerPage) - 1);
  const at = Math.min(page, last);
  // Remember the clamp: otherwise a later refresh that grows the list would jump back to the old page by itself.
  useEffect(() => setPage((p) => Math.min(p, last)), [last]);
  return { page: at, rowsPerPage, setPage, setRowsPerPage, slice: rows.slice(at * rowsPerPage, (at + 1) * rowsPerPage) };
}

export function Pager({ count, paging }: { count: number; paging: Pick<ReturnType<typeof usePaging>, 'page' | 'rowsPerPage' | 'setPage' | 'setRowsPerPage'> }) {
  return (
    <TablePagination
      component="div"
      rowsPerPageOptions={[5, 10, 25]}
      count={count}
      page={paging.page}
      rowsPerPage={paging.rowsPerPage}
      onPageChange={(_, p) => paging.setPage(p)}
      onRowsPerPageChange={(e) => paging.setRowsPerPage(Number(e.target.value))}
    />
  );
}
