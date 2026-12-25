"use client";

import { useCallback, useEffect, useRef, useState } from "react";

const SECONDS = 2;

/** Ask again every two seconds while the page is visible. The last good answer stays on screen if one request fails. */
export function useLive<T>(url: string): { data: T | null; problem: string; refresh: () => Promise<void> } {
  const [data, setData] = useState<T | null>(null);
  const [problem, setProblem] = useState("");
  const last = useRef("");

  const refresh = useCallback(async () => {
    try {
      const answer = await fetch(url, { cache: "no-store" });
      if (answer.status === 401) {
        window.location.assign("/console/sign-in");
        return;
      }
      if (answer.status === 404) return setProblem("There is no such incident.");
      if (!answer.ok) throw new Error();
      const text = await answer.text();
      if (text !== last.current) setData(JSON.parse((last.current = text)) as T);
      setProblem("");
    } catch {
      setProblem("The control plane does not answer. What you see may be out of date.");
    }
  }, [url]);

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>;
    let gone = false;
    const again = async () => {
      if (!document.hidden) await refresh();
      if (!gone) timer = setTimeout(again, SECONDS * 1000);
    };
    void again();
    return () => {
      gone = true;
      clearTimeout(timer);
    };
  }, [refresh]);

  return { data, problem, refresh };
}
