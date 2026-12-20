import fs from 'node:fs'
import path from 'node:path'
import http from 'node:http'
import { spawn, execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const ROOT_DIR = path.resolve(__dirname, '..')
const DIST_DIR = path.join(ROOT_DIR, 'dist')
const OUTPUT_PDF = path.join(ROOT_DIR, 'DayLapu_Pitch.pdf')
const TOTAL_SLIDES = 10

// Exact 16:9 Slidev canvas dimensions (980 x 551.25 px at 96 DPI)
const CANVAS_WIDTH_PX = 980
const CANVAS_HEIGHT_PX = 551.25
const PAPER_WIDTH_IN = CANVAS_WIDTH_PX / 96
const PAPER_HEIGHT_IN = CANVAS_HEIGHT_PX / 96

const CHROME_PATH = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const CDP_TIMEOUT_MS = 25000

const MIME_TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.mjs': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.webp': 'image/webp',
  '.woff2': 'font/woff2',
  '.woff': 'font/woff',
  '.otf': 'font/otf',
  '.ttf': 'font/ttf',
  '.json': 'application/json; charset=utf-8',
}

function startStaticServer(distDir) {
  return new Promise((resolve, reject) => {
    const server = http.createServer((req, res) => {
      const reqUrl = new URL(req.url || '/', 'http://127.0.0.1')
      let pathname = decodeURIComponent(reqUrl.pathname)
      if (pathname === '/') pathname = '/index.html'

      let filePath = path.join(distDir, pathname)
      if (!filePath.startsWith(distDir)) {
        res.writeHead(403)
        res.end('Forbidden')
        return
      }

      if (!fs.existsSync(filePath) || fs.statSync(filePath).isDirectory()) {
        filePath = path.join(distDir, 'index.html')
      }

      const ext = path.extname(filePath).toLowerCase()
      res.writeHead(200, {
        'Content-Type': MIME_TYPES[ext] || 'application/octet-stream',
        'Cache-Control': 'no-cache',
      })
      fs.createReadStream(filePath).pipe(res)
    })

    server.on('error', reject)
    server.listen(0, '127.0.0.1', () => {
      const addr = server.address()
      resolve({ server, port: addr.port })
    })
  })
}

async function launchChrome(cdpPort) {
  const userDataDir = fs.mkdtempSync(path.join('/tmp', 'daylapu-pdf-chrome-'))
  const proc = spawn(
    CHROME_PATH,
    [
      '--headless=new',
      `--remote-debugging-port=${cdpPort}`,
      `--user-data-dir=${userDataDir}`,
      '--no-first-run',
      '--no-default-browser-check',
      '--disable-background-timer-throttling',
      '--disable-backgrounding-occluded-windows',
      '--disable-renderer-backgrounding',
      `--window-size=${CANVAS_WIDTH_PX},${Math.ceil(CANVAS_HEIGHT_PX)}`,
    ],
    { stdio: ['ignore', 'pipe', 'pipe'] },
  )

  const deadline = Date.now() + 15000
  while (Date.now() < deadline) {
    try {
      const resp = await fetch(`http://127.0.0.1:${cdpPort}/json/version`)
      if (resp.ok) {
        return { proc, userDataDir }
      }
    } catch {
      // wait for Chrome CDP
    }
    await new Promise((r) => setTimeout(r, 150))
  }
  proc.kill('SIGKILL')
  throw new Error('Timed out waiting for Chrome DevTools Protocol')
}

class CDPClient {
  constructor(wsUrl) {
    this.ws = new WebSocket(wsUrl)
    this.nextId = 1
    this.pending = new Map()
  }

  async connect() {
    await new Promise((resolve, reject) => {
      this.ws.addEventListener('open', resolve, { once: true })
      this.ws.addEventListener('error', reject, { once: true })
    })
    this.ws.addEventListener('message', (event) => {
      const msg = JSON.parse(String(event.data))
      if (msg.id && this.pending.has(msg.id)) {
        const { resolve, reject, timer } = this.pending.get(msg.id)
        clearTimeout(timer)
        this.pending.delete(msg.id)
        if (msg.error) reject(new Error(msg.error.message || JSON.stringify(msg.error)))
        else resolve(msg.result)
      }
    })
  }

  send(method, params = {}, timeoutMs = CDP_TIMEOUT_MS) {
    const id = this.nextId++
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        this.pending.delete(id)
        reject(new Error(`CDP call timed out after ${timeoutMs}ms: ${method}`))
      }, timeoutMs)
      this.pending.set(id, { resolve, reject, timer })
      this.ws.send(JSON.stringify({ id, method, params }))
    })
  }

  close() {
    for (const [, { reject, timer }] of this.pending) {
      clearTimeout(timer)
      reject(new Error('CDP client closed'))
    }
    this.pending.clear()
    this.ws.close()
  }
}

