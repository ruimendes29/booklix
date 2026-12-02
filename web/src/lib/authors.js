/**
 * "Autor A, Autor B" → ['Autor A', 'Autor B'].
 * "Maas, Sarah J." (apelido, nome) → ['Sarah J. Maas']: duas partes e a primeira é uma só palavra.
 */
export function splitAuthors(text) {
  const parts = (text || '').split(',').map((a) => a.trim()).filter(Boolean)
  if (parts.length === 2 && !parts[0].includes(' ')) return [`${parts[1]} ${parts[0]}`]
  return parts
}
