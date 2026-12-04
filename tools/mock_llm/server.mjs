// Local stand-in for the CPE AI Gateway, only for screenshots when the gateway model is down.
// OpenAI-compatible POST /v1/chat/completions (streaming), answering by schema:
//   StructuredPromptReview  scripted reasoning, then draft.json (the saved qwen3.8-27b draft of the story)
//   html_design             scripted reasoning, then A.html / B.html (the KMUTT Lib Space Booking US3 designs
//                           qwen3.8-27b generated on 27 Nov 2026, ui_variants 7b73890e / 400e61cb)
//   html_design (refine)    scripted reasoning, then A-v2.html (A with the two pinned comments applied)
// Start the backend with LLM_BASE_URL=http://localhost:4010/v1 to use it; restart without it afterwards.
import http from 'node:http'
import fs from 'node:fs'
import path from 'node:path'

const DIR = path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'))
const PORT = 4010
const read = (f) => fs.readFileSync(path.join(DIR, f), 'utf8').trim()
const ms = (name, fallback) => Number(process.env[name] ?? fallback)

const scripts = {
  draft: {
    thinkMs: ms('DRAFT_THINK_MS', 40000), writeMs: ms('DRAFT_WRITE_MS', 15000),
    thought: `The story: a student planning a study session wants to see which rooms are free at the time they need, so they can book one without checking every room.

The problem statement gives a number: 4 in 10 students who start a booking leave before they finish, because they open rooms one by one. The success measure is booking a room for a set time in under 60 seconds without help.

Design intent: shadcn components, WCAG 2.2 AA, brand red #F52E2E for primary actions, friendly and clear tone. Platforms are desktop and mobile.

The prompt must name one difference between A and B. The natural one here is how much the student sees at once: A puts time, availability and booking on a single page; B walks through time, then room, then confirm.

Screens in scope: Find a room, Room details, Booking confirmed. Persona Mint, 20, books between classes, so the time picker has to come first and the free rooms must update right away.`,
    answer: () => read('draft.json'),
  },
  1: {
    thinkMs: ms('THINK_MS', 45000), writeMs: ms('WRITE_MS', 30000),
    thought: `Alternative 1 of 2: single-page direct flow. Everything the student needs is on one page: pick a date and a time slot, see the free rooms for that slot, select one and book.

The time slot comes first because the story is about a set time. A toggle group of slots is faster than a time input on mobile.

Below it, the room map and the list of available rooms for the chosen slot side by side. Each room card shows seats, features and when it is free, with View and Select. The selected room is outlined in the primary colour and its button becomes Book Pod B-04.

shadcn only: Input for the date, ToggleGroup for slots, Card, Badge, Button. Primary actions in #F52E2E; white text on it needs the darker shade for AA.

Landmarks: header with Find rooms and My bookings, main with headings in order. Now write the HTML.`,
    answer: () => JSON.stringify({
      title: 'KMUTT Lib Space Booking – Find a Room',
      rationale: 'One page: time slot first, then the free rooms for that slot with a direct Book button, so a student books without opening rooms one by one.',
      html: read('A.html'),
    }),
  },
  2: {
    thinkMs: ms('THINK_MS', 45000), writeMs: ms('WRITE_MS', 30000),
    thought: `Alternative 2 of 2: staged guided flow. Same story and persona, but one decision per step: 1 choose a time, 2 choose a room, 3 confirm.

A stepper at the top shows the three steps and which one is current, so the student always knows how far they are.

Step 2 lists only the rooms free for the chosen time, so there is no room to open and find taken. A booking summary before the confirm step repeats date, time and room.

shadcn: Tabs-like stepper built from Button and Badge, Card for rooms, Button for next and back. Keep 44px touch targets for mobile. Primary red for the current step and the next action. Now write the HTML.`,
    answer: () => JSON.stringify({
      title: 'KMUTT Lib Space Booking – Staged Guided Flow',
      rationale: 'Three steps: time, room, confirm. Each step shows only what the student needs for that choice.',
      html: read('B.html'),
    }),
  },
  refine: {
    thinkMs: ms('REFINE_THINK_MS', 20000), writeMs: ms('REFINE_WRITE_MS', 20000),
    thought: `Two pinned comments on Design A.

1. On the time slots: show which slots are already full. The toggle group should keep all five times so the student sees the day, but 08:00 and 18:00 are fully booked, so those items get disabled with aria-disabled and a short "Full" label, not colour alone.

2. On the room map: show the free pods instead of an empty box. Draw floor 3 as a grid of pod buttons for the chosen slot: free pods as outline buttons, the selected Pod B-04 filled, booked pods disabled. Add a small legend.

Keep everything else unchanged: the room cards, the Book Pod B-04 button and the header.`,
    answer: () => JSON.stringify({
      title: 'KMUTT Lib Space Booking – Find a Room',
      rationale: 'Full time slots are now marked and the room map shows every pod on floor 3 for the chosen time.\n- 08:00 and 18:00 are disabled and labelled **Full**, so students skip slots with no room.\n- The map draws each pod as a button: free pods outlined, **Pod B-04** filled as selected, booked pods faded.\n- A legend under the map explains the three states.',
      html: read('A-v2.html'),
    }),
  },
}

const sleep = (t) => new Promise((r) => setTimeout(r, t))
const pieces = (text, n) => {
  const size = Math.max(1, Math.ceil(text.length / n))
  const out = []
  for (let i = 0; i < text.length; i += size) out.push(text.slice(i, i + size))
  return out
}

http.createServer(async (req, res) => {
  if (req.method !== 'POST' || !req.url.endsWith('/chat/completions')) { res.writeHead(404).end(); return }
  let raw = ''
  for await (const c of req) raw += c
  const body = JSON.parse(raw)
  const schema = body.response_format?.json_schema?.name
  const text = body.messages.map((m) => m.content).join('\n')
  let key = null
  if (schema === 'StructuredPromptReview') key = 'draft'
  else if (schema === 'html_design') key = text.includes('Existing design to refine') ? 'refine' : Number(/design alternative (\d+) of/.exec(text)?.[1] ?? 1)
  console.log(new Date().toISOString(), schema, '->', key)
  const script = scripts[key]
  if (!script) {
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
  const think = pieces(script.thought, 120)
  for (const t of think) { if (closed) return; send({ role: 'assistant', reasoning_content: t }); await sleep(script.thinkMs / think.length) }
  const answer = pieces(script.answer(), 150)
  for (const c of answer) { if (closed) return; send({ content: c }); await sleep(script.writeMs / answer.length) }
  send({}, 'stop')
  send({}, null, { prompt_tokens: 9000, completion_tokens: 12000, total_tokens: 21000 })
  res.write('data: [DONE]\n\n')
  res.end()
}).listen(PORT, () => console.log(`mock LLM on http://localhost:${PORT}/v1`))
