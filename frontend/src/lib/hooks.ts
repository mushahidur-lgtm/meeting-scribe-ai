"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";

export function useApi<T>(path: string | null, opts?: { refreshMs?: (d: T | null) => number | false }) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(!!path);
  const optsRef = useRef(opts);
  optsRef.current = opts;

  const seq = useRef(0);

  const load = useCallback(async (silent = false) => {
    if (!path) return;
    const mine = ++seq.current; // ignore responses that arrive after a newer request was started
    if (!silent) setLoading(true);
    try { const d = await api<T>(path); if (mine === seq.current) { setData(d); setError(null); } }
    catch (e) { if (mine === seq.current) setError((e as Error).message); }
    finally { if (mine === seq.current) setLoading(false); }
  }, [path]);

  useEffect(() => { void load(); }, [load]);
  useEffect(() => {
    const ms = optsRef.current?.refreshMs?.(data);
    if (!ms) return;
    const t = setTimeout(() => void load(true), ms);
    return () => clearTimeout(t);
  }, [data, load]);

  return { data, error, loading, reload: load, setData };
}
