import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError } from './api/loanClient';
import { pollDelay } from './domain/poll';

export interface Loaded<T> { data: T | null; error: string | null; loading: boolean; reload: () => void }

const messageOf = (e: unknown) => (e instanceof ApiError ? e.message : 'Something went wrong. Please try again.');

/** Run an async loader when `key` changes, and again on `reload()`. A late answer for an old key is dropped. */
export function useLoad<T>(load: () => Promise<T>, key: string): Loaded<T> {
  const [state, setState] = useState<{ data: T | null; error: string | null; loading: boolean }>({ data: null, error: null, loading: true });
  const [tick, setTick] = useState(0);
  const loader = useRef(load);
  useEffect(() => {
    loader.current = load;
  });
  useEffect(() => {
    let current = true;
    setState((s) => ({ ...s, loading: true, error: null }));
    loader.current().then(
      (data) => current && setState({ data, error: null, loading: false }),
      (e) => current && setState((s) => ({ data: s.data, error: messageOf(e), loading: false })),
    );
    return () => {
      current = false;
    };
  }, [key, tick]);
  return { ...state, reload: useCallback(() => setTick((t) => t + 1), []) };
}

/** Keep an application fresh: look again after a delay (quick at first, then gentle) until `keepGoing` says stop.
 * A failed look keeps the last good data and tries again later. */
export function usePolled<T>(load: () => Promise<T>, key: string, keepGoing: (data: T) => boolean): Loaded<T> {
  const [state, setState] = useState<{ data: T | null; error: string | null; loading: boolean }>({ data: null, error: null, loading: true });
  const [tick, setTick] = useState(0);
  const loader = useRef(load);
  const goOn = useRef(keepGoing);
  useEffect(() => {
    loader.current = load;
    goOn.current = keepGoing;
  });
  useEffect(() => {
    let current = true;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let attempt = 0;
    const look = async () => {
      try {
        const data = await loader.current();
        if (!current) return;
        setState({ data, error: null, loading: false });
        if (goOn.current(data)) timer = setTimeout(look, pollDelay(attempt++));
      } catch (e) {
        if (!current) return;
        setState((s) => ({ data: s.data, error: messageOf(e), loading: false }));
        // A session that has ended will not come back by asking again: wait for the person to sign in.
        if (e instanceof ApiError && e.status === 401) return;
        timer = setTimeout(look, pollDelay(Math.max(attempt++, 12)));
      }
    };
    setState((s) => ({ ...s, loading: s.data === null }));
    void look();
    return () => {
      current = false;
      if (timer) clearTimeout(timer);
    };
  }, [key, tick]);
  return { ...state, reload: useCallback(() => setTick((t) => t + 1), []) };
}

export { messageOf };
