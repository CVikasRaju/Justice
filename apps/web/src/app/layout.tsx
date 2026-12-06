import type { Metadata, Viewport } from "next";
import { headers } from "next/headers";
import Script from "next/script";
import type { ReactNode } from "react";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "NyayaSetu AI — Verified Indian Legal Information",
    template: "%s · NyayaSetu AI",
  },
  description:
    "Plain-language Indian legal information, drafting assistance and compliance tooling for citizens, advocates and investigating officers.",
  applicationName: "NyayaSetu AI",
  robots: {
    index: true,
    follow: true,
  },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#0f172a",
};

export default async function RootLayout({
  children,
}: Readonly<{ children: ReactNode }>) {
  const nonce = (await headers()).get("x-nonce") ?? undefined;

  return (
    <html lang="en-IN">
      <body>
        {children}
        <Script
          id="razorpay-checkout-js"
          src="https://checkout.razorpay.com/v1/checkout.js"
          strategy="lazyOnload"
          nonce={nonce}
        />
      </body>
    </html>
  );
}