async function main() {
  if (!fs.existsSync(path.join(DIST_DIR, 'index.html'))) {
    console.log('dist/ not found, running slidev build...')
    execFileSync('npx', ['slidev', 'build'], { cwd: ROOT_DIR, stdio: 'inherit' })
  }

  const tempDir = fs.mkdtempSync(path.join('/tmp', 'daylapu-pdf-pages-'))
  const { server, port } = await startStaticServer(DIST_DIR)
  const cdpPort = 9222 + Math.floor(Math.random() * 500)
  let chrome = null
  let client = null

  try {
    chrome = await launchChrome(cdpPort)
    const targets = await (await fetch(`http://127.0.0.1:${cdpPort}/json/list`)).json()
    const pageTarget = targets.find((t) => t.type === 'page') || targets[0]
    client = new CDPClient(pageTarget.webSocketDebuggerUrl)
    await client.connect()

    await client.send('Page.enable')
    await client.send('Runtime.enable')
    await client.send('Emulation.setDeviceMetricsOverride', {
      width: CANVAS_WIDTH_PX,
      height: Math.ceil(CANVAS_HEIGHT_PX),
      deviceScaleFactor: 2,
      mobile: false,
    })

    const pagePdfs = []

    for (let slide = 1; slide <= TOTAL_SLIDES; slide++) {
      await client.send('Emulation.setEmulatedMedia', { media: '' })
      const url = `http://127.0.0.1:${port}/${slide}?clicks=99`
      await client.send('Page.navigate', { url })
      await new Promise((r) => setTimeout(r, 200))

      // Wait for slide container, fonts, images, and animations to settle (no rAF)
      await client.send('Runtime.evaluate', {
        awaitPromise: true,
        expression: `(async () => {
          const wait = (ms) => new Promise((r) => setTimeout(r, ms));
          for (let i = 0; i < 60; i++) {
            if (document.querySelector('.slidev-page')) break;
            await wait(50);
          }
          if (document.fonts && document.fonts.ready) {
            await document.fonts.ready;
          }
          const imgs = Array.from(document.querySelectorAll('img'));
          await Promise.all(imgs.map((img) => {
            if (img.complete) return img.decode().catch(() => {});
            return new Promise((res) => {
              img.addEventListener('load', () => img.decode().catch(() => {}).finally(res), { once: true });
              img.addEventListener('error', res, { once: true });
            });
          }));
          await wait(1200);
        })()`,
      })

      if (slide === 1) {
        const loaded = await client.send('Runtime.evaluate', {
          returnByValue: true,
          expression: `Array.from(document.fonts).filter(f => f.status === 'loaded').map(f => f.family + ':' + f.weight)`,
        })
        console.log('Loaded fonts:', [...new Set(loaded.result.value || [])].join(', '))
      }

      // Switch to print media BEFORE resize so rough-notation / usePos re-measure under @media print (no rAF)
      await client.send('Emulation.setEmulatedMedia', { media: 'print' })
      await client.send('Runtime.evaluate', {
        awaitPromise: true,
        expression: `new Promise((r) => { window.dispatchEvent(new Event('resize')); setTimeout(r, 250); })`,
      })

      const pdfResult = await client.send('Page.printToPDF', {
        landscape: false,
        displayHeaderFooter: false,
        printBackground: true,
        scale: 1,
        paperWidth: PAPER_WIDTH_IN,
        paperHeight: PAPER_HEIGHT_IN,
        marginTop: 0,
        marginBottom: 0,
        marginLeft: 0,
        marginRight: 0,
        preferCSSPageSize: false,
      })

      const pagePath = path.join(tempDir, `slide-${String(slide).padStart(2, '0')}.pdf`)
      fs.writeFileSync(pagePath, Buffer.from(pdfResult.data, 'base64'))
      pagePdfs.push(pagePath)
      console.log(`Captured slide ${slide}/${TOTAL_SLIDES}`)
    }

    const mergeScript = `
import sys, pymupdf
out = pymupdf.open()
for p in sys.argv[2:]:
    with pymupdf.open(p) as src:
        out.insert_pdf(src, from_page=0, to_page=0)
out.save(sys.argv[1], garbage=4, deflate=True)
print(f"Merged {len(out)} pages -> {sys.argv[1]}")
`
    execFileSync('python3', ['-c', mergeScript, OUTPUT_PDF, ...pagePdfs], { stdio: 'inherit' })
  } finally {
    if (client) client.close()
    if (chrome) {
      chrome.proc.kill('SIGKILL')
      fs.rmSync(chrome.userDataDir, { recursive: true, force: true })
    }
    fs.rmSync(tempDir, { recursive: true, force: true })
    server.close()
  }
}

main().catch((err) => {
  console.error(err)
  process.exit(1)
})
