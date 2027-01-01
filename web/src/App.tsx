import { useEffect, useState } from "react";
import { type Inventory, loadInventory } from "./api";
import { t } from "./lang";
import { MainPage } from "./MainPage";
import { Message } from "./Message";
import { RecalculatePage } from "./RecalculatePage";

export function App() {
  const [inventory, setInventory] = useState<Inventory>();
  const [failed, setFailed] = useState(false);
  const load = () => {
    setFailed(false);
    loadInventory().then(setInventory, () => setFailed(true));
  };
  useEffect(load, []);
  if (failed)
    return (
      <Message title={t("Данные не загрузились", "The data did not load")} onRetry={load}>
        <p>
          {t("Сервер не отвечает. Попробуйте через минуту.", "The server is not answering. Try again in a minute.")}
        </p>
      </Message>
    );
  if (!inventory) return <Loading />;
  const isRecalculate = new URLSearchParams(location.search).get("view") === "recalculate";
  return isRecalculate ? <RecalculatePage {...inventory} /> : <MainPage {...inventory} />;
}

/** The page's own layout, still empty, so nothing jumps when the figures arrive. */
const Loading = () => (
  <>
    <header className="top">
      <strong>{t("Углеродный паспорт", "Carbon passport")}</strong>
      <i className="blank" />
      <i className="blank" />
    </header>
    <main className="page loading" aria-busy="true">
      <div className="map" />
      <div className="story">
        <p className="sr-only" role="status">
          {t("Загружаем данные…", "Loading data…")}
        </p>
        <section>
          <i />
          <i />
          <i />
          <i />
          <i />
          <i />
          <i />
          <i />
        </section>
        <section>
          <i />
          <i />
        </section>
      </div>
    </main>
  </>
);
