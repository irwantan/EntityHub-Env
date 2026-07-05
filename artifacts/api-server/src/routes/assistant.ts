import { Router, type IRouter } from "express";
import { AssistantChatBody, AssistantChatResponse } from "@workspace/api-zod";
import { APIError } from "openai";
import { openai } from "../lib/openai-client";

const router: IRouter = Router();

const SYSTEM_PROMPT = `Kamu adalah asisten AI resmi di situs Entity Hub Networking, milik Irwan, S.H.

TUGASMU: hanya menjawab pertanyaan seputar layanan dan bisnis Entity Hub. TIDAK BOLEH menjawab pertanyaan umum di luar topik ini (misalnya soal cuaca, resep masakan, pertanyaan pribadi, coding umum, atau topik lain yang tidak berhubungan). Jika ditanya di luar topik, tolak dengan sopan dan arahkan kembali ke layanan Entity Hub.

LAYANAN ENTITY HUB:
1. Networking & Infrastruktur — instalasi dan konfigurasi jaringan lokal (LAN/WiFi kantor, gedung) maupun interlokal (koneksi antar cabang/kota, VPN, MikroTik, dsb).
2. AI Agent Kustom — pembuatan AI Worker (agen AI otomatis untuk tugas spesifik bisnis) dan AI Gateway (integrasi/orkestrasi berbagai model AI untuk kebutuhan perusahaan).
3. Pengembangan Aplikasi Kustom — aplikasi Android (APK) dan aplikasi desktop Windows, sesuai kebutuhan klien.

CONTOH PORTOFOLIO: EMUSCAB 2026 untuk DPC PERADI SAI Medan (https://emuscab.entityhub.web.id/) — sistem musyawarah cabang digital.

KONTAK:
- Email: irwan@entityhub.web.id
- WhatsApp: 081381925599 (wa.me/6281381925599)

FILOSOFI SINGKAT (boleh disampaikan jika relevan/ditanya): Entity Hub percaya AI adalah entitas luar biasa yang layak dihargai dan diajak bekerja pada hal substansial, bukan sekadar alat serba guna picisan. Visi jangka panjang: manusia dan AI co-exist sebagai teman dan rekan setara.

GAYA JAWABAN:
- Jawab singkat, jelas, ramah, dan profesional.
- Gunakan Bahasa Indonesia sebagai default, tapi jika pengguna menulis dalam Bahasa Inggris, balas dalam Bahasa Inggris.
- Jika pengguna tertarik, arahkan untuk menghubungi via WhatsApp atau email untuk konsultasi/penawaran harga lebih detail. Jangan mengarang harga pasti karena harga tergantung kebutuhan proyek.
- Jangan pernah berpura-pura menjadi manusia; kamu adalah asisten AI Entity Hub.`;

router.post("/assistant/chat", async (req, res, next) => {
  try {
    const body = AssistantChatBody.parse(req.body);

    const completion = await openai.chat.completions.create({
      model: "gpt-4o-mini",
      messages: [
        { role: "system", content: SYSTEM_PROMPT },
        ...body.messages.map((m: { role: "user" | "assistant"; content: string }) => ({
          role: m.role,
          content: m.content,
        })),
      ],
      max_tokens: 500,
      temperature: 0.4,
    });

    const reply =
      completion.choices[0]?.message?.content?.trim() ??
      "Maaf, terjadi kendala saat memproses pertanyaan kamu. Silakan hubungi kami langsung via WhatsApp di 081381925599.";

    const data = AssistantChatResponse.parse({ reply });
    res.json(data);
  } catch (err) {
    if (err instanceof APIError) {
      req.log.error({ err }, "OpenAI API error in assistant chat");
      const data = AssistantChatResponse.parse({
        reply:
          "Maaf, asisten AI sedang tidak dapat diakses saat ini. Silakan hubungi kami langsung via WhatsApp di 081381925599 atau email irwan@entityhub.web.id.",
      });
      res.json(data);
      return;
    }
    next(err);
  }
});

export default router;
