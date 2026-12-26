import {
  useLayoutEffect,
  useRef,
  useState,
  type KeyboardEvent,
  type PointerEvent,
  type ReactNode,
} from "react";
import { axisTicks } from "./period";

const LEFT = 58;
const BOTTOM = 20;
const TOP = 10;
const RIGHT = 8;

/** Achsenwerte mit so vielen Stellen, dass sie sich unterscheiden. */
const axis = (v: number, step: number) =>
  v.toLocaleString("de-DE", {
    minimumFractionDigits: 0,
    maximumFractionDigits: Number.isInteger(step) ? 0 : 2,
  });

/** Breite des Rahmens, damit Schrift und Linien auf jedem Gerät gleich groß bleiben. */
function useWidth() {
  const ref = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(600);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    const measure = () => setWidth(Math.max(240, el.clientWidth));
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(el);
    return () => observer.disconnect();
  }, []);
  return [ref, width] as const;
}

/**
 * Gemeinsamer Rahmen: Gitter, Achse, Ablesen mit Maus, Finger oder Pfeiltasten. Alle Werte stehen zusätzlich als Text
 * oder Tabelle auf der Seite, das Diagramm ist nie die einzige Quelle.
 */
function Frame({
  label,
  height,
  labels,
  ticks,
  tip,
  children,
}: {
  label: string;
  height: number;
  labels: string[];
  ticks: number[];
  tip: (i: number) => ReactNode;
  children: (g: {
    x: (i: number) => number;
    y: (v: number) => number;
    slot: number;
    active: number | null;
  }) => ReactNode;
}) {
  const [ref, width] = useWidth();
  const [active, setActive] = useState<number | null>(null);
  const n = labels.length;
  const slot = (width - LEFT - RIGHT) / Math.max(n, 1);
  const low = ticks[0]!;
  const high = ticks.at(-1)!;
  const x = (i: number) => LEFT + slot * (i + 0.5);
  const y = (v: number) => TOP + ((high - v) / (high - low)) * (height - TOP - BOTTOM);
  const every = Math.max(1, Math.ceil((n * 46) / (width - LEFT - RIGHT)));
  const current = active !== null && active < n ? active : null;

  const point = (e: PointerEvent<HTMLDivElement>) => {
    const i = Math.floor((e.clientX - e.currentTarget.getBoundingClientRect().left - LEFT) / slot);
    setActive(i >= 0 && i < n ? i : null);
  };
  const key = (e: KeyboardEvent) => {
    const next = {
      ArrowRight: Math.min(n - 1, (current ?? -1) + 1),
      ArrowLeft: Math.max(0, (current ?? n) - 1),
      Home: 0,
      End: n - 1,
      Escape: null,
    }[e.key];
    if (next === undefined) return;
    e.preventDefault();
    setActive(next);
  };
  const right = current !== null && x(current) > width / 2;
  return (
    <div
      ref={ref}
      className="chart"
      role="group"
      aria-label={`${label}. Mit den Pfeiltasten ablesen.`}
      tabIndex={0}
      onPointerMove={point}
      onPointerDown={point}
      onPointerLeave={() => setActive(null)}
      onBlur={() => setActive(null)}
      onKeyDown={key}
    >
      <svg viewBox={`0 0 ${width} ${height}`} height={height} aria-hidden="true">
        {ticks.map((t) => (
          <g key={t}>
            <line
              className={t === 0 ? "chart-zero" : "chart-grid"}
              x1={LEFT}
              x2={width - RIGHT}
              y1={y(t)}
              y2={y(t)}
            />
            <text x={LEFT - 6} y={y(t) + 4} textAnchor="end">
              {axis(t, high - low === 0 ? 1 : ticks[1]! - ticks[0]!)}
            </text>
          </g>
        ))}
        {current !== null && (
          <rect
            className="chart-cursor"
            x={x(current) - Math.max(slot, 3) / 2}
            width={Math.max(slot, 3)}
            y={TOP}
            height={height - TOP - BOTTOM}
          />
        )}
        {children({ x, y, slot, active: current })}
        {labels.map(
          (l, i) =>
            (n - 1 - i) % every === 0 && (
              <text key={i} x={x(i)} y={height - 5} textAnchor="middle">
                {l}
              </text>
            ),
        )}
      </svg>
      <div aria-live="polite">
        {current !== null && (
          <div
            className="chart-tip"
            style={right ? { right: width - x(current) + 12 } : { left: x(current) + 12 }}
          >
            {tip(current)}
          </div>
        )}
      </div>
    </div>
  );
}

