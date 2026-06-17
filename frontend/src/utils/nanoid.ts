/** Minimal nano-id: 21 char URL-safe random string (no external dep). */
export function nanoid(): string {
  const chars = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789'
  return Array.from(crypto.getRandomValues(new Uint8Array(21)))
    .map((b) => chars[b % chars.length])
    .join('')
}
