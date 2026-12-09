import { AlertCircle, AlertTriangle, CircleDot } from "lucide-react";

import { Card, CardHeader } from "@/components/ui/card";
import { cn, formatDate, formatDuration } from "@/lib/utils";
import type { ProcessingEvent } from "@/types/api";

const ICON = { info: CircleDot, warning: AlertTriangle, error: AlertCircle };
const COLOR = { info: "text-slate-400", warning: "text-amber-500", error: "text-red-500" };

export function EventTimeline({ events }: { events: ProcessingEvent[] }) {
  return (
    <Card>
      <CardHeader title="Processing history" description="Every stage, retry, correction and review decision." />
      <ol className="max-h-96 space-y-3 overflow-y-auto px-5 py-4">
        {[...events].reverse().map((event) => {
          const Icon = ICON[event.level];
          return (
            <li key={event.id} className="flex gap-3 text-sm">
              <Icon className={cn("mt-0.5 size-4 shrink-0", COLOR[event.level])} aria-hidden />
              <div className="min-w-0 flex-1">
                <p className="text-slate-800">{event.message}</p>
                <p className="text-xs text-slate-400">
                  <span className="uppercase tracking-wide">{event.stage}</span> · {formatDate(event.created_at, true)}
                  {event.duration_ms !== null && ` · ${formatDuration(event.duration_ms)}`}
                </p>
              </div>
            </li>
          );
        })}
      </ol>
    </Card>
  );
}
