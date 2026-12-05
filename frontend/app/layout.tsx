import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Yubi VoiceGuard",
  description: "Autonomous voice-agent safety audit console"
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
