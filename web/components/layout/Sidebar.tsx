"use client";

import { FileSearch, FileStack, GitCompareArrows, ShieldAlert, Upload } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { cn } from "@/lib/utils";

const NAV = [
  { href: "/upload", label: "Upload", icon: Upload },
  { href: "/documents", label: "Documents", icon: FileStack },
  { href: "/review", label: "Review queue", icon: ShieldAlert },
  { href: "/search", label: "Search", icon: FileSearch },
  { href: "/cross-verify", label: "Cross-verify", icon: GitCompareArrows },
];

export function Sidebar() {
  const pathname = usePathname();
  return (
    <aside className="hidden w-56 shrink-0 border-r border-slate-200 bg-white md:block">
      <div className="flex h-14 items-center gap-2 border-b border-slate-200 px-5">
        <div className="grid size-7 place-items-center rounded-md bg-slate-900 text-xs font-bold text-white">CG</div>
        <span className="text-sm font-semibold text-slate-900">CareGuide DocAI</span>
      </div>
      <nav className="space-y-0.5 p-3" aria-label="Main">
        {NAV.map(({ href, label, icon: Icon }) => {
          const active = pathname === href || pathname.startsWith(`${href}/`);
          return (
            <Link
              key={href}
              href={href}
              className={cn(
                "flex items-center gap-2.5 rounded-md px-3 py-2 text-sm transition-colors",
                active ? "bg-slate-100 font-medium text-slate-900" : "text-slate-600 hover:bg-slate-50 hover:text-slate-900",
              )}
              aria-current={active ? "page" : undefined}
            >
              <Icon className="size-4" aria-hidden />
              {label}
            </Link>
          );
        })}
      </nav>
    </aside>
  );
}

export function MobileNav() {
  const pathname = usePathname();
  return (
    <nav className="flex gap-1 overflow-x-auto border-b border-slate-200 bg-white px-3 py-2 md:hidden" aria-label="Main">
      {NAV.map(({ href, label }) => (
        <Link
          key={href}
          href={href}
          className={cn(
            "whitespace-nowrap rounded-md px-3 py-1.5 text-xs",
            pathname.startsWith(href) ? "bg-slate-900 text-white" : "text-slate-600",
          )}
        >
          {label}
        </Link>
      ))}
    </nav>
  );
}
