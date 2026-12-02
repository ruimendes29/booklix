// Gémeo de src/zlib_web/rules.py: mesmas regras (shared/rules.json), mesmas mensagens.
import RULES from '../../shared/rules.json'

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
const INT = /^-?\d+$/
const NEED = { text: ['maxLength'], email: ['maxLength'], password: ['maxLength'], int: ['min', 'max'], enum: ['values'] }

for (const [key, r] of Object.entries(RULES)) {
  const need = NEED[r.type]
  if (!need || need.some((n) => !(n in r))) throw new Error(`Regra '${key}' incompleta: tipo ${r.type} precisa de ${need}`)
}

/** Devolve a mensagem de erro ou null. */
export function check(key, value) {
  const r = RULES[key]
  let v = value == null ? '' : String(value)
  if (r.type !== 'password') v = v.trim()
  if (v === '') return r.required ? 'Obrigatório.' : null
  if (r.type === 'int') {
    if (!INT.test(v)) return 'Tem de ser um número inteiro.'
    const n = Number(v)
    return n >= r.min && n <= r.max ? null : `Entre ${r.min} e ${r.max}.`
  }
  if (r.type === 'enum') return r.values.includes(v) ? null : 'Valor inválido.'
  if (v.length > r.maxLength) return `No máximo ${r.maxLength} caracteres.`
  if (v.length < (r.minLength ?? 0)) return `No mínimo ${r.minLength} caracteres.`
  if (r.type === 'email' && !EMAIL.test(v)) return 'Email inválido.'
  if (r.pattern && !new RegExp(r.pattern).test(v)) return r.message ?? 'Valor inválido.'
  return null
}

/** Regra para os campos do Vuetify (:rules). */
export const rule = (key) => (v) => check(key, v) ?? true

export { RULES }
