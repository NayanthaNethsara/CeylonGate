import type { Metadata, Viewport } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "Cinnamon Life Concierge",
  description: "External partner concierge integrated with CeylonGate DPI",
};

export const viewport: Viewport = {
  colorScheme: "light dark",
};

const COLOR_SCHEME_INIT_SCRIPT =
  'try{var m=document.querySelector(\'meta[name="color-scheme"]\');var v=localStorage.getItem("color-scheme");if(m&&(v==="light"||v==="dark"))m.content=v;}catch(e){}';

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}>
      <body className="min-h-full flex flex-col bg-background text-foreground">
        <script dangerouslySetInnerHTML={{ __html: COLOR_SCHEME_INIT_SCRIPT }} />
        {children}
      </body>
    </html>
  );
}
