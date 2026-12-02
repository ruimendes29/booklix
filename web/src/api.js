import { reactive, ref } from 'vue'

// Estado da VPN partilhado: o polling e qualquer resposta 503 atualizam-no.
export const vpn = reactive({ ok: null, interface: null, error: null })
// Sessão da Z-Library; `prompt` abre o diálogo de login quando o servidor responde 401.
// Sobe quando algo de que a página inicial depende muda (downloads, livros apagados, chave do Gemini).
export const homeVersion = ref(0)
export const session = reactive({ loggedIn: null, downloadsToday: null, downloadsLimit: null, prompt: false })

export class ApiError extends Error {
  constructor(message, status, fields = null) {
    super(message)
    this.status = status
    this.fields = fields
  }
}

export async function checkVpn() {
  try {
    Object.assign(vpn, await (await fetch('/api/vpn')).json())
  } catch {
    Object.assign(vpn, { ok: false, interface: null, error: 'O servidor local não responde. Corre "zlib-web".' })
  }
}

export async function api(path, { body, params, signal, ...opts } = {}) {
  const qs = params ? `?${new URLSearchParams(Object.entries(params).filter(([, v]) => v !== '' && v != null))}` : ''
  const r = await fetch(`/api/${path}${qs}`, {
    ...opts,
    signal,
    ...(body !== undefined && { method: opts.method ?? 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }),
  })
  const data = await r.json().catch(() => ({}))
  if (r.status === 503 && data.vpn === false) {
    Object.assign(vpn, { ok: false, interface: null, error: data.error })
  }
  if (r.status === 401 && data.login) {
    Object.assign(session, { loggedIn: false, prompt: true })
  }
  if (!r.ok) throw new ApiError(data.error ?? `HTTP ${r.status}`, r.status, data.fields)
  return data
}

export async function refreshSession() {
  try {
    Object.assign(session, await api('session'))
  } catch {
    /* VPN em baixo: o VpnGate trata disso */
  }
}

// Filtros da pesquisa guardados no servidor (valem em qualquer browser); inglês e EPUB por omissão.
export const savedFilters = reactive({ language: 'english', extension: 'epub', yearFrom: '', yearTo: '' })
let settingsLoaded
export function loadSettings() {
  settingsLoaded ??= api('settings')
    .then((s) => Object.assign(savedFilters, s.searchFilters))
    .catch(() => (settingsLoaded = null)) // sem VPN/servidor: tenta outra vez da próxima
  return settingsLoaded
}
export async function saveFilters(filters) {
  const s = await api('settings', { body: { searchFilters: filters } })
  Object.assign(savedFilters, s.searchFilters)
}
