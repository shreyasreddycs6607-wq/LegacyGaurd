// TypeScript translation of CBACT04C, the monthly interest calculator.
// Each argument is a folder holding TCATBALF, XREFFILE, DISCGRP and ACCTFILE, one fixed-width record per line.
// Writes OUT.TRANSACT, OUT.ACCTFILE and RC (the return code) there. All amounts are whole cents, as bigint.
import { existsSync, readFileSync, statSync, writeFileSync } from 'node:fs'

type Records = Map<string, string>
const PARM_DATE = '2022071800'
const PLUS = '{ABCDEFGHI', MINUS = '}JKLMNOPQR' // the last digit carries the sign

function number(s: string): bigint {
  const last = s.at(-1)!, digit = Math.max(PLUS.indexOf(last), MINUS.indexOf(last))
  const digits = digit < 0 ? s : s.slice(0, -1) + digit
  if (!/^\d+$/.test(digits)) throw new Error(`not a number: ${s}`)
  return MINUS.includes(last) ? -BigInt(digits) : BigInt(digits)
}

function signed(value: bigint, width: number): string {
  const s = (value < 0n ? -value : value).toString().padStart(width, '0')
  return s.slice(0, -1) + (value < 0n ? MINUS : PLUS)[Number(s.at(-1))]
}

function monthlyInterest(balance: bigint, rate: bigint): bigint {
  return balance * rate / 120_000n // bigint division cuts the rest off, like COMPUTE without ROUNDED
}

/** Records by key, in key order. An indexed file refuses a second record with the same key. Null: no such file. */
function load(file: string, keyLength: number): Records | null {
  if (!existsSync(file)) return null
  const records: Records = new Map()
  for (const r of readFileSync(file, 'latin1').split('\n'))
    if (r && !records.has(r.slice(0, keyLength))) records.set(r.slice(0, keyLength), r)
  return new Map([...records].sort(([a], [b]) => (a < b ? -1 : 1)))
}

/** The card of each account. Neither may repeat, so the first record in the file wins. */
function loadCards(file: string): Records | null {
  if (!existsSync(file)) return null
  const cardOf: Records = new Map(), seen = new Set<string>()
  for (const r of readFileSync(file, 'latin1').split('\n').filter(Boolean)) {
    const card = r.slice(0, 16), id = r.slice(25, 36)
    if (seen.has(card) || cardOf.has(id)) continue
    seen.add(card)
    cardOf.set(id, card)
  }
  return cardOf
}

function calculate(balances: Records, cardOf: Records, rates: Records, accounts: Records, out: string[]): number {
  let account = '', total = 0n
  for (const b of balances.values()) {
    const id = b.slice(0, 11)
    if (id !== account) {
      if (account) post(accounts, account, total)
      account = id
      total = 0n
      if (!accounts.has(id) || !cardOf.has(id)) return 16
    }
    const group = accounts.get(id)!.slice(112, 122), kind = b.slice(11, 17)
    const r = rates.get(group + kind) ?? rates.get('DEFAULT   ' + kind)
    if (!r) return 16
    const rate = number(r.slice(16, 22))
    if (rate === 0n) continue
    const interest = monthlyInterest(number(b.slice(17, 28)), rate) % 100_000_000_000n
    total = (total + interest) % 100_000_000_000n // S9(9)V99: a longer result loses its leading digits
    out.push(PARM_DATE + String(out.length + 1).padStart(6, '0') + '010005' + 'System'.padEnd(10)
      + `Int. for a/c ${id}`.padEnd(100) + signed(interest, 11) + '0'.repeat(9) + ' '.repeat(110) + cardOf.get(id) + ' '.repeat(72))
  }
  return 0 // as in the original, the last account is never updated: its loop ends first
}

function post(accounts: Records, id: string, total: bigint): void {
  const a = accounts.get(id)!
  const balance = (number(a.slice(12, 24)) + total) % 1_000_000_000_000n
  accounts.set(id, a.slice(0, 12) + signed(balance, 12) + a.slice(24, 78) + signed(0n, 12) + signed(0n, 12) + a.slice(102))
}

const lines = (records: Iterable<string>): string => [...records].map((r) => r + '\n').join('')

for (const dir of process.argv.slice(2)) {
  const balances = load(`${dir}/TCATBALF`, 17), cards = loadCards(`${dir}/XREFFILE`)
  const rates = load(`${dir}/DISCGRP`, 16), accounts = load(`${dir}/ACCTFILE`, 11)
  const transactions = `${dir}/OUT.TRANSACT`
  let rc = 16 // a file that cannot be opened stops the program
  if (balances && cards && rates && accounts && !statSync(transactions, { throwIfNoEntry: false })?.isDirectory()) {
    const out: string[] = []
    rc = calculate(balances, cards, rates, accounts, out)
    writeFileSync(transactions, lines(out), 'latin1')
  }
  if (accounts) writeFileSync(`${dir}/OUT.ACCTFILE`, lines(accounts.values()), 'latin1')
  writeFileSync(`${dir}/RC`, String(rc))
}
