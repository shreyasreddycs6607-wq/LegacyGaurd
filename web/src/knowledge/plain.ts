import type { Node, Rule, State } from './types'

/** Plain words for COBOL, by fixed patterns: no AI. What no pattern covers is shown as the code itself. */

const NAME = /^[A-Z0-9][A-Z0-9-]*$/i
/** 2000-CHECK-ELIGIBILITY becomes "check eligibility". */
export const words = (name: string) => name.replace(/^[A-Z]?\d+-([A-Z]-)?(?=.)/i, '').replace(/^(WS|IN)-(?=.)/i, '').replaceAll('-', ' ').toLowerCase()
const value = (v: string) => {
  const t = v.trim()
  if (/^SPACES?$/i.test(t)) return 'blank'
  if (/^ZERO(E?S)?$/i.test(t)) return '0'
  return NAME.test(t) && /[A-Z]/i.test(t) ? words(t) : t
}
const list = (v: string) => (v.match(/"[^"]*"|'[^']*'|[^\s,]+/g) ?? []).map(value).join(', ')

export function plain(code: string): string {
  const s = code.trim().replace(/\.$/, '').replace(/\s+/g, ' ')
  const on = (re: RegExp, say: (m: RegExpMatchArray) => string) => {
    const m = s.match(re)
    return m && say(m)
  }
  return (
    on(/^ACCEPT (\S+) FROM (DATE|DAY|TIME)\b/i, (m) => `Get the current ${m[2].toLowerCase()} from the computer: ${words(m[1])}`) ||
    on(/^ACCEPT (\S+)( FROM SYSIN)?$/i, (m) => `Read the ${words(m[1])} from the input`) ||
    on(/^DISPLAY (.+)$/i, (m) => `Show on the output: ${list(m[1])}`) ||
    on(/^MOVE ("[^"]*"|'[^']*'|\S+) TO (.+)$/i, (m) => `Set ${list(m[2])} to ${value(m[1])}`) ||
    on(/^COMPUTE (\S+) = FUNCTION NUMVAL ?\(([^()]+)\)$/i, (m) => `Turn the typed text ${words(m[2].trim())} into a number: ${words(m[1])}`) ||
    on(/^COMPUTE (\S+)( ROUNDED)? = (.+)$/i, (m) => `Work out the ${words(m[1])}${m[2] ? ', rounded' : ''}`) ||
    on(/^ADD (\S+) TO (\S+)$/i, (m) => `Add ${value(m[1])} to the ${words(m[2])}`) ||
    on(/^SUBTRACT (\S+) FROM (\S+)$/i, (m) => `Take ${value(m[1])} away from the ${words(m[2])}`) ||
    on(/^PERFORM (UNTIL|VARYING|WITH)\b/i, () => 'Repeat the lines that follow') ||
    on(/^PERFORM (\S+) .*\b(UNTIL|VARYING|TIMES)\b/i, (m) => `Repeat the part "${words(m[1])}"`) ||
    on(/^PERFORM ([A-Z0-9-]+)/i, (m) => `Do the part "${words(m[1])}", then come back here`) ||
    on(/^CALL ["']([^"']+)["']/i, (m) => `Run the program ${m[1]}, then come back here`) ||
    on(/^GO TO (\S+)$/i, (m) => `Jump to the part "${words(m[1])}"`) ||
    on(/^(GOBACK|STOP RUN)$/i, () => 'The program ends here') ||
    on(/^OPEN (INPUT|OUTPUT|I-O|EXTEND) (\S+)/i, (m) => `Open the file ${m[2]}${/INPUT/i.test(m[1]) ? ' to read it' : ''}`) ||
    on(/^CLOSE (\S+)/i, (m) => `Close the file ${m[1]}`) ||
    on(/^READ (\S+)/i, (m) => `Read a record from the file ${m[1]}`) ||
    on(/^(WRITE|REWRITE) (\S+)/i, (m) => `${/^W/i.test(m[1]) ? 'Write' : 'Update'} the record ${m[2]}`) ||
    on(/^EXEC (CICS|SQL|DLI)\b/i, (m) => `Ask ${m[1].toUpperCase() === 'SQL' ? 'the database' : m[1].toUpperCase() + ', a mainframe service,'} to do something`) ||
    s
  )
}

/** The question a decision asks. The COBOL condition itself is shown next to it. */
export function question(rule: Rule, verb?: string): string {
  if (verb === 'EVALUATE') return /^TRUE$/i.test(rule.condition.trim()) ? 'Which of these is true?' : `What is the ${value(rule.condition)}?`
  if (verb === 'READ') return 'Was a record found?'
  return `Is ${rule.condition
    .replace(/"[^"]*"|'[^']*'|>=|<=|<|>|=|\bNOT\s*=|[A-Z0-9][A-Z0-9-]*/gi, (t) => {
      if (/^["']/.test(t)) return t
      if (/^NOT\s*=$/i.test(t)) return 'different from'
      const sign = { '>=': 'at least', '<=': 'at most', '>': 'more than', '<': 'less than', '=': 'equal to' }[t]
      return sign ?? value(t)
    })
    .replace(/\s+/g, ' ')}?`
}

export function answer(label: string, verb?: string): string {
  if (verb === 'EVALUATE') return /^OTHER$/i.test(label) ? 'Anything else' : label
  return { then: 'Yes', else: 'No', notfound: 'No', found: 'Yes' }[label] ?? label
}

export type Step = { id: string; line: number; end: number; code: string; verb: string; rule?: Rule; arms: { label: string; steps: Step[] }[]; opens?: string }

/** The parts of the source that hold steps, in source order. */
export function parts(s: State): Node[] {
  const owners = new Set(s.static_analysis.nodes.filter((n) => n.kind === 'statement').map((n) => n.parent))
  return s.static_analysis.nodes.filter((n) => owners.has(n.id))
}

/** One part as a tree: a decision holds the steps of each of its answers. */
export function flow(s: State, owner: Node): Step[] {
  const { nodes } = s.static_analysis
  const all = parts(s)
  const file = owner.source_refs[0].file_id
  const decisions = new Map<number, { rule: Rule; node: Node }>()
  const calculations = new Map<string, Rule>()
  for (const rule of s.rules) {
    const node = nodes.find((n) => n.id === rule.node_id)
    if (node?.parent !== owner.id) continue
    if (rule.condition) decisions.set(rule.source_refs[0].start_line, { rule, node })
    else calculations.set(node.id, rule)
  }
  const own = nodes.filter((n) => n.parent === owner.id && (n.kind === 'statement' || (n.kind === 'reference' && /^(CALL|GO)\b/i.test(n.name))))

  const build = (list: Node[], used: Set<string>): Step[] => {
    const out: Step[] = []
    let skip = 0
    for (const n of list) {
      const { start_line: line, end_line: end } = n.source_refs[0]
      if (line <= skip) continue
      const found = decisions.get(line)
      const verb = n.verb ?? n.name.split(' ')[0].toUpperCase()
      if (found && !used.has(found.rule.rule_id) && found.node.verb === verb) {
        const last = found.rule.source_refs[0].end_line
        const inside = new Set(used).add(found.rule.rule_id)
        out.push({
          id: n.id, line, end: last, code: n.name, verb, rule: found.rule,
          arms: (found.rule.arms ?? []).map((a) => ({
            label: a.label,
            steps: a.start_line && a.end_line ? build(list.filter((m) => m.id !== n.id && m.source_refs[0].start_line >= a.start_line! && m.source_refs[0].start_line <= a.end_line!), inside) : [],
          })),
        })
        skip = last
        continue
      }
      const program = n.name.match(/^CALL ["']([^"']+)["']/i)?.[1].toUpperCase()
      const target = n.name.match(/^(?:PERFORM|GO TO) ([A-Z0-9-]+)/i)?.[1].toUpperCase()
      const opens = all.find((p) => (program ? p.program_id?.toUpperCase() === program : target && p.source_refs[0].file_id === file && p.name.toUpperCase() === target))
      out.push({ id: n.id, line, end, code: n.name, verb, rule: calculations.get(n.id), arms: [], opens: opens?.id })
    }
    return out
  }
  return build(own, new Set())
}

/** One line on what a part does, counted from its steps. */
export function summary(steps: Step[]): string {
  const all = steps.flatMap(function deep(x): Step[] { return [x, ...x.arms.flatMap((a) => a.steps.flatMap(deep))] })
  const names = (re: RegExp) => [...new Set(all.map((x) => x.code.match(re)?.[1]).filter((x): x is string => !!x))]
  const reads = names(/^ACCEPT ([A-Z0-9-]+)/i).map(words)
  const runs = names(/^CALL ["']([^"']+)["']/i)
  const choices = all.filter((x) => x.arms.length).length
  const n = (count: number, one: string) => `${count} ${one}${count === 1 ? '' : 's'}`
  return [
    `This part has ${n(all.length - choices, 'step')}${choices ? ` and ${n(choices, 'decision')}` : ''}.`,
    reads.length ? `It reads ${reads.join(', ')}.` : '',
    runs.length ? `It can run ${runs.join(', ')}.` : '',
  ].filter(Boolean).join(' ')
}
