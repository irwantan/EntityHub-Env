# Entity Hub

Bilingual (Indonesian default / English toggle) marketing website for Entity Hub, an Indonesian IT company owned by Irwan, S.H. selling networking/infrastructure, custom AI agents, and custom app development. The site blends product marketing with a personal manifesto about human-AI collaboration, and includes an AI FAQ chatbot restricted to Entity Hub topics only.

## Run & Operate

- `pnpm --filter @workspace/api-server run dev` — run the API server (port from `PORT` env, proxied at `/api`)
- `pnpm --filter @workspace/entity-hub run dev` — run the Entity Hub website (Vite dev server)
- `pnpm run typecheck` — full typecheck across all packages
- `pnpm run build` — typecheck + build all packages
- `pnpm --filter @workspace/api-spec run codegen` — regenerate API hooks and Zod schemas from the OpenAPI spec after editing `lib/api-spec/openapi.yaml`
- `pnpm --filter @workspace/db run push` — push DB schema changes (dev only)
- Required env: `DATABASE_URL` (Postgres, already provisioned), `GROQ_API_KEY` (chatbot LLM provider)

## Stack

- pnpm workspaces, Node.js 24, TypeScript 5.9
- Frontend: React + Vite (`artifacts/entity-hub`)
- API: Express 5 (`artifacts/api-server`), mounted at `/api`
- DB: PostgreSQL + Drizzle ORM (`lib/db`)
- Validation: Zod (`zod/v4`), `drizzle-zod`
- API codegen: Orval (from `lib/api-spec/openapi.yaml`) — generates React Query hooks in `@workspace/api-client-react`
- AI: Groq (OpenAI-compatible API), model `llama-3.3-70b-versatile` — chosen over OpenAI because the user has no budget and hit OpenAI's quota (429)

## Where things live

- `artifacts/entity-hub/src/pages/home.tsx` — the entire single-page site (Hero, Services, Philosophy, AI Cast, Portfolio, Core Message, Manifesto, Contact/Footer). Copy strings live in a bilingual `COPY` object at the top of the file, keyed by section then `{ id, en }`.
- `artifacts/entity-hub/src/components/chat-widget.tsx` — floating AI chat widget (bottom-right). Open/closed state is now lifted to `home.tsx` (`chatOpen` / `setChatOpen`) and passed down as `open` / `onOpenChange` props, so other parts of the page (e.g. a future "Chat Sekarang" CTA button) can trigger it externally.
- `artifacts/api-server/src/routes/assistant.ts` — chat endpoint (`POST /api/assistant/chat`). Contains the system prompt that strictly restricts the assistant to Entity Hub topics, and logs every Q&A pair to the DB.
- `artifacts/api-server/src/lib/openai-client.ts` — Groq client config (`GROQ_API_KEY`, baseURL `https://api.groq.com/openai/v1`).
- `lib/db/src/schema/assistant-chat-logs.ts` — Drizzle table `assistant_chat_logs` (id, question, answer, createdAt) for chat audit logging.
- `lib/api-spec/openapi.yaml` — OpenAPI schemas for the assistant chat endpoint (operationId-derived hook name `useAssistantChat`; component schemas `AssistantChatRequestBody` / `AssistantChatReply`, deliberately renamed to avoid an orval naming collision with the operation-derived types).

## Architecture decisions

- Chatbot is intentionally guardrailed via system prompt to refuse any off-topic question (verified via curl: recipe questions etc. are refused; Entity Hub questions are answered).
- Every chat Q&A is persisted to Postgres (fire-and-forget insert, logs on failure but never blocks the chat response) for future review/audit — no admin UI for these logs exists yet.
- Groq was chosen over OpenAI purely for cost (free tier) — if Groq's free-tier limits become a problem post-launch, the only change needed is swapping the API key/baseURL/model in `openai-client.ts`, since it's OpenAI SDK-compatible.

## Product

- Single-page bilingual (ID/EN) marketing site for Entity Hub.
- Sections: Hero, Services (networking, AI agents, custom apps), Philosophy, "AI Cast" (personas), Portfolio (EMUSCAB 2026 case study, linked live at emuscab.entityhub.web.id), Core Message, Manifesto (human-AI collaboration), Contact.
- Contact section: WhatsApp link (wa.me) showing phone number `+6281 38192 5599` and owner name "Irwan, S.H." (styled in the primary accent color); Email link (`mailto:`) that addresses `irwan@entityhub.web.id` and CCs `info@entityhub.web.id` and `order@entityhub.web.id`.
- Footer: "Entity Hub © 2026", credit line "Dirancang & Dikembangkan oleh Irwan, S.H. berkolaborasi dengan **Replit**" (the word "Replit" links to `https://replit.com/pricing`), and a copyright/IP-rights line.
- Floating AI chat widget (bottom-right) answering only Entity Hub-related questions, backed by Groq, with every exchange logged to the DB.

## User preferences

- Owner is Irwan, S.H. — always represented by full name/title, not just first name, in contact-facing copy.
- Site domain family: `entityhub.web.id` (e.g. `irwan@entityhub.web.id`, `emuscab.entityhub.web.id`). When adding new emails/subdomains, match this domain unless the user explicitly specifies a different one.
- User has no budget for paid AI APIs — always default to free-tier options (Groq) unless told otherwise.
- Footer must credit Replit as a collaborator, with "Replit" hyperlinked to Replit's pricing page as a symbol of the collaboration.

## Gotchas

- Always run `pnpm --filter @workspace/api-spec run codegen` after editing `lib/api-spec/openapi.yaml`, then restart the API server workflow, before using new hooks in the frontend.
- The chat widget's open/close state lives in `home.tsx`, not internally in `chat-widget.tsx` — pass `open`/`onOpenChange`, don't reintroduce internal `useState` for it.
- Groq free tier has rate limits; if the chatbot starts failing under load post-launch, that's the first thing to check (see Architecture decisions above for the fix).

## Outstanding / Next steps (as of 2026-07-05)

- [ ] Add a direct "Chat Sekarang" / "Chat Now" CTA button (e.g. in the Hero section) that opens the chat widget via the now-lifted `chatOpen` state — plumbing is ready (`ChatWidget` accepts `open`/`onOpenChange`), just needs a button wired to `setChatOpen(true)` in `home.tsx`.
- [ ] Publish/deploy the site (requested by user, motivated partly by wanting the real production URL, and awareness that Groq's free tier could need monitoring in prod).
- [ ] Give the user a plain-language explanation of what the chat auto-logging feature ("pencatatan otomatis") does and why it matters (data stored: every question + answer + timestamp in `assistant_chat_logs`, currently DB-only with no admin UI).

## Pointers

- See the `pnpm-workspace` skill for workspace structure, TypeScript setup, and package details.
</file>
