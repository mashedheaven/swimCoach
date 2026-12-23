import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { api, ApiError, fmt } from "../api";
import type { LinkedDevice, SwimSession, WatchSummary } from "../api";
import { Card, ErrorBox, Icon, PageHeader, Skeleton, Spinner, StrokeChip, StrokeLegend, StrokeTimeline, btn, fmtDate } from "../components/ui";

// Same order the watch apps list styles in.
const STYLE_ORDER = ["freestyle", "breaststroke", "backstroke", "butterfly"];
const codeChars = (s: string) => s.toUpperCase().replace(/[^A-Z0-9]/g, "");

function SwimCard({ s, onDelete }: { s: SwimSession; onDelete: (s: SwimSession) => void }) {
  const segs = s.motion?.segments || [];
  const styles = STYLE_ORDER.filter((st) => segs.some((g) => g.style === st));
  const style = s.stroke_style || s.motion_style;
  const metrics: [string, string][] = [
    ["Distance", fmt.distance(s.distance_m)],
    ["Time", fmt.duration(s.duration_s)],
    ["Pace /100 m", fmt.pace(s.pace_per_100m_s)],
    ["Laps", s.laps == null ? "–" : String(s.laps)],
    ["Strokes/lap", s.strokes_per_lap == null ? "–" : String(Math.round(s.strokes_per_lap))],
    ["Avg HR", s.avg_hr == null ? "–" : `${Math.round(s.avg_hr)} bpm`],
  ];
  return (
    <article className="bg-white border border-rule rounded-[20px] p-[22px] flex flex-col gap-4">
      <div className="flex justify-between items-center gap-2.5 flex-wrap">
        <b className="text-[17px]">{fmtDate(s.started_at, true)}</b>
        <div className="flex gap-2 items-center ml-auto">
          {style && <StrokeChip stroke={style} />}
          <button type="button" onClick={() => onDelete(s)} className={`${btn.danger} !min-h-10 !px-3`} aria-label="Delete swim">
            <Icon name="trash" size={16} />
          </button>
        </div>
      </div>
      <div className="grid grid-cols-3 sm:grid-cols-6 gap-3">
        {metrics.map(([k, v]) => (
          <div key={k}><div className="text-[12.5px] text-muted">{k}</div><div className="num text-lg font-semibold">{v}</div></div>
        ))}
      </div>
      {segs.length > 0 && (
        <div className="flex flex-col gap-2">
          <StrokeTimeline segments={segs.map((g) => ({ stroke: g.style === "rest" ? null : g.style, weight: Math.max(0.001, g.end - g.start) }))}
            label="Second-by-second strokes from wrist motion" />
          <StrokeLegend strokes={styles} rest={segs.some((g) => g.style === "rest")} />
        </div>
      )}
      {s.motion?.stroke_rate != null && (
        <span className="text-[13px] text-muted">Stroke rate {Math.round(s.motion.stroke_rate)}/min · from wrist motion</span>
      )}
    </article>
  );
}

