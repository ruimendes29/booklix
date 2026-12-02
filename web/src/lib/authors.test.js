import { expect, test } from 'vitest'
import { splitAuthors } from './authors'

test('separa coautores e vira nomes invertidos', () => {
  expect(splitAuthors('Maas, Sarah J.')).toEqual(['Sarah J. Maas'])
  expect(splitAuthors('Lewis Carroll, Emily Brontë')).toEqual(['Lewis Carroll', 'Emily Brontë'])
  expect(splitAuthors('José Saramago')).toEqual(['José Saramago'])
  expect(splitAuthors('')).toEqual([])
  expect(splitAuthors(null)).toEqual([])
})