/** Balken mit abgerundetem Datenende, an der Nulllinie gerade. */
function column(x: number, zero: number, end: number, width: number): string {
  const r = Math.min(4, width / 2, Math.abs(end - zero));
  const s = end <= zero ? 1 : -1;
  return `M${x} ${zero}V${end + s * r}Q${x} ${end} ${x + r} ${end}H${x + width - r}Q${x + width} ${end} ${x + width} ${end + s * r}V${zero}Z`;
}

/** Gruppierte Säulen, höchstens zwei Reihen, alle Werte ab 0. */
export function ColumnChart({
  label,
  labels,
  series,
  tip,
}: {
  label: string;
  labels: string[];
  series: { name: string; values: number[] }[];
  tip: (i: number) => ReactNode;
}) {
  return (
    <>
      <div className="chart-legend">
        {series.map((s, n) => (
          <span key={s.name}>
            <span className={`chart-key s${n + 1}`} />
            {s.name}
          </span>
        ))}
        <span className="muted">in Euro</span>
      </div>
      <Frame
        label={label}
        height={240}
        labels={labels}
        ticks={axisTicks(
          series.flatMap((s) => s.values),
          true,
        )}
        tip={tip}
      >
        {({ x, y, slot }) => {
          const width = Math.max(1, Math.min(24, (slot * 0.8) / series.length - 2));
          const total = series.length * (width + 2) - 2;
          return series.map((s, n) =>
            s.values.map(
              (v, i) =>
                v !== 0 && (
                  <path
                    key={`${n}-${i}`}
                    className={`chart-fill-${n + 1}`}
                    d={column(x(i) - total / 2 + n * (width + 2), y(0), y(v), width)}
                  />
                ),
            ),
          );
        }}
      </Frame>
    </>
  );
}

/** Linie über die Zeit. Fehlende Werte unterbrechen sie, ungesicherte Abschnitte sind gestrichelt (B-A-03). */
export function LineChart({
  label,
  labels,
  values,
  uncertain,
  height = 240,
  tip,
}: {
  label: string;
  labels: string[];
  values: (number | null)[];
  uncertain?: boolean[];
  height?: number;
  tip: (i: number) => ReactNode;
}) {
  const known = values.filter((v): v is number => v !== null);
  return (
    <Frame label={label} height={height} labels={labels} ticks={axisTicks(known, false)} tip={tip}>
      {({ x, y, active }) => {
        // Zusammenhängende Abschnitte gleicher Art als eine Linie zeichnen
        const runs: { dashed: boolean; d: string }[] = [];
        for (let i = 1; i < values.length; i++) {
          const [a, b] = [values[i - 1], values[i]];
          if (a == null || b == null) continue;
          const dashed = Boolean(uncertain?.[i] || uncertain?.[i - 1]);
          const last = runs.at(-1);
          const start = `M${x(i - 1)} ${y(a)}`;
          const to = `L${x(i)} ${y(b)}`;
          if (last && last.dashed === dashed && values[i - 2] != null) last.d += to;
          else runs.push({ dashed, d: start + to });
        }
        const last = values.findLastIndex((v) => v !== null);
        const dots = [...new Set([last, active ?? last])].filter((i) => i >= 0 && values[i] != null);
        return (
          <>
            {runs.map((r) => (
              <path key={r.d} className={`chart-line${r.dashed ? " uncertain" : ""}`} d={r.d} />
            ))}
            {dots.map((i) => (
              <circle key={i} className="chart-dot" cx={x(i)} cy={y(values[i]!)} r={5} />
            ))}
          </>
        );
      }}
    </Frame>
  );
}
