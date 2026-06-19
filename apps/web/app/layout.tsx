import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Chartable Newsroom",
  description: "Human-in-the-loop agentic workflow for data journalism",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="zh-TW">
      <body className="bg-slate-50 text-slate-900 antialiased">
        <nav className="h-12 bg-slate-900 flex items-center px-6 gap-8 text-sm">
          <span className="font-mono font-bold text-white tracking-wider">
            <em className="not-italic text-red-400">CHARTABLE</em> NEWSROOM
          </span>
          <a href="/dashboard" className="text-slate-400 hover:text-white transition-colors">Dashboard</a>
          <a href="/story-cards" className="text-slate-400 hover:text-white transition-colors">Stories</a>
          <a href="/intake" className="text-slate-400 hover:text-white transition-colors">Intake</a>
        </nav>
        <main className="max-w-7xl mx-auto px-6 py-8">{children}</main>
      </body>
    </html>
  );
}
