import { Suspense } from "react";

import { Navbar } from "@/components/layout/Navbar";
import { MobileNav, Sidebar } from "@/components/layout/Sidebar";

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-screen">
      {/* Navigation reads the current path at request time; stream it in after the static shell. */}
      <Suspense fallback={<aside className="hidden w-56 shrink-0 border-r border-slate-200 bg-white md:block" />}>
        <Sidebar />
      </Suspense>
      <div className="flex min-w-0 flex-1 flex-col">
        <Navbar />
        <Suspense fallback={null}>
          <MobileNav />
        </Suspense>
        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 md:px-8">{children}</main>
      </div>
    </div>
  );
}
