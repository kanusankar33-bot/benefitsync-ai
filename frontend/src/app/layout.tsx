import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import { AuthProvider } from "@/lib/auth-context";

const inter = Inter({ subsets: ["latin"] });

export const metadata: Metadata = {
  title: "BenefitSync AI — Catch Benefits Data Errors Before They Become Expensive Problems",
  description:
    "AI-powered employee benefits data validation and reconciliation SaaS for independent benefits agencies, brokers, and TPAs.",
  keywords: [
    "employee benefits data validation",
    "benefits reconciliation",
    "census validation",
    "insurance broker software",
    "TPA data reconciliation",
  ],
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className={`${inter.className} antialiased bg-white text-slate-900`}>
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
