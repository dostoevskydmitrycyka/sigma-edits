import type { Metadata } from "next";
import { Anton, Inter, JetBrains_Mono } from "next/font/google";
import "./globals.css";

const anton = Anton({ weight: "400", subsets: ["latin"], variable: "--font-anton" });
const inter = Inter({ subsets: ["latin"], variable: "--font-inter" });
const jetbrains = JetBrains_Mono({ subsets: ["latin"], variable: "--font-jetbrains" });

export const metadata: Metadata = {
  title: "SIGMA EDITS — Cloud Aura Studio",
  description: "100% cloud sigma & aura edit pipeline powered by GitHub Actions, Whisper, FFmpeg, and Vercel.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${anton.variable} ${inter.variable} ${jetbrains.variable}`}>
      <body className="font-sans antialiased selection:bg-sky-500/30 selection:text-sky-200">{children}</body>
    </html>
  );
}
