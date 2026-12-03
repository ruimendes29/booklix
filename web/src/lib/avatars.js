// Avatares dos perfis: os ids vêm de shared/rules.json (profileAvatar); aqui só o ícone e a cor.
import { RULES } from '../rules'

const LOOK = {
  cat: ['mdi-cat', '#E11D48'],
  dog: ['mdi-dog', '#F59E0B'],
  owl: ['mdi-owl', '#8B5CF6'],
  rabbit: ['mdi-rabbit', '#EC4899'],
  penguin: ['mdi-penguin', '#0EA5E9'],
  panda: ['mdi-panda', '#64748B'],
  koala: ['mdi-koala', '#14B8A6'],
  fish: ['mdi-fish', '#3B82F6'],
  bee: ['mdi-bee', '#EAB308'],
  ladybug: ['mdi-ladybug', '#DC2626'],
  butterfly: ['mdi-butterfly', '#A855F7'],
  turtle: ['mdi-turtle', '#22C55E'],
}

export const AVATARS = RULES.profileAvatar.values.map((id) => ({ id, icon: LOOK[id][0], color: LOOK[id][1] }))
export const avatar = (id) => AVATARS.find((a) => a.id === id) ?? AVATARS[0]
