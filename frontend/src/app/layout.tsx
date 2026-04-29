import type { Metadata } from 'next'
import './globals.css'

export const metadata: Metadata = {
  title: 'RoomDesignAI',
  description: 'AI-powered interior design assistant',
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="h-full">
      <body className="h-full">{children}</body>
    </html>
  )
}
