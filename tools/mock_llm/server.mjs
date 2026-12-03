// Local stand-in for the CPE AI Gateway, only for screenshots of a build when the gateway model is down.
// OpenAI-compatible POST /v1/chat/completions (streaming). For html_design it streams scripted reasoning,
// then returns A.html / B.html: the US4 v1 designs qwen3.8-27b generated on 28 Nov 2026 (ui_variants b092c166, ca617d49).
import http from 'node:http'
import fs from 'node:fs'
import path from 'node:path'

const DIR = path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'))
const PORT = 4010
const THINK_MS = Number(process.env.THINK_MS ?? 45000)
const WRITE_MS = Number(process.env.WRITE_MS ?? 30000)

const designs = {
  1: {
    title: 'Hermit Craft Booking — Seat Map & Attendees (Single-Page Direct Flow)',
    rationale: 'One page: attendee list and seat map side by side, so a player finds a friend and books the seat next to them without leaving the page.',
    html: fs.readFileSync(path.join(DIR, 'A.html'), 'utf8').trim(),
  },
  2: {
    title: 'Hermit Craft Booking — Guided Seat Selection (Staged Flow)',
    rationale: 'Two steps: choose a friend first, then pick from the seats next to them, with a booking summary before confirming.',
    html: fs.readFileSync(path.join(DIR, 'B.html'), 'utf8').trim(),
  },
}

const thoughts = {
  1: `The story is US4: a player wants to see who else booked the event and sit next to a friend. Persona is Mint, 20, a second-year student who books on her phone between classes, so the flow has to be quick and the touch targets large.

This is alternative 1 of 2. The prompt says A and B must differ in one dimension: single-page direct flow versus staged guided flow. So A keeps everything on one page: the attendee list on the left with search and role filters, the seat map on the right.

Design intent: MUI kit, brand orange as primary, WCAG 2.2 AA. I should build the controls from MUI markup only: TextField for search, ToggleButtonGroup for the role filter, ListItemButton for each attendee, Button for the seats.

Seat states: free, taken, adjacent to the selected friend, selected. Colour alone is not enough for AA, so each state also needs a label and an outline. Adjacent seats get a gold outline, the selected seat is filled orange with a text label.

The primary action "Book seat C6" should be full width under the map so it is the obvious next step. Add a Clear selection button next to it.

Check contrast: white on the brand orange needs the darker shade for normal text. Use the brand text token for headings.

Landmarks: header, main with two regions, each with a heading. Heading order h1 then h2. Now write the HTML.`,
  2: `Alternative 2 of 2. Same story and persona, but the staged guided flow: step 1 choose a friend, step 2 pick a seat next to them.

A stepper at the top shows "Choose friend" and "Pick seat" with their state, so Mint always knows where she is.

Step 1 is done in this view: the selected friend card shows Alex Redstone, Builder, currently at B12, with a Back to attendees button.

Step 2: the seat map only shows the rows around the friend, B11 to C18, and highlights the seats adjacent to B12. Occupied seats are disabled with aria-disabled and a label.

Booking summary under the map repeats event, friend and chosen seat before confirming. That is the difference from A: fewer choices at once, one decision per step.

MUI kit again: Stepper, Card, Chip for the role, Button for seats. Brand orange for the active step and the seat header. Keep 44px touch targets. Now write the HTML.`,
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const chunks = (text, n) => {
  const size = Math.max(1, Math.ceil(text.length / n))
  const out = []
  for (let i = 0; i < text.length; i += size) out.push(text.slice(i, i + size))
  return out
}

http.createServer(async (req, res) => {
  if (req.method !== 'POST' || !req.url.endsWith('/chat/completions')) {
    res.writeHead(404).end(); return
  }
  let raw = ''
  for await (const c of req) raw += c
  const body = JSON.parse(raw)
  const schema = body.response_format?.json_schema?.name
  const text = body.messages.map((m) => m.content).join('\n')
  const index = Number(/design alternative (\d+) of/.exec(text)?.[1] ?? 1)
  console.log(new Date().toISOString(), schema, 'alternative', index, 'stream', !!body.stream)
  if (schema !== 'html_design' || !designs[index]) {
    res.writeHead(500, { 'content-type': 'application/json' })
    res.end(JSON.stringify({ error: { message: `mock: no script for ${schema}` } }))
    return
  }
  const id = `chatcmpl-mock-${Date.now()}`
  const send = (delta, finish = null, usage) =>
    res.write(`data: ${JSON.stringify({ id, object: 'chat.completion.chunk', created: Math.floor(Date.now() / 1000), model: body.model,
      choices: [{ index: 0, delta, finish_reason: finish }], ...(usage ? { usage } : {}) })}\n\n`)
  res.writeHead(200, { 'content-type': 'text/event-stream', 'cache-control': 'no-cache', connection: 'keep-alive' })
  let closed = false
  req.on('close', () => { closed = true })
  const think = chunks(thoughts[index], 120)
  for (const t of think) { if (closed) return; send({ role: 'assistant', reasoning_content: t }); await sleep(THINK_MS / think.length) }
  const answer = chunks(JSON.stringify(designs[index]), 150)
  for (const c of answer) { if (closed) return; send({ content: c }); await sleep(WRITE_MS / answer.length) }
  send({}, 'stop')
  send({}, null, { prompt_tokens: 9000, completion_tokens: 12000, total_tokens: 21000 })
  res.write('data: [DONE]\n\n')
  res.end()
}).listen(PORT, () => console.log(`mock LLM on http://localhost:${PORT}/v1`))
