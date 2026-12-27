import { useState } from "react";
import { Outlet, useLocation } from "react-router-dom";
import { Sidebar } from "./shell/Sidebar";
import { Topbar } from "./shell/Topbar";
import { useRail } from "./shell/rail";
import { UpdateBanner } from "./shell/UpdateBanner";

/** Rahmen im VAMIREO-Design: Kopfzeile, Seitennavigation mit App-Umschalter, Inhalt. */
export function Layout() {
  const { pathname } = useLocation();
  // Auf kleinen Bildschirmen gilt „geöffnet“ nur für die Seite, auf der geöffnet wurde.
  const [openedOn, setOpenedOn] = useState<string | null>(null);
  const navOpen = openedOn === pathname;
  const setNavOpen = (open: boolean) => setOpenedOn(open ? pathname : null);
  const rail = useRail();
  return (
    <div className="shell" data-rail={rail}>
      <a className="skip-link" href="#inhalt">
        Zum Inhalt springen
      </a>
      <Topbar navOpen={navOpen} onToggleNav={() => setNavOpen(!navOpen)} />
      <div className="shell-body">
        <Sidebar open={navOpen} rail={rail} />
        <main id="inhalt" className="content" tabIndex={-1}>
          <UpdateBanner />
          <Outlet />
        </main>
      </div>
    </div>
  );
}
