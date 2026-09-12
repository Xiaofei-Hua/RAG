"""Generate an external Vite adapter without editing the upstream Web project."""

from __future__ import annotations

import json
from pathlib import Path


def render_web_adapter(bundle: Path, frontend: str) -> Path:
    source = r"""import upstream from UPSTREAM
import { createRequire } from "node:module"
import { pathToFileURL } from "node:url"
import { resolve } from "node:path"

const bundle = BUNDLE
const require = createRequire(PACKAGE)
const load = (id) => import(pathToFileURL(require.resolve(id)).href)

export default async (env) => {
  const original = await (typeof upstream === "function" ? upstream(env) : upstream)
  const [{default: AutoImport}, {default: Components}, {ElementPlusResolver}] = await Promise.all([
    load("unplugin-auto-import/vite"), load("unplugin-vue-components/vite"),
    load("unplugin-vue-components/resolvers"),
  ])
  const plugins = (await Promise.all((original.plugins || []).flat(Infinity))).filter(
    p => p && !["unplugin-auto-import", "unplugin-vue-components"].includes(p.name)
  )
  plugins.push(AutoImport({resolvers:[ElementPlusResolver()], dts:resolve(bundle,"auto-imports.d.ts")}))
  plugins.push(Components({resolvers:[ElementPlusResolver()], dts:resolve(bundle,"components.d.ts")}))
  const rag = process.env.VITE_RAG_PROXY_TARGET || "http://127.0.0.1:8000"
  const entity = process.env.VITE_ENTITY_PROXY_TARGET || "http://127.0.0.1:8002"
  const core = process.env.VITE_PHM_PROXY_TARGET || "http://127.0.0.1:8001"
  const opencode = process.env.VITE_OPENCODE_PROXY_TARGET || "http://127.0.0.1:4096"
  const proxy = (target, rewrite) => ({target, changeOrigin:true, ...(rewrite ? {rewrite} : {})})
  return {
    ...original, plugins, cacheDir:resolve(bundle,"vite-cache"),
    build:{...original.build, outDir:resolve(bundle,"web-dist"), emptyOutDir:true},
    server:{...original.server, host:"127.0.0.1", strictPort:true, proxy:{
      "^/api/(chat|documents|sessions|admin|feedback|retrieval)(?=/|[?]|$)": proxy(rag),
      "^/api/(tasks|display|analysis/(pipelines|models|results|alarms))(?=/|[?]|$)": proxy(entity),
      "^/document(?=/|[?]|$)": proxy(rag, p => p.replace(/^\/document(?=\/|[?]|$)/,"/api")),
      "^/task(?=/|[?]|$)": proxy(entity, p => p.replace(/^\/task(?=\/|[?]|$)/,"/api")),
      "^/opencode(?=/|[?]|$)": {...proxy(opencode,p => p.replace(/^\/opencode(?=\/|[?]|$)/,"")),ws:true},
      "^/instance(?=/|[?]|$)": proxy(core,p => p.replace(/^\/instance(?=\/|[?]|$)/,"")),
      "^/api(?=/|[?]|$)": proxy(core),
    }},
  }
}
"""
    source = (
        source.replace("UPSTREAM", json.dumps(str(Path(frontend) / "vite.config.ts")))
        .replace("BUNDLE", json.dumps(str(bundle)))
        .replace("PACKAGE", json.dumps(str(Path(frontend) / "package.json")))
    )
    path = bundle / "web.vite.config.mts"
    path.write_text(source, encoding="utf-8")
    path.chmod(0o600)
    return path
