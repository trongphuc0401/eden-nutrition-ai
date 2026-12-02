import type { BadgeTone } from "@/components/ui/badge";
import { Icon } from "@/components/ui/icon";
import type { ReportVerdict } from "@/lib/report-detail";

const STYLE: Record<ReportVerdict["level"], { box: string; title: string; icon: "check" | "alert"; tone: BadgeTone }> = {
  good: { box: "border-green-line bg-green-soft", title: "text-green-text", icon: "check", tone: "good" },
  adjust: { box: "border-yellow-line bg-yellow-soft", title: "text-yellow-text", icon: "alert", tone: "warn" },
  avoid: { box: "border-coral-line bg-coral-soft", title: "text-coral-strong", icon: "alert", tone: "alert" },
};

export function verdictTone(level: ReportVerdict["level"]): BadgeTone {
  return STYLE[level].tone;
}

/** Answer first: can I drink this, why, and exactly what to change. Meaning is in the words and icon, not only colour. */
export function VerdictCard({ verdict }: { verdict: ReportVerdict }) {
  const style = STYLE[verdict.level];
  return (
    <section aria-labelledby="report-verdict" className={`rounded-xl border p-4 sm:p-5 ${style.box}`}>
      <p className="text-xs font-medium text-muted">Kết luận cho bạn</p>
      <h3 id="report-verdict" className={`mt-1 flex items-center gap-2 text-lg font-semibold ${style.title}`}>
        <Icon name={style.icon} className="size-5 shrink-0" />{verdict.label}
      </h3>
      <div className={`mt-3 grid gap-4 ${verdict.suggestions.length ? "md:grid-cols-2" : ""}`}>
        <div>
          <h4 className="text-sm font-semibold text-strong">Vì sao</h4>
          <ul className="mt-1.5 list-disc space-y-1 pl-5 text-sm leading-6 text-ink">{verdict.reasons.map((item) => <li key={item}>{item}</li>)}</ul>
        </div>
        {verdict.suggestions.length > 0 && (
          <div>
            <h4 className="text-sm font-semibold text-strong">Nên làm</h4>
            <ul className="mt-1.5 list-disc space-y-1 pl-5 text-sm leading-6 text-ink">{verdict.suggestions.map((item) => <li key={item}>{item}</li>)}</ul>
          </div>
        )}
      </div>
    </section>
  );
}
