import type { Metadata } from 'next';
import { Inter } from 'next/font/google';
import './globals.css';
import { Providers } from './providers';

const inter = Inter({
  subsets: ['latin'],
  weight: ['300', '400', '500', '600', '700', '800'],
  display: 'swap',
});

export const metadata: Metadata = {
  title: 'PHENOVISTA — AI-Powered Plant Breeding Analysis',
  description:
    'Advanced AI-powered analysis platform for plant breeding field trials, genomics, and mating designs. Unlock the full potential of your breeding data.',
  keywords: ['plant breeding', 'genomics', 'field trials', 'ANOVA', 'GxE', 'AI analysis'],
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className={inter.className}>
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
