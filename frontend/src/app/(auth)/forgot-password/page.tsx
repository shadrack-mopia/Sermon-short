"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { ArrowLeft, MailCheck, ShieldQuestion } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/input";
import { InlineError } from "@/components/ui/states";
import { api, errorMessage } from "@/lib/api";

export default function ForgotPasswordPage() {
  return (
    <Suspense fallback={null}>
      <ForgotPassword />
    </Suspense>
  );
}

function ForgotPassword() {
  const params = useSearchParams();
  // pre-filled from the login page's email box
  const [email, setEmail] = useState(() => params.get("email") ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<{ emailConfigured: boolean } | null>(null);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const r = await api.post<{ ok: boolean; email_configured: boolean }>(
        "/api/auth/forgot-password",
        { email: email.trim() },
      );
      setDone({ emailConfigured: r.email_configured });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  if (done)
    return (
      <div className="animate-pop-in">
        <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600">
          {done.emailConfigured ? (
            <MailCheck className="h-6 w-6" />
          ) : (
            <ShieldQuestion className="h-6 w-6" />
          )}
        </div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
          {done.emailConfigured
            ? "Check your email"
            : "Your admin has been told"}
        </h1>
        {done.emailConfigured ? (
          <p className="mt-2 text-sm leading-relaxed text-slate-600">
            If an account exists for <strong>{email.trim()}</strong>, we&apos;ve
            sent it a link to choose a new password. The link works once and
            expires soon. Check your spam folder if it doesn&apos;t arrive.
          </p>
        ) : (
          <div className="mt-2 space-y-3 text-sm leading-relaxed text-slate-600">
            <p>
              If an account exists for <strong>{email.trim()}</strong>, your
              church&apos;s owner and admins have been notified in Sermon
              Shorts.
            </p>
            <p>
              Ask one of them to open <strong>Team</strong>, choose{" "}
              <strong>Reset password</strong> next to your name, and send you
              the link. You&apos;ll use it to set a new password.
            </p>
            <div className="rounded-xl bg-slate-50 p-3 text-xs text-slate-600 ring-1 ring-slate-200">
              <strong className="text-slate-800">Are you the owner?</strong> On
              the computer that runs Sermon Shorts, open a terminal in the app
              folder and run:
              <code className="mt-1.5 block rounded-md bg-white px-2 py-1.5 font-mono text-[11px] break-all text-slate-800 ring-1 ring-slate-200">
                powershell -ExecutionPolicy Bypass -File
                scripts\reset-password.ps1 -Email{" "}
                {email.trim() || "you@example.com"}
              </code>
              It prints a reset link for you.
            </div>
          </div>
        )}
        <Link
          href="/login"
          className="mt-8 inline-flex items-center gap-1 text-sm font-medium text-indigo-600 hover:text-indigo-800"
        >
          <ArrowLeft className="h-4 w-4" /> Back to sign in
        </Link>
      </div>
    );

  return (
    <div className="animate-pop-in">
      <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
        Forgot your password?
      </h1>
      <p className="mt-1 text-sm text-slate-500">
        Enter the email you sign in with and we&apos;ll help you choose a new
        one.
      </p>
      <form onSubmit={submit} className="mt-8 space-y-4">
        <Field label="Email" htmlFor="email">
          <Input
            id="email"
            type="email"
            autoComplete="email"
            required
            autoFocus
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </Field>
        <InlineError>{error}</InlineError>
        <Button type="submit" loading={busy} className="w-full" size="lg">
          Continue
        </Button>
      </form>
      <p className="mt-6 text-center text-sm text-slate-500">
        Remembered it?{" "}
        <Link
          href="/login"
          className="font-medium text-indigo-600 hover:text-indigo-800"
        >
          Sign in
        </Link>
      </p>
    </div>
  );
}
