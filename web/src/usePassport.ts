import { useEffect, useState } from "react";
import { get, type Passport } from "./api";

type Answer = { path: string; passport?: Passport; failed?: boolean };

/** The details of one area and year. While the next one loads, the last one stays, marked as old. */
export function usePassport(code: string, year: number) {
  const path = `/passports/${code}?year=${year}`;
  const [answer, setAnswer] = useState<Answer>();
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let current = true;
    get<Passport>(path).then(
      (passport) => current && setAnswer({ path, passport }),
      () => current && setAnswer({ path, failed: true }),
    );
    return () => {
      current = false;
    };
  }, [path, attempt]);
  const retry = () => {
    setAnswer(undefined);
    setAttempt((n) => n + 1);
  };
  return {
    passport: answer?.passport,
    failed: answer?.path === path && answer.failed,
    isOld: answer?.path !== path,
    retry,
  };
}
