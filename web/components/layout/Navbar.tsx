"use client";

import { LogOut, UserRound } from "lucide-react";

import { logout } from "@/features/auth/actions/logout";
import { useSession } from "@/features/auth/hooks/useSession";

export function Navbar() {
  const { data: user } = useSession();
  return (
    <header className="flex h-14 shrink-0 items-center justify-end gap-4 border-b border-slate-200 bg-white px-6">
      <span className="flex items-center gap-1.5 text-sm text-slate-600">
        <UserRound className="size-4" aria-hidden />
        {user?.username ?? "…"}
      </span>
      <form action={logout}>
        <button className="flex items-center gap-1.5 text-sm text-slate-500 hover:text-slate-900" type="submit">
          <LogOut className="size-4" aria-hidden />
          Sign out
        </button>
      </form>
    </header>
  );
}
