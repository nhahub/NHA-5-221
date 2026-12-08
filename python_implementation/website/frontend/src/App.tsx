import { useEffect, useState } from "react";
import { CommandMenu } from "./components/CommandMenu";
import { Disclaimer } from "./components/Disclaimer";
import { Header } from "./components/Header";
import { SideRail } from "./components/SideRail";
import { PAGE_COMMANDS } from "./lib/commands";
import { AssistantPage } from "./pages/AssistantPage";
import { DashboardPage } from "./pages/DashboardPage";
import { MethodologyPage } from "./pages/MethodologyPage";
import { PredictPage } from "./pages/PredictPage";

function readPage(): string {
  const hash = window.location.hash.replace("#", "");
  const match = PAGE_COMMANDS.find((page) => page.id === hash);
  return match ? match.id : "dashboard";
}

export function App() {
  const [page, setPage] = useState<string>(readPage);
  const [commandOpen, setCommandOpen] = useState(false);
  const [noticeVisible, setNoticeVisible] = useState(true);

  useEffect(() => {
    const handleHashChange = () => {
      setPage(readPage());
      document.getElementById("main")?.scrollTo({ top: 0 });
    };
    const handleKeyDown = (event: globalThis.KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setCommandOpen((open) => !open);
      }
    };
    window.addEventListener("hashchange", handleHashChange);
    window.addEventListener("keydown", handleKeyDown);
    return () => {
      window.removeEventListener("hashchange", handleHashChange);
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, []);

  const currentLabel = PAGE_COMMANDS.find((item) => item.id === page)?.label ?? "Dashboard";

  return (
    <div className="app">
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <Header currentLabel={currentLabel} onOpenCommand={() => setCommandOpen(true)} />
      <div className="shell">
        <SideRail current={page} />
        <main id="main" tabIndex={-1} className="main-scroll">
          <div className="page">
            {page === "dashboard" ? <DashboardPage /> : null}
            {page === "predict" ? <PredictPage /> : null}
            {page === "assistant" ? <AssistantPage /> : null}
            {page === "methodology" ? <MethodologyPage /> : null}
            <footer className="site-footer">
              <p className="muted small">
                Data: US Accidents (2016–2023) by Sobhan Moosavi, via Kaggle. Severity describes reported traffic impact, not injury or fatality risk. Not safety or emergency advice.
              </p>
            </footer>
          </div>
        </main>
      </div>
      {noticeVisible ? <Disclaimer onDismiss={() => setNoticeVisible(false)} /> : null}
      <CommandMenu open={commandOpen} onClose={() => setCommandOpen(false)} />
    </div>
  );
}
