"use client";
import { FileAudio, LayoutDashboard, ListChecks, LogOut, Moon, Settings, Sun, Upload } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import * as React from "react";
import { Toaster } from "sonner";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";

const NAV = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard },
  { href: "/upload", label: "Upload recording", icon: Upload },
  { href: "/meetings", label: "Meetings", icon: ListChecks },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const [dark, setDark] = React.useState(false);
  const [authRequired, setAuthRequired] = React.useState(false);

  React.useEffect(() => {
    const d = localStorage.getItem("theme") === "dark";
    setDark(d); document.documentElement.classList.toggle("dark", d);
    if (path !== "/login") api<{ auth_required: boolean }>("/auth/me").then((r) => setAuthRequired(r.auth_required)).catch(() => {});
  }, [path]);

  const toggle = () => {
    const d = !dark; setDark(d);
    localStorage.setItem("theme", d ? "dark" : "light");
    document.documentElement.classList.toggle("dark", d);
  };

  if (path === "/login") return <>{children}<Toaster richColors /></>;

  return (
    <div className="min-h-dvh md:grid md:grid-cols-[15rem_1fr]">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-surface focus:p-3">Skip to content</a>
      <aside className="flex items-center gap-3 bg-rail px-4 py-3 text-rail-ink md:sticky md:top-0 md:h-dvh md:flex-col md:items-stretch md:px-4 md:py-6">
        <Link href="/" className="flex items-center gap-2 font-semibold tracking-tight md:mb-6 md:px-2">
          <FileAudio className="size-6 text-marker" aria-hidden /> <span className="text-lg">MeetingScribe</span>
        </Link>
        <nav aria-label="Primary" className="flex flex-1 gap-1 overflow-x-auto md:flex-col">
          {NAV.map(({ href, label, icon: Icon }) => {
            const active = href === "/" ? path === "/" : path.startsWith(href);
            return (
              <Link key={href} href={href} aria-current={active ? "page" : undefined}
                className={cn("flex items-center gap-2.5 rounded-md px-3 py-2 text-sm whitespace-nowrap transition-colors",
                  active ? "bg-white/10 text-white" : "hover:bg-white/5")}>
                <Icon className="size-4" aria-hidden />{label}
              </Link>
            );
          })}
        </nav>
        <div className="flex gap-1 md:flex-col">
          <button onClick={toggle} aria-label={dark ? "Switch to light mode" : "Switch to dark mode"}
            className="flex cursor-pointer items-center gap-2.5 rounded-md px-3 py-2 text-sm hover:bg-white/5">
            {dark ? <Sun className="size-4" /> : <Moon className="size-4" />}<span className="hidden md:inline">{dark ? "Light mode" : "Dark mode"}</span>
          </button>
          {authRequired && (
            <button onClick={async () => { await api("/auth/logout", { method: "POST" }); window.location.href = "/login"; }}
              className="flex cursor-pointer items-center gap-2.5 rounded-md px-3 py-2 text-sm hover:bg-white/5">
              <LogOut className="size-4" /><span className="hidden md:inline">Sign out</span>
            </button>
          )}
        </div>
      </aside>
      <main id="main" className="mx-auto w-full max-w-6xl px-4 py-8 md:px-10">{children}</main>
      <Toaster richColors position="bottom-right" />
    </div>
  );
}

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: string; actions?: React.ReactNode }) {
  return (
    <header className="mb-8 flex flex-wrap items-end justify-between gap-4">
      <div><h1 className="text-3xl font-semibold tracking-tight">{title}</h1>{subtitle && <p className="mt-1 text-soft">{subtitle}</p>}</div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </header>
  );
}