export default function WatchSwims() {
  const [swims, setSwims] = useState<SwimSession[] | null>(null);
  const [devices, setDevices] = useState<LinkedDevice[]>([]);
  const [week, setWeek] = useState<WatchSummary["week"] | null>(null);
  const [error, setError] = useState("");
  const [code, setCode] = useState("");
  const [linking, setLinking] = useState(false);
  const [linkMsg, setLinkMsg] = useState("");
  const [linkErr, setLinkErr] = useState("");

  const load = useCallback(async () => {
    try {
      const [s, d, w] = await Promise.all([api.swimSessions(), api.devices(), api.watchSummary()]);
      setSwims(s); setDevices(d); setWeek(w.week); setError("");
    } catch (e) { setError((e as Error).message); }
  }, []);

  useEffect(() => { load(); }, [load]);

  const link = async (e: FormEvent) => {
    e.preventDefault();
    setLinking(true); setLinkErr(""); setLinkMsg("");
    try {
      await api.linkDevice(codeChars(code));
      setLinkMsg("Watch linked. It finishes signing in within a few seconds.");
      setCode("");
      load();
    } catch (err) { setLinkErr((err as Error).message); }
    finally { setLinking(false); }
  };

  // "Not found" means it's already gone (removed on the phone or in another tab), so showing the current list is enough.
  const removeThenReload = async (request: Promise<unknown>) => {
    const failure = await request.then(() => "", (e: ApiError) => (e.status === 404 ? "" : e.message));
    await load();
    if (failure) setError(failure);
  };

  const unlink = (d: LinkedDevice) => {
    if (!confirm(`Unlink ${d.name || "this watch"}? It stops syncing swims until you link it again.`)) return;
    removeThenReload(api.unlinkDevice(d.id));
  };

  const remove = (s: SwimSession) => {
    if (!confirm("Delete this swim and its wrist-motion recording? This can't be undone.")) return;
    removeThenReload(api.deleteSwim(s.id));
  };

  return (
    <div className="space-y-6">
      <PageHeader title="Watch swims" subtitle="Pool swims from your Apple Watch or Wear OS watch" />
      {error && <ErrorBox message={error} />}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 items-start">
        <div className="lg:col-span-2 flex flex-col gap-4">
          {!swims && !error && (
            <div className="bg-white border border-rule rounded-[20px] p-[22px] flex flex-col gap-4" aria-busy>
              <Skeleton className="h-5 w-48 rounded-md" />
              <Skeleton className="h-10 w-full rounded-lg" />
              <Skeleton className="h-4 w-full rounded-full" />
            </div>
          )}
          {swims && swims.length === 0 && (
            <div className="text-center py-12 px-6 rounded-[20px] border-2 border-dashed border-pool-300 bg-pool-50">
              <h3 className="text-lg font-bold text-ink">No watch swims yet</h3>
              <p className="text-muted mt-1 max-w-md mx-auto">Link your watch on the right, then start a pool swim in SwimSensei on the watch. It appears here when the watch syncs.</p>
            </div>
          )}
          {swims?.map((s) => <SwimCard key={s.id} s={s} onDelete={remove} />)}
        </div>

        <div className="flex flex-col gap-4">
          <Card glass title="Link a watch">
            <form onSubmit={link} className="flex flex-col gap-3">
              <label className="flex flex-col gap-1.5">
                <span className="text-sm font-bold text-deep">6-character code</span>
                <input value={code} onChange={(e) => setCode(e.target.value)} maxLength={7} autoComplete="off" spellCheck={false}
                  className="num h-12 px-3.5 rounded-[14px] border border-pool-200 bg-white text-[22px] tracking-[.12em] uppercase focus:ring-2 focus:ring-pool-400 focus:outline-none" />
              </label>
              <button type="submit" className={`${btn.primary} w-full`} disabled={codeChars(code).length !== 6 || linking}>
                {linking ? "Linking…" : "Link"}
              </button>
              {linkMsg && <p className="text-sm font-bold text-[#10774F]" role="status">{linkMsg}</p>}
              {linkErr && <p className="text-sm font-bold text-[#BB3328]" role="alert">{linkErr}</p>}
            </form>
            <p className="mt-3 text-[13.5px] leading-relaxed text-muted">Open SwimSensei on your Apple Watch or Wear OS watch. It shows a 6-character code; enter it here.</p>
          </Card>

          {devices.length > 0 && (
            <Card title="Linked devices">
              <ul className="flex flex-col gap-3.5">
                {devices.map((d) => {
                  const wear = d.platform === "wear_os";
                  return (
                    <li key={d.id} className="flex gap-3 items-center">
                      <span className={`w-10 h-10 rounded-xl flex items-center justify-center ${wear ? "bg-[#E2F4EC] text-[#10774F]" : "bg-pool-100 text-pool-600"}`}>
                        <Icon name="watch" />
                      </span>
                      <div className="flex-1 min-w-0">
                        <b className="block truncate">{d.name || "Watch"}</b>
                        <div className="text-[13px] text-muted">{wear ? "Wear OS · " : ""}Last seen {fmtDate(d.last_seen || d.linked_at, true) || "never"}</div>
                      </div>
                      <button type="button" onClick={() => unlink(d)} className={`${btn.ghost} !min-h-10 !text-sm !px-3.5`}>Unlink</button>
                    </li>
                  );
                })}
              </ul>
            </Card>
          )}

          <Card title="This week">
            {week ? (
              <div className="grid grid-cols-3 gap-2.5">
                <div><div className="num text-2xl font-semibold">{week.sessions}</div><div className="text-[13px] text-muted">{week.sessions === 1 ? "swim" : "swims"}</div></div>
                <div><div className="num text-2xl font-semibold">{(week.distance_m / 1000).toFixed(2)}</div><div className="text-[13px] text-muted">km</div></div>
                <div><div className="num text-2xl font-semibold">{fmt.hours(week.duration_s)}</div><div className="text-[13px] text-muted">hours</div></div>
              </div>
            ) : !error ? <Spinner /> : null}
          </Card>
        </div>
      </div>
    </div>
  );
}
