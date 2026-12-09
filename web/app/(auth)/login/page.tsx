import type { Metadata } from "next";
import { Suspense } from "react";

import { Card } from "@/components/ui/card";
import { LoginForm } from "@/features/auth/components/LoginForm";

export const metadata: Metadata = { title: "Sign in" };

export default function LoginPage() {
  return (
    <Card className="w-full max-w-sm p-8">
      <div className="mb-6 flex items-center gap-2">
        <div className="grid size-8 place-items-center rounded-md bg-slate-900 text-xs font-bold text-white">CG</div>
        <div>
          <h1 className="text-base font-semibold text-slate-900">CareGuide DocAI</h1>
          <p className="text-xs text-slate-500">Sign in to process documents</p>
        </div>
      </div>
      <Suspense>
        <LoginForm />
      </Suspense>
    </Card>
  );
}
