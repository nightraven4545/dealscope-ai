import type { BrowserContextOptions, LaunchOptions } from 'playwright-core'

// Shared by the Node test runner and the installed Playwright Chromium driver.
export const launchOptions: LaunchOptions = process.env.CHROME_BIN
  ? { executablePath: process.env.CHROME_BIN } : { channel: 'chrome' }
export const contextOptions: BrowserContextOptions = {
  viewport: { width: 1366, height: 768 }, locale: 'en-US', timezoneId: 'UTC',
  permissions: ['clipboard-read', 'clipboard-write'],
}
