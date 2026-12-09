"use client";

import React, { useEffect, useState } from "react";
import { api, setCsrfToken } from "@/lib/api";
import type { AuthSession } from "@/types/resq";
import { LoginPanel } from "@/components/LoginPanel";
import { OperationsWorkspace } from "@/components/OperationsWorkspace";

export default function HomePage() {
  const [session, setSession] = useState<AuthSession | null>(null);
  const [checking, setChecking] = useState(true);

  useEffect(() => {
    let active = true;
    api
      .me()
      .then((s) => {
        if (active) setSession(s);
      })
      .catch(() => {
        if (active) setSession(null);
      })
      .finally(() => {
        if (active) setChecking(false);
      });
    return () => {
      active = false;
    };
  }, []);

  if (checking) {
    return (
      <div className="min-h-screen bg-slate-950 flex items-center justify-center text-sm text-slate-400">
        Verifying command session...
      </div>
    );
  }

  if (!session) {
    return <LoginPanel onAuthenticated={(s) => setSession(s)} />;
  }

  return (
    <OperationsWorkspace
      key={`${session.user.id}:${session.user.username}`}
      session={session}
      onLogout={() => {
        setCsrfToken(null);
        setSession(null);
      }}
    />
  );
}
