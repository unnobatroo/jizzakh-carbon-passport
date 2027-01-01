import { ArrowLeft } from "lucide-react";
import { type Area, type Run, yearOf } from "./api";
import { useAddressedFamily } from "./Family";
import { langQuery, t } from "./lang";
import { Message } from "./Message";
import { NUMBER_FAMILIES, Recalculate } from "./Recalculate";
import { Top } from "./Top";
import { usePassport } from "./usePassport";
import { useView } from "./view";

const PAGE = "view=recalculate&";

/** The page where a reader changes the numbers. */
export function RecalculatePage({ run, areas }: { run: Run; areas: Area[] }) {
  const { area, code, year, setCode, setYear } = useView(areas, PAGE);
  const { passport, failed, isOld, retry } = usePassport(code, year);
  useAddressedFamily(!!passport);
  const isReady = passport && !isOld;
  return (
    <>
      <Top
        {...{ run, areas, code, year }}
        page={PAGE}
        families={NUMBER_FAMILIES}
        cards={isReady && passport}
        onArea={setCode}
        onYear={setYear}
      >
        <a className="back" href={`?area=${code}&year=${year}${langQuery}`}>
          <ArrowLeft size={16} aria-hidden /> <span>{t("К карте", "Back to the map")}</span>
        </a>
      </Top>
      {failed && <Message title={t("Расчёты не загрузились", "The calculations did not load")} onRetry={retry} />}
      {!failed && isReady && <Recalculate key={`${code} ${year}`} passport={passport} now={yearOf(area, year)} />}
      {!failed && !isReady && <Loading />}
    </>
  );
}

const Loading = () => (
  <main className="recalculate story loading" aria-busy="true">
    <p className="sr-only" role="status">
      {t("Загружаем данные…", "Loading data…")}
    </p>
    <section>
      <i />
      <i />
    </section>
    <section>
      <i />
      <i />
      <i />
      <i />
    </section>
  </main>
);
