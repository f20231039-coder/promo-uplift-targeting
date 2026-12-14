import type { Metadata } from "next";
import { JetBrains_Mono, Onest, Schibsted_Grotesk } from "next/font/google";
import "./globals.css";

const display = Schibsted_Grotesk({ variable: "--font-display", subsets: ["latin"], weight: ["600", "700", "800"] });
const body = Onest({ variable: "--font-body", subsets: ["latin"], weight: ["400", "500", "600"] });
const mono = JetBrains_Mono({ variable: "--font-code", subsets: ["latin"], weight: ["400", "500"] });

export const metadata: Metadata = {
  title: "Who Needs the Nudge? · Uplift targeting on a real SMS experiment",
  description:
    "A randomized SMS experiment with 200,039 grocery customers: measured lift, uplift models, a costed targeting decision and a guarded Text-to-SQL agent (local demo).",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${display.variable} ${body.variable} ${mono.variable}`}>
      <body>{children}</body>
    </html>
  );
}
