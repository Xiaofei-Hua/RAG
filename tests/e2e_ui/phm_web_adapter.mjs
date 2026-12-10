import assert from "node:assert/strict"
import { createHash } from "node:crypto"
import { readFile, writeFile } from "node:fs/promises"
import { createServer } from "node:http"
import { createRequire } from "node:module"
import { resolve } from "node:path"
import { execFileSync } from "node:child_process"
import { pathToFileURL } from "node:url"

const bundle = resolve(process.argv[2])
const manifest = JSON.parse(await readFile(resolve(bundle, "manifest.json"), "utf8"))
const frontend = manifest.frontend_dir
const require = createRequire(resolve(frontend, "package.json"))
const { createServer: createViteServer } = await import(pathToFileURL(require.resolve("vite")).href)
const playwright = await import(pathToFileURL(require.resolve("playwright")).href)
const { chromium } = playwright.default || playwright
const hash = data => createHash("sha256").update(data).digest("hex")
const tracked = execFileSync("git", ["-C", frontend, "ls-files", "-z"]).toString().split("\0").filter(Boolean)
async function snapshot() {
  return Object.fromEntries(await Promise.all(tracked.map(async p => [p, hash(await readFile(resolve(frontend, p)))])))
}
const before = await snapshot()
const servers = []
const listen = server => new Promise((ok, fail) => {
  server.once("error", fail)
  server.listen(0, "127.0.0.1", () => ok(server.address().port))
})
const records = []
let vite, browser
try {
  for (const [owner, key] of [["rag", "RAG"], ["entity", "ENTITY"], ["core", "PHM"], ["opencode", "OPENCODE"]]) {
    const server = createServer(async (req, res) => {
      let body = ""
      for await (const chunk of req) body += chunk
      if (req.url === "/event") {
        res.writeHead(200, {"content-type": "text/event-stream"})
        res.end('data: {"type":"connected"}\n\n')
        return
      }
      res.writeHead(200, {"content-type": "application/json"})
      res.end(JSON.stringify({owner, path: req.url, method: req.method, body}))
    })
    servers.push(server)
    process.env[`VITE_${key}_PROXY_TARGET`] = `http://127.0.0.1:${await listen(server)}`
  }
  process.chdir(frontend)
  vite = await createViteServer({
    root: frontend, configFile: resolve(bundle, "web.vite.config.mts"),
    server: {middlewareMode: true},
  })
  const server = createServer(vite.middlewares)
  servers.push(server)
  const port = await listen(server)
  browser = await chromium.launch({headless: true})
  const page = await browser.newPage()
  await page.goto(`http://127.0.0.1:${port}/phm/`, {waitUntil: "domcontentloaded"})
  const cases = [
    ["/api/documents?page=1", "rag", "/api/documents?page=1"],
    ["/api/documents-old", "core", "/api/documents-old"],
    ["/api/retrieval", "rag", "/api/retrieval"],
    ["/api/analysis/pipelines?aircraft_id=fixture", "entity", "/api/analysis/pipelines?aircraft_id=fixture"],
    ["/api/analysis/infer", "core", "/api/analysis/infer"],
    ["/api/tasks/train", "entity", "/api/tasks/train"],
    ["/api/unified/aircraft/query", "core", "/api/unified/aircraft/query"],
    ["/instance/fixture/state/1", "core", "/fixture/state/1"],
    ["/opencode/global/health", "opencode", "/global/health"],
    ["/document/retrieval?x=1", "rag", "/api/retrieval?x=1"],
    ["/task/tasks", "entity", "/api/tasks"],
  ]
  for (const [url, owner, path] of cases) {
    const actual = await page.evaluate(async url => (await fetch(url)).json(), url)
    assert.equal(actual.owner, owner)
    assert.equal(actual.path, path)
    records.push({url, actual})
  }
  const post = await page.evaluate(async () => (await fetch("/api/retrieval", {
    method: "POST", headers: {"content-type": "application/json"}, body: '{"query":"fixture"}',
  })).json())
  assert.equal(post.method, "POST")
  assert.equal(post.body, '{"query":"fixture"}')
  const stream = await page.evaluate(async () => (await fetch("/opencode/event")).text())
  assert.match(stream, /"type":"connected"/)
  await browser.close()
  browser = undefined
  await vite.close()
  vite = undefined
  assert.deepEqual(await snapshot(), before)
  await writeFile(resolve(bundle, "web-adapter-browser-proof.json"), JSON.stringify({
    cases: records, post, sse: stream, tracked_source_hashes_unchanged: true,
    tracked_files: tracked.length, frontend_sha: execFileSync("git", ["-C", frontend, "rev-parse", "HEAD"]).toString().trim(),
  }, null, 2))
  console.log(`PASS: ${cases.length} browser routes, POST, SSE; ${tracked.length} upstream tracked files unchanged`)
} finally {
  await browser?.close()
  await vite?.close()
  for (const server of servers.reverse()) {
    server.closeAllConnections()
    await new Promise(ok => server.close(ok))
  }
}
