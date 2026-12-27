import { useState } from "react";
import { Link, NavLink, useLocation } from "react-router-dom";
import { useAuth } from "../../auth/AuthContext";
import { Icon, type IconName } from "./Icon";
import {
  INFO_NAV,
  SYS_NAV,
  WORK_NAV,
  isActive,
  isGroup,
  visibleEntries,
  type NavEntry,
  type NavGroup,
} from "./nav";
import { setRail } from "./rail";

const OPEN_KEY = "vr-nav-open";

function loadOpen(): Set<string> {
  try {
    return new Set(JSON.parse(localStorage.getItem(OPEN_KEY) ?? "[]") as string[]);
  } catch {
    return new Set();
  }
}

function Group({
  group,
  path,
  open,
  title,
  onToggle,
}: {
  group: NavGroup;
  path: string;
  open: boolean;
  title?: string;
  onToggle: () => void;
}) {
  const id = `nav-gruppe-${group.id}`;
  const containsActive = group.items.some((i) => isActive(i, path));
  return (
    <li>
      <button
        className={`nav-entry nav-group${containsActive ? " contains-active" : ""}`}
        aria-expanded={open}
        aria-controls={id}
        title={title}
        onClick={onToggle}
      >
        <Icon name={group.icon} />
        <span className="nav-label">{group.label}</span>
        <Icon name={open ? "chevronDown" : "chevronRight"} size={18} className="chevron" />
      </button>
      <ul id={id} className="nav-sub" hidden={!open}>
        {group.items.map((i) => (
          <li key={i.to}>
            <Link
              to={i.to}
              className={`nav-entry${isActive(i, path) ? " active" : ""}`}
              aria-current={isActive(i, path) ? "page" : undefined}
            >
              {i.label}
            </Link>
          </li>
        ))}
      </ul>
    </li>
  );
}

function AppTab({ to, icon, label, active }: { to: string; icon: IconName; label: string; active: boolean }) {
  return (
    <li>
      <Link
        className={`app-tab${active ? " active" : ""}`}
        to={to}
        state={{ chosen: true }}
        aria-current={active ? "true" : undefined}
      >
        <Icon name={icon} size={22} />
        <span>{label}</span>
      </Link>
    </li>
  );
}

export function Sidebar({ open, rail }: { open: boolean; rail: boolean }) {
  const { me, can, branding } = useAuth();
  const { pathname, search } = useLocation();
  const full = pathname + search;
  const area = pathname.startsWith("/admin") ? "sys" : "banking";
  const work = visibleEntries(WORK_NAV, can);
  const sys = visibleEntries(SYS_NAV, can) as NavGroup[];
  const entries: NavEntry[] = area === "sys" ? sys : work;
  const [openGroups, setOpenGroups] = useState<Set<string>>(loadOpen);
  // Die Gruppe mit der aktuellen Seite ist aufgeklappt, außer sie wurde auf dieser Seite zugeklappt.
  const [activeClosedOn, setActiveClosedOn] = useState<string | null>(null);
  const activeGroupId =
    (entries.find((e) => isGroup(e) && e.items.some((i) => isActive(i, full))) as NavGroup | undefined)?.id ??
    null;
  const isOpen = (id: string) => (id === activeGroupId ? activeClosedOn !== pathname : openGroups.has(id));

  const toggle = (id: string) => {
    if (id === activeGroupId) {
      setActiveClosedOn(isOpen(id) ? pathname : null);
      return;
    }
    const next = new Set(openGroups);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    setOpenGroups(next);
    localStorage.setItem(OPEN_KEY, JSON.stringify([...next]));
  };

  // In der Symbolleiste haben Gruppen keinen Platz für ihre Seiten: Der Klick klappt aus und zeigt sie.
  const expandAt = (id: string) => {
    setRail(false);
    if (!isOpen(id)) toggle(id);
  };

  const links = me?.workspace?.app_links ?? [];
  // TA-N03: Reiter „sys“ nur mit mindestens einem Verwaltungspunkt; Info bleibt über das Profilmenü erreichbar
  const sysStart =
    sys.find((g) => g.id !== INFO_NAV.id)?.items[0]?.to ?? (area === "sys" ? pathname : undefined);
  return (
    <aside className="sidebar" id="seitennavigation" data-open={open}>
      <nav aria-label="Anwendungen">
        <ul className="app-tabs">
          <AppTab to="/" icon="banking" label="banking" active={area === "banking"} />
          {sysStart && (
            <>
              <li className="app-tabs-sep" aria-hidden="true" />
              <AppTab to={sysStart} icon="gear" label="sys" active={area === "sys"} />
            </>
          )}
        </ul>
      </nav>
      <div className="app-title">
        VAMIREO<span>.banking</span>
        {area === "sys" && <div className="app-subtitle">Systemverwaltung</div>}
      </div>
      <nav className="nav" aria-label={area === "sys" ? "Systemverwaltung" : "Hauptnavigation"}>
        <ul className="plain">
          {entries.map((e) =>
            isGroup(e) ? (
              <Group
                key={e.id}
                group={e}
                path={full}
                open={!rail && isOpen(e.id)}
                title={rail ? e.label : undefined}
                onToggle={() => (rail ? expandAt(e.id) : toggle(e.id))}
              />
            ) : (
              <li key={e.to}>
                <NavLink to={e.to} end className="nav-entry" title={rail ? e.label : undefined}>
                  <Icon name={e.icon} />
                  <span className="nav-label">{e.label}</span>
                </NavLink>
              </li>
            ),
          )}
        </ul>
      </nav>
      {links.length > 0 && (
        <nav className="app-links" aria-label="Weitere VAMIREO-Anwendungen">
          <ul className="plain">
            {links.map((l) => (
              <li key={l.key}>
                {/* TA-Q04: neuer Tab, ohne Weitergabe von Anmeldedaten oder Kennungen */}
                <a
                  className="nav-entry"
                  href={l.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  title={rail ? l.label : undefined}
                >
                  <Icon name="external" size={18} />
                  <span className="nav-label">{l.label}</span>
                  <span className="sr-only"> (öffnet in neuem Tab)</span>
                </a>
              </li>
            ))}
          </ul>
        </nav>
      )}
      <button
        className="nav-entry rail-btn"
        aria-expanded={!rail}
        aria-controls="seitennavigation"
        title={rail ? "Navigation ausklappen" : undefined}
        onClick={() => setRail(!rail)}
      >
        <Icon name={rail ? "expand" : "collapse"} />
        <span className="nav-label">{rail ? "Navigation ausklappen" : "Navigation einklappen"}</span>
      </button>
      <div className="sidebar-foot">
        {branding?.product_name} {branding?.version}
      </div>
    </aside>
  );
}
