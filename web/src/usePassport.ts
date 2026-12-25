import { useCallback, useEffect, useState } from "react";
import { get, type Passport } from "./api";

type Answer = { path: string; passport?: Passport; error?: string };

/** The details of one area and year. While the next one loads, the last one stays, marked as old. */
export function usePassport(code: string, year: number) {
  const path = `/passports/${code}?year=${year}`;
  const [answer, setAnswer] = useState<Answer>();
  const load = useCallback(() => {
    let current = true;
    get<Passport>(path).then(
      (passport) => current && setAnswer({ path, passport }),
      (e: Error) => current && setAnswer({ path, error: e.message }),
    );
    return () => { current = false; };
  }, [path]);
  useEffect(load, [load]);
  return { passport: answer?.passport, error: answer?.path === path ? answer.error : undefined, isOld: answer?.path !== path, retry: load };
}
