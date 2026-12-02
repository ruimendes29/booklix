import { expect, test } from 'vitest'
import CASES from '../../shared/cases.json'
import { check } from './rules'

test.each(CASES)('%s = %j → %s', (key, value, message) => {
  expect(check(key, value)).toBe(message)
})
