import { cn } from "@/lib/utils";

export function Progress({ value, className, tone = "slate" }: { value: number; className?: string; tone?: "slate" | "red" | "green" }) {
  const clamped = Math.max(0, Math.min(100, value));
  const color = { slate: "bg-slate-900", red: "bg-red-500", green: "bg-emerald-500" }[tone];
  return (
    <div
      className={cn("h-1.5 w-full overflow-hidden rounded-full bg-slate-100", className)}
      role="progressbar"
      aria-valuenow={clamped}
      aria-valuemin={0}
      aria-valuemax={100}
    >
      <div className={cn("h-full rounded-full transition-[width] duration-500", color)} style={{ width: `${clamped}%` }} />
    </div>
  );
}
