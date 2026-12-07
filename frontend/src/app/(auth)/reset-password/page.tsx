"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { CheckCircle2, LinkIcon } from "lucide-react";
import { Button, buttonClass } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/input";
import { PageLoader } from "@/components/ui/spinner";
import { InlineError } from "@/components/ui/states";
import { api, errorMessage } from "@/lib/api";

type State =
  | { kind: "checking" }
  | { kind: "invalid"; message: string }
  | { kind: "ready"; email: string }
  | { kind: "done" };

export default function ResetPasswordPage() {
  return (
    <Suspense fallback={<PageLoader label="Checking your reset link…" />}>
      <ResetPassword />
    </Suspense>
  );
}

function ResetPassword() {
  const params = useSearchParams();
  // read once: the token is removed from the address bar right after
  const [token] = useState(() => params.get("token") ?? "");
  const [state, setState] = useState<State>(() =>
    token
      ? { kind: "checking" }
      : {
          kind: "invalid",
          message:
            "This page needs the reset link you were given. Open the full link again.",
        },
  );
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!token) return;
    // keep the token out of the browser history and any shared screenshots of the address bar
    window.history.replaceState(null, "", "/reset-password");
    api
      .get<{ email: string }>(
        `/api/auth/reset-password/${encodeURIComponent(token)}`,
      )
      .then((r) => setState({ kind: "ready", email: r.email }))
      .catch((e) => setState({ kind: "invalid", message: errorMessage(e) }));
  }, [token]);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (password.length < 8) return setError("Use at least 8 characters.");
    if (password !== confirm) return setError("The two passwords don't match.");
    setBusy(true);
    setError(null);
    try {
      await api.post("/api/auth/reset-password", {
        token,
        new_password: password,
      });
      setState({ kind: "done" });
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  };

  if (state.kind === "checking")
    return <PageLoader label="Checking your reset link…" />;

  if (state.kind === "invalid")
    return (
      <div className="animate-pop-in">
        <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-rose-50 text-rose-600">
          <LinkIcon className="h-6 w-6" />
        </div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
          This link can&apos;t be used
        </h1>
        <p className="mt-2 text-sm text-slate-600">{state.message}</p>
        <p className="mt-2 text-sm text-slate-600">
          Reset links work once and expire after a while.
        </p>
        <Link
          href="/forgot-password"
          className={buttonClass("primary", "lg") + " mt-8 w-full"}
        >
          Get a new link
        </Link>
      </div>
    );

  if (state.kind === "done")
    return (
      <div className="animate-pop-in">
        <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-600">
          <CheckCircle2 className="h-6 w-6" />
        </div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
          Password changed
        </h1>
        <p className="mt-2 text-sm text-slate-600">
          You can now sign in with your new password. For your safety, any other
          devices signed in to this account have been signed out.
        </p>
        <Link
          href="/login"
          className={buttonClass("primary", "lg") + " mt-8 w-full"}
        >
          Sign in
        </Link>
      </div>
    );

  return (
    <div className="animate-pop-in">
      <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
        Choose a new password
      </h1>
      <p className="mt-1 text-sm text-slate-500">
        For <strong className="text-slate-700">{state.email}</strong>
      </p>
      <form onSubmit={submit} className="mt-8 space-y-4">
        <Field
          label="New password"
          htmlFor="password"
          hint="At least 8 characters."
        >
          <Input
            id="password"
            type="password"
            autoComplete="new-password"
            required
            minLength={8}
            autoFocus
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </Field>
        <Field label="Confirm new password" htmlFor="confirm">
          <Input
            id="confirm"
            type="password"
            autoComplete="new-password"
            required
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
          />
        </Field>
        <InlineError>{error}</InlineError>
        <Button type="submit" loading={busy} className="w-full" size="lg">
          Set new password
        </Button>
      </form>
    </div>
  );
}
