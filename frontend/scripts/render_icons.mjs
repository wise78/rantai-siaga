// Render the SVG app icon to PNG sizes for the PWA manifest (uses Playwright's Chromium).
import { chromium } from '@playwright/test'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

const pub = (name) => fileURLToPath(new URL(`../public/${name}`, import.meta.url))
const svg = readFileSync(pub('icon.svg'), 'utf8')
const browser = await chromium.launch()
for (const size of [192, 512]) {
  const page = await browser.newPage({ viewport: { width: size, height: size } })
  await page.setContent(`<html><body style="margin:0">${svg.replace('<svg ', `<svg width="${size}" height="${size}" `)}</body></html>`)
  await page.screenshot({ path: pub(`icon-${size}.png`), omitBackground: true })
  console.log('wrote', pub(`icon-${size}.png`))
}
await browser.close()
