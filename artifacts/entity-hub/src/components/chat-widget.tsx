import { useEffect, useRef, useState } from "react";
import { MessageCircle, X, Send, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { useAssistantChat } from "@workspace/api-client-react";

type Lang = "id" | "en";

type ChatMessage = {
  role: "user" | "assistant";
  content: string;
};

const COPY: Record<Lang, { title: string; subtitle: string; placeholder: string; greeting: string; error: string }> = {
  id: {
    title: "Asisten Entity Hub",
    subtitle: "Tanya soal layanan kami",
    placeholder: "Tulis pertanyaan kamu...",
    greeting:
      "Halo! Saya asisten Entity Hub. Tanyakan apa saja soal layanan networking, AI agent kustom, atau pengembangan aplikasi kami.",
    error: "Maaf, ada gangguan. Coba lagi atau hubungi kami via WhatsApp di 081381925599.",
  },
  en: {
    title: "Entity Hub Assistant",
    subtitle: "Ask about our services",
    placeholder: "Type your question...",
    greeting:
      "Hi! I'm the Entity Hub assistant. Ask me anything about our networking, custom AI agent, or app development services.",
    error: "Sorry, something went wrong. Try again or reach us on WhatsApp at 081381925599.",
  },
};

export function ChatWidget({
  lang,
  open,
  onOpenChange,
}: {
  lang: Lang;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const scrollRef = useRef<HTMLDivElement>(null);
  const t = COPY[lang];

  const { mutate, isPending } = useAssistantChat();

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, open, isPending]);

  const handleSend = () => {
    const trimmed = input.trim();
    if (!trimmed || isPending) return;

    const nextMessages: ChatMessage[] = [...messages, { role: "user", content: trimmed }];
    setMessages(nextMessages);
    setInput("");

    mutate(
      { data: { messages: nextMessages } },
      {
        onSuccess: (res) => {
          setMessages((prev) => [...prev, { role: "assistant", content: res.reply }]);
        },
        onError: () => {
          setMessages((prev) => [...prev, { role: "assistant", content: t.error }]);
        },
      },
    );
  };

  return (
    <>
      <button
        type="button"
        onClick={() => onOpenChange(!open)}
        aria-label={t.title}
        className={cn(
          "fixed bottom-6 right-6 z-50 flex h-14 w-14 items-center justify-center rounded-full bg-primary text-primary-foreground shadow-lg transition-transform hover:scale-105",
        )}
        data-testid="button-chat-toggle"
      >
        {open ? <X className="h-6 w-6" /> : <MessageCircle className="h-6 w-6" />}
      </button>

      {open && (
        <div
          className="fixed bottom-24 right-6 z-50 flex h-[28rem] w-[22rem] max-w-[90vw] flex-col overflow-hidden rounded-xl border border-border bg-card shadow-2xl"
          data-testid="panel-chat"
        >
          <div className="border-b border-border bg-primary px-4 py-3 text-primary-foreground">
            <p className="font-semibold leading-tight">{t.title}</p>
            <p className="text-xs opacity-80">{t.subtitle}</p>
          </div>

          <div ref={scrollRef} className="flex-1 space-y-3 overflow-y-auto px-3 py-3">
            <div className="max-w-[85%] rounded-lg bg-muted px-3 py-2 text-sm">{t.greeting}</div>
            {messages.map((m, i) => (
              <div
                key={i}
                className={cn(
                  "max-w-[85%] rounded-lg px-3 py-2 text-sm",
                  m.role === "user"
                    ? "ml-auto bg-primary text-primary-foreground"
                    : "bg-muted text-foreground",
                )}
              >
                {m.content}
              </div>
            ))}
            {isPending && (
              <div className="flex max-w-[85%] items-center gap-2 rounded-lg bg-muted px-3 py-2 text-sm">
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              </div>
            )}
          </div>

          <div className="flex items-center gap-2 border-t border-border p-2">
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  handleSend();
                }
              }}
              placeholder={t.placeholder}
              className="flex-1 rounded-md border border-input bg-background px-3 py-2 text-sm outline-none focus:ring-1 focus:ring-ring"
              data-testid="input-chat-message"
            />
            <Button
              type="button"
              size="icon"
              onClick={handleSend}
              disabled={isPending || !input.trim()}
              data-testid="button-chat-send"
            >
              <Send className="h-4 w-4" />
            </Button>
          </div>
        </div>
      )}
    </>
  );
}
