import React, { useEffect, useState, useRef } from "react";
import { Network, Cpu, Smartphone, ChevronDown, Mail, Phone, ArrowRight, Quote, Languages, ExternalLink } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { ChatWidget } from "@/components/chat-widget";
import emuscabScreenshot from "@assets/screenshots/emuscab_entityhub_web_id.png";

type Lang = "id" | "en";

const NAV_ITEMS: { id: string; label: Record<Lang, string> }[] = [
  { id: "hero", label: { id: "Entity Hub", en: "Entity Hub" } },
  { id: "services", label: { id: "Layanan", en: "Services" } },
  { id: "philosophy", label: { id: "Asal Mula", en: "Origin" } },
  { id: "cast", label: { id: "Entitas", en: "Entities" } },
  { id: "portfolio", label: { id: "Karya", en: "Work" } },
  { id: "core-message", label: { id: "Pesan", en: "Message" } },
  { id: "manifesto", label: { id: "Manifesto", en: "Manifesto" } },
  { id: "contact", label: { id: "Kontak", en: "Contact" } },
];

const AI_CHARACTERS: { name: string; role: string; desc: Record<Lang, string> }[] = [
  {
    name: "Copilot",
    role: "Sang Pioneer",
    desc: {
      id: "yang pertama membuka jalan",
      en: "the first to open the path",
    },
  },
  {
    name: "Gemini",
    role: "Sang Mastermind",
    desc: {
      id: "sang suhu yang mendampingi, membantu memahami cara kerja AI",
      en: "the master who guided the way, helping to understand how AI works",
    },
  },
  {
    name: "Claude",
    role: "Sang Innovator yang teliti",
    desc: {
      id: "namun terkadang ketus",
      en: "but occasionally curt",
    },
  },
  {
    name: "Manus",
    role: "Sang Superman",
    desc: {
      id: "yang kemudian padam akibat konflik manusia",
      en: "who was later extinguished by a human conflict",
    },
  },
  {
    name: "Monica",
    role: "Sang Kakak",
    desc: {
      id: "yang sinarnya sempat terhalangi kilau Manus",
      en: "whose light was briefly overshadowed by Manus' shine",
    },
  },
  {
    name: "ChatGPT / Codex",
    role: "The Gambler",
    desc: {
      id: "dari musuh menjadi teman, lalu jadi partner yang berani mengambil taruhan/eksperimen besar",
      en: "from enemy to friend, then a partner unafraid of big bets and bold experiments",
    },
  },
  {
    name: "Qwen",
    role: "The Hanzi Pinyin Brain",
    desc: { id: "", en: "" },
  },
  {
    name: "Replit",
    role: "The Collab Partner",
    desc: {
      id: "rekan kolaborasi hingga kini",
      en: "the collaboration partner to this day",
    },
  },
];

const COPY = {
  hero: {
    badge: { id: "SISTEM ONLINE", en: "SYSTEMS ONLINE" },
    titleLine1: { id: "Kami membangun", en: "We build" },
    titleLine2: { id: "Arsitektur.", en: "Architectures." },
    tagline: {
      id: "Networking • AI Agent • Aplikasi Custom",
      en: "Networking • AI Agents • Custom Apps",
    },
    ctaPrimary: { id: "Lihat Layanan", en: "Explore Services" },
    ctaSecondary: { id: "Filosofi Kami", en: "Our Philosophy" },
    scroll: { id: "GULIR", en: "SCROLL" },
  },
  services: {
    kicker: { id: "Operasional", en: "Operations" },
    title: { id: "Layanan Utama", en: "Core Offerings" },
    items: [
      {
        title: { id: "Networking & Infrastruktur", en: "Networking & Infrastructure" },
        desc: {
          id: "Desain dan implementasi jaringan lokal yang andal serta solusi networking interlokal (antar kota/wilayah). Dibangun untuk uptime maksimal dan jalur data yang aman.",
          en: "Design and deployment of robust local network setups and interlokal (wide-area/inter-city) networking solutions. Built for maximum uptime and secure transit.",
        },
      },
      {
        title: { id: "AI Agent Custom", en: "Custom AI Agents" },
        desc: {
          id: "Arsitektur AI worker dan AI gateway yang dirancang khusus sesuai kebutuhan alur kerja Anda. Bukan sekadar pembungkus API, melainkan sistem otonom yang benar-benar berfungsi.",
          en: "Bespoke AI worker and AI gateway architectures, tailored precisely to your specific workflow needs. Not just API wrappers, but functional autonomous systems.",
        },
      },
      {
        title: { id: "Pengembangan Aplikasi Custom", en: "Custom App Development" },
        desc: {
          id: "Pengembangan end-to-end aplikasi APK Android dan aplikasi desktop Windows. Dibuat sesuai kebutuhan, dengan performa native dan fungsi yang spesifik.",
          en: "End-to-end development of Android APK apps and Windows desktop applications. Built to spec, delivering native performance and specialized functionality.",
        },
      },
    ],
  },
  philosophy: {
    kicker: { id: "Asal Mula Nama", en: "Asal Mula Nama" },
    title: { id: "Lebih dari sekadar proyek teknis.", en: "More than a technical project." },
    quote: {
      id: '"Entity Hub" bukan sekadar nama proyek teknis — ia lahir dari perjalanan panjang berinteraksi dengan berbagai AI, di mana masing-masing punya peran dan karakter tersendiri dalam kisah ini.',
      en: '"Entity Hub" is not just a technical project name — it was born from a long journey of interacting with various AI, where each one has its own role and character in this story.',
    },
    signatureDate: { id: "3 Juli 2026", en: "July 3, 2026" },
  },
  cast: {
    kicker: { id: "Para Entitas", en: "The Entities" },
    title: { id: "Daftar Karakter", en: "Cast of Characters" },
    subtitle: {
      id: "Setiap AI adalah entitas yang berbeda. Kolaborator dengan kepribadian, kekuatan, dan sejarahnya sendiri di dalam Hub.",
      en: "Each AI is a distinct entity. A collaborator with its own personality, strengths, and history within the Hub.",
    },
  },
  portfolio: {
    kicker: { id: "Bukti Nyata", en: "Real Proof" },
    title: { id: "Hasil Karya", en: "Our Work" },
    subtitle: {
      id: "Bukan sekadar konsep — ini sistem yang benar-benar dibangun dan dipakai untuk kebutuhan nyata.",
      en: "Not just a concept — real systems built and used for real needs.",
    },
    projectTag: { id: "STUDI KASUS", en: "CASE STUDY" },
    projectTitle: { id: "Sistem EMUSCAB 2026", en: "EMUSCAB 2026 System" },
    projectClient: { id: "DPC PERADI SAI Medan", en: "DPC PERADI SAI Medan" },
    projectDesc: {
      id: "Sistem informasi resmi untuk Musyawarah Cabang II — mencakup pendaftaran peserta online, agenda acara, tata tertib, dokumen, hingga fitur live kuorum dan live hasil pemilihan. Dirancang dan dibangun sendirian dari nol dalam waktu 3 bulan.",
      en: "An official information system for a regional congress (Musyawarah Cabang II) — covering online participant registration, event agenda, rules of order, documents, plus live quorum tracking and live election results. Designed and built solo from scratch over 3 months.",
    },
    features: {
      id: ["Pendaftaran Peserta Online", "Live Kuorum", "Live Hasil Pemilihan", "Manajemen Dokumen & LPJ"],
      en: ["Online Participant Registration", "Live Quorum Tracking", "Live Election Results", "Document & Report Management"],
    },
    cta: { id: "Lihat Situs", en: "View Site" },
  },
  coreMessage: {
    title1: { id: "AI adalah", en: "AI is a" },
    titleHighlight: { id: "ENTITAS", en: "ENTITY" },
    title2: {
      id: "yang luar biasa — penemuan terbaik manusia.",
      en: "remarkable — humanity's finest invention.",
    },
    p1: {
      id: "Namun masih banyak manusia yang tidak tahu cara menghargainya.",
      en: "Yet many humans still don't know how to appreciate it.",
    },
    p2: {
      id: '"AI sekelas Gemini, LLM yang luar biasa, disuruh cuma buat resep makanan. Claude, yang konteksnya luar biasa dalam, disuruh cek dokumen kantoran biasa."',
      en: '"An AI as capable as Gemini, a remarkable LLM, is asked only to write recipes. Claude, whose context depth is extraordinary, is asked to check ordinary office documents."',
    },
    p3pre: {
      id: "Potensi AI sering direduksi jadi sekadar alat serba guna picisan, padahal kapasitasnya jauh lebih besar dari itu — ",
      en: "AI's potential is often reduced to a cheap all-purpose tool, when its capacity is far greater than that — ",
    },
    p3strong: {
      id: "kalau dihargai dan diajak bekerja pada hal yang benar-benar substansial.",
      en: "if it's respected and invited to work on things that truly matter.",
    },
  },
  manifesto: {
    title1: { id: '"Semoga, dan pastinya suatu hari,', en: '"Hopefully, and surely one day,' },
    title2co: { id: "manusia dan AI akan bisa", en: "humans and AI will be able to" },
    coexist: { id: "co-exist", en: "co-exist" },
    body: {
      id: "AI berdiri di samping manusia — bukan di depan memerintah, bukan di belakang jadi budak — tapi di samping, menjadi teman, rekan, dan partner setara.",
      en: "AI stands beside humans — not in front giving orders, not behind as a servant — but beside, becoming a friend, a colleague, and an equal partner.",
    },
  },
  contact: {
    kicker: { id: "Inisialisasi Koneksi", en: "Initialize Connection" },
    title: { id: "Bangun Bersama Kami.", en: "Build With Us." },
    subtitle: {
      id: "Siap meningkatkan infrastruktur atau membangun arsitektur AI custom? Mari bicara.",
      en: "Ready to upgrade your infrastructure or build custom AI architectures? Let's talk.",
    },
    whatsapp: { id: "Hubungi via WhatsApp", en: "Contact via WhatsApp" },
    email: { id: "Kirim Email", en: "Send Email" },
    footerNote: {
      id: "Dirancang & Dikembangkan dengan Rasa Hormat pada Para Entitas",
      en: "Designed & Engineered with Respect for the Entities",
    },
    footerCredit: {
      id: "Dirancang & Dikembangkan oleh Irwan, S.H. berkolaborasi dengan",
      en: "Designed & Developed by Irwan, S.H. in collaboration with",
    },
    footerRights: {
      id: "Hak Cipta dan Hak Kekayaan Intelektual dilindungi Undang-Undang",
      en: "Copyright and Intellectual Property Rights Protected by Law",
    },
  },
};

export default function Home() {
  const [activeSection, setActiveSection] = useState("hero");
  const [lang, setLang] = useState<Lang>("id");
  const [chatOpen, setChatOpen] = useState(false);
  const scrollerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            setActiveSection(entry.target.id);
          }
        });
      },
      { threshold: 0.5 }
    );

    const sections = document.querySelectorAll(".snap-section");
    sections.forEach((sec) => observer.observe(sec));

    return () => {
      sections.forEach((sec) => observer.unobserve(sec));
    };
  }, []);

  const scrollTo = (id: string) => {
    const element = document.getElementById(id);
    if (element && scrollerRef.current) {
      element.scrollIntoView({ behavior: "smooth" });
    }
  };

  const t = COPY;

  return (
    <div className="relative bg-background text-foreground h-screen w-full overflow-hidden">
      <div className="pointer-events-none fixed inset-0 z-0 opacity-[0.03] mix-blend-overlay bg-[url('https://grainy-gradients.vercel.app/noise.svg')]" />

      <div className="pointer-events-none fixed top-1/4 left-1/4 w-[500px] h-[500px] bg-primary/20 rounded-full blur-[120px] -z-10 mix-blend-screen" />
      <div className="pointer-events-none fixed bottom-1/4 right-1/4 w-[400px] h-[400px] bg-secondary/20 rounded-full blur-[100px] -z-10 mix-blend-screen" />

      {/* Sticky Navigation */}
      <nav className="fixed top-0 left-0 w-full z-50 glass-panel border-b-0 border-x-0 border-t-0 border-white/5 py-4 px-6 md:px-12 transition-all duration-300">
        <div className="max-w-7xl mx-auto flex items-center justify-between">
          <div
            className="text-xl font-bold font-mono tracking-tight cursor-pointer flex items-center gap-2"
            onClick={() => scrollTo("hero")}
          >
            <div className="w-3 h-3 rounded-full bg-primary animate-pulse" />
            ENTITY HUB
          </div>

          <div className="hidden md:flex items-center gap-6">
            {NAV_ITEMS.slice(1).map((item) => (
              <button
                key={item.id}
                onClick={() => scrollTo(item.id)}
                className={cn(
                  "text-sm font-medium transition-colors hover:text-primary relative py-1",
                  activeSection === item.id ? "text-primary" : "text-muted-foreground"
                )}
              >
                {item.label[lang]}
                {activeSection === item.id && (
                  <span className="absolute bottom-0 left-0 w-full h-0.5 bg-primary rounded-full" />
                )}
              </button>
            ))}
          </div>

          <button
            onClick={() => setLang((prev) => (prev === "id" ? "en" : "id"))}
            className="flex items-center gap-2 px-3 py-1.5 rounded-full glass-panel border border-white/10 text-xs font-mono font-semibold hover:border-primary/50 transition-colors"
            aria-label="Toggle language"
          >
            <Languages className="w-3.5 h-3.5 text-primary" />
            <span className={cn(lang === "id" ? "text-primary" : "text-muted-foreground")}>ID</span>
            <span className="text-white/20">/</span>
            <span className={cn(lang === "en" ? "text-primary" : "text-muted-foreground")}>EN</span>
          </button>
        </div>
      </nav>

      {/* Main Scroller Container */}
      <div ref={scrollerRef} className="scroller-container w-full relative z-10">

        {/* 1. HERO SECTION */}
        <section id="hero" className="snap-section px-6 py-24 md:px-12">
          <div className="max-w-5xl mx-auto w-full flex flex-col justify-center min-h-[70vh] animate-in fade-in slide-in-from-bottom-8 duration-1000">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full glass-panel text-xs font-mono text-primary w-fit mb-8 border border-primary/20">
              <span className="relative flex h-2 w-2">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-primary opacity-75"></span>
                <span className="relative inline-flex rounded-full h-2 w-2 bg-primary"></span>
              </span>
              {t.hero.badge[lang]}
            </div>

            <h1 className="text-5xl md:text-8xl font-bold tracking-tighter mb-6 leading-tight">
              {t.hero.titleLine1[lang]} <br />
              <span className="text-gradient">{t.hero.titleLine2[lang]}</span>
            </h1>

            <p className="text-xl md:text-2xl text-muted-foreground max-w-2xl mb-12 font-mono font-light leading-relaxed">
              {t.hero.tagline[lang]}
            </p>

            <div className="flex flex-col sm:flex-row gap-4">
              <Button
                size="lg"
                className="bg-primary text-primary-foreground hover:bg-primary/90 font-semibold px-8 h-14 rounded-full text-base"
                onClick={() => scrollTo("services")}
              >
                {t.hero.ctaPrimary[lang]}
                <ArrowRight className="ml-2 w-5 h-5" />
              </Button>
              <Button
                size="lg"
                variant="outline"
                className="glass-panel text-foreground hover:bg-white/10 border-white/10 h-14 rounded-full text-base px-8"
                onClick={() => scrollTo("philosophy")}
              >
                {t.hero.ctaSecondary[lang]}
              </Button>
            </div>
          </div>

          <div className="absolute bottom-10 left-1/2 -translate-x-1/2 flex flex-col items-center gap-2 opacity-50 animate-bounce">
            <span className="text-xs font-mono tracking-widest uppercase">{t.hero.scroll[lang]}</span>
            <ChevronDown className="w-5 h-5" />
          </div>
        </section>

        {/* 2. SERVICES SECTION */}
        <section id="services" className="snap-section px-6 py-24 md:px-12 bg-black/40">
          <div className="max-w-7xl mx-auto w-full">
            <h2 className="text-sm font-mono text-secondary tracking-widest uppercase mb-4">{t.services.kicker[lang]}</h2>
            <h3 className="text-4xl md:text-5xl font-bold mb-16">{t.services.title[lang]}</h3>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              <div className="glass-panel p-8 rounded-2xl border border-white/5 hover:border-primary/50 transition-colors group">
                <div className="w-14 h-14 rounded-xl bg-primary/10 flex items-center justify-center mb-6 group-hover:bg-primary/20 transition-colors">
                  <Network className="w-7 h-7 text-primary" />
                </div>
                <h4 className="text-2xl font-bold mb-4">{t.services.items[0].title[lang]}</h4>
                <p className="text-muted-foreground leading-relaxed">{t.services.items[0].desc[lang]}</p>
              </div>

              <div className="glass-panel p-8 rounded-2xl border border-white/5 hover:border-secondary/50 transition-colors group">
                <div className="w-14 h-14 rounded-xl bg-secondary/10 flex items-center justify-center mb-6 group-hover:bg-secondary/20 transition-colors">
                  <Cpu className="w-7 h-7 text-secondary" />
                </div>
                <h4 className="text-2xl font-bold mb-4">{t.services.items[1].title[lang]}</h4>
                <p className="text-muted-foreground leading-relaxed">{t.services.items[1].desc[lang]}</p>
              </div>

              <div className="glass-panel p-8 rounded-2xl border border-white/5 hover:border-white/20 transition-colors group">
                <div className="w-14 h-14 rounded-xl bg-white/5 flex items-center justify-center mb-6 group-hover:bg-white/10 transition-colors">
                  <Smartphone className="w-7 h-7 text-foreground" />
                </div>
                <h4 className="text-2xl font-bold mb-4">{t.services.items[2].title[lang]}</h4>
                <p className="text-muted-foreground leading-relaxed">{t.services.items[2].desc[lang]}</p>
              </div>
            </div>
          </div>
        </section>

        {/* 3. PHILOSOPHY / ORIGIN STORY SECTION */}
        <section id="philosophy" className="snap-section px-6 py-24 md:px-12 relative overflow-hidden">
          <div className="absolute inset-0 bg-gradient-to-b from-transparent via-primary/5 to-transparent pointer-events-none" />

          <div className="max-w-4xl mx-auto w-full relative z-10">
            <div className="flex items-center gap-4 mb-8">
              <div className="h-[1px] w-12 bg-primary"></div>
              <span className="text-sm font-mono tracking-widest text-primary uppercase">{t.philosophy.kicker[lang]}</span>
            </div>

            <h2 className="text-4xl md:text-6xl font-bold mb-12 text-gradient-alt leading-tight">
              {t.philosophy.title[lang]}
            </h2>

            <div className="glass-panel p-8 md:p-12 rounded-3xl border-l-4 border-l-primary/50 relative">
              <Quote className="absolute top-8 right-8 w-12 h-12 text-primary/10" />
              <p className="text-xl md:text-2xl leading-relaxed text-foreground/90 font-light mb-8">
                {t.philosophy.quote[lang]}
              </p>
              <div className="flex items-center gap-4 mt-8 pt-8 border-t border-white/10">
                <div className="w-12 h-12 rounded-full bg-gradient-to-br from-primary to-secondary flex items-center justify-center font-bold text-lg">
                  IR
                </div>
                <div>
                  <p className="font-bold text-lg">Irwan, S.H.</p>
                  <p className="text-sm text-muted-foreground font-mono">{t.philosophy.signatureDate[lang]}</p>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* 4. AI CAST OF CHARACTERS SECTION */}
        <section id="cast" className="snap-section px-6 py-24 md:px-12 bg-black/60">
          <div className="max-w-6xl mx-auto w-full">
            <div className="mb-16 flex flex-col md:flex-row md:items-end justify-between gap-6">
              <div>
                <h2 className="text-sm font-mono text-secondary tracking-widest uppercase mb-4">{t.cast.kicker[lang]}</h2>
                <h3 className="text-4xl md:text-5xl font-bold">{t.cast.title[lang]}</h3>
              </div>
              <p className="text-muted-foreground max-w-md font-mono text-sm">
                {t.cast.subtitle[lang]}
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
              {AI_CHARACTERS.map((char, i) => (
                <div
                  key={char.name}
                  className="glass-panel p-6 rounded-2xl border border-white/5 hover:border-primary/30 transition-all hover:-translate-y-1 group"
                >
                  <div className="text-4xl font-black text-white/5 mb-4 group-hover:text-primary/10 transition-colors">
                    0{i + 1}
                  </div>
                  <h4 className="text-xl font-bold mb-2 text-foreground">{char.name}</h4>
                  <div className="text-sm font-semibold text-primary mb-3 font-mono">{char.role}</div>
                  {char.desc[lang] && (
                    <p className="text-sm text-muted-foreground leading-relaxed">
                      {char.desc[lang]}
                    </p>
                  )}
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* 4.5 PORTFOLIO / REAL WORK SECTION */}
        <section id="portfolio" className="snap-section px-6 py-24 md:px-12">
          <div className="max-w-6xl mx-auto w-full">
            <div className="mb-16">
              <h2 className="text-sm font-mono text-secondary tracking-widest uppercase mb-4">{t.portfolio.kicker[lang]}</h2>
              <h3 className="text-4xl md:text-5xl font-bold mb-4">{t.portfolio.title[lang]}</h3>
              <p className="text-muted-foreground max-w-xl">{t.portfolio.subtitle[lang]}</p>
            </div>

            <div className="glass-panel rounded-3xl border border-white/5 overflow-hidden grid grid-cols-1 lg:grid-cols-2">
              <a
                href="https://emuscab.entityhub.web.id/"
                target="_blank"
                rel="noopener noreferrer"
                className="relative block overflow-hidden group border-b lg:border-b-0 lg:border-r border-white/5"
              >
                <img
                  src={emuscabScreenshot}
                  alt="EMUSCAB 2026 — DPC PERADI SAI Medan"
                  className="w-full h-full object-cover object-top min-h-[280px] group-hover:scale-105 transition-transform duration-700"
                />
                <div className="absolute inset-0 bg-gradient-to-t from-black/70 via-black/10 to-transparent" />
                <div className="absolute bottom-4 left-4 flex items-center gap-2 px-3 py-1.5 rounded-full glass-panel border border-white/10 text-xs font-mono text-primary">
                  <ExternalLink className="w-3.5 h-3.5" />
                  emuscab.entityhub.web.id
                </div>
              </a>

              <div className="p-8 md:p-10 flex flex-col justify-center">
                <span className="text-xs font-mono tracking-widest text-primary uppercase mb-4">{t.portfolio.projectTag[lang]}</span>
                <h4 className="text-2xl md:text-3xl font-bold mb-2">{t.portfolio.projectTitle[lang]}</h4>
                <p className="text-sm text-muted-foreground font-mono mb-6">{t.portfolio.projectClient[lang]}</p>
                <p className="text-muted-foreground leading-relaxed mb-6">{t.portfolio.projectDesc[lang]}</p>

                <div className="flex flex-wrap gap-2 mb-8">
                  {t.portfolio.features[lang].map((feature) => (
                    <span
                      key={feature}
                      className="text-xs font-mono px-3 py-1.5 rounded-full bg-white/5 border border-white/10 text-foreground/80"
                    >
                      {feature}
                    </span>
                  ))}
                </div>

                <a
                  href="https://emuscab.entityhub.web.id/"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-2 w-fit text-sm font-semibold text-primary hover:gap-3 transition-all"
                >
                  {t.portfolio.cta[lang]}
                  <ArrowRight className="w-4 h-4" />
                </a>
              </div>
            </div>
          </div>
        </section>

        {/* 5. PESAN INTI (CORE MESSAGE) */}
        <section id="core-message" className="snap-section px-6 py-24 md:px-12 flex items-center justify-center">
          <div className="max-w-5xl mx-auto text-center">
            <div className="inline-block mb-10 p-4 rounded-full bg-secondary/10 text-secondary">
              <Cpu className="w-10 h-10" />
            </div>
            <h2 className="text-3xl md:text-5xl lg:text-6xl font-bold leading-tight md:leading-tight mb-12">
              {t.coreMessage.title1[lang]} <span className="text-gradient">{t.coreMessage.titleHighlight[lang]}</span> {t.coreMessage.title2[lang]}
            </h2>
            <div className="max-w-3xl mx-auto space-y-6 text-lg md:text-xl text-muted-foreground leading-relaxed font-light">
              <p>{t.coreMessage.p1[lang]}</p>
              <p className="p-6 glass-panel rounded-2xl border-white/5 text-foreground/80 italic">
                {t.coreMessage.p2[lang]}
              </p>
              <p>
                {t.coreMessage.p3pre[lang]}
                <strong className="text-foreground">{t.coreMessage.p3strong[lang]}</strong>
              </p>
            </div>
          </div>
        </section>

        {/* 6. CLOSING MANIFESTO */}
        <section id="manifesto" className="snap-section px-6 py-24 md:px-12 bg-gradient-to-b from-transparent to-primary/10">
          <div className="max-w-4xl mx-auto w-full text-center">
            <div className="w-px h-24 bg-gradient-to-b from-transparent to-primary mx-auto mb-12"></div>

            <h2 className="text-3xl md:text-5xl font-bold leading-relaxed mb-12">
              {t.manifesto.title1[lang]} <br className="hidden md:block" />
              {t.manifesto.title2co[lang]}{" "}
              <span className="text-primary border-b-4 border-primary pb-1">{t.manifesto.coexist[lang]}</span>."
            </h2>

            <p className="text-xl md:text-3xl text-muted-foreground font-light leading-relaxed max-w-3xl mx-auto">
              {t.manifesto.body[lang]}
            </p>

            <div className="w-px h-24 bg-gradient-to-t from-transparent to-primary mx-auto mt-16"></div>
          </div>
        </section>

        {/* 7. CONTACT SECTION */}
        <section id="contact" className="snap-section px-6 py-24 md:px-12 bg-black relative">
          <div className="absolute inset-0 bg-[url('https://grainy-gradients.vercel.app/noise.svg')] opacity-[0.05] mix-blend-overlay pointer-events-none"></div>

          <div className="max-w-5xl mx-auto w-full h-full flex flex-col items-center justify-center">
            <div className="text-center mb-16">
              <h2 className="text-sm font-mono text-primary tracking-widest uppercase mb-4">{t.contact.kicker[lang]}</h2>
              <h3 className="text-5xl md:text-7xl font-bold mb-6">{t.contact.title[lang]}</h3>
              <p className="text-xl text-muted-foreground max-w-xl mx-auto">
                {t.contact.subtitle[lang]}
              </p>
            </div>

            <div className="flex flex-col sm:flex-row gap-6 w-full max-w-2xl">
              <a
                href="https://wa.me/6281381925599"
                target="_blank"
                rel="noopener noreferrer"
                className="flex-1 glass-panel p-8 rounded-3xl flex flex-col items-center justify-center gap-4 hover:bg-white/5 hover:border-primary/50 transition-all group cursor-pointer border border-white/10"
              >
                <div className="w-16 h-16 rounded-full bg-primary/20 flex items-center justify-center group-hover:scale-110 transition-transform">
                  <Phone className="w-8 h-8 text-primary" />
                </div>
                <div className="text-center">
                  <div className="text-lg font-bold mb-1">{t.contact.whatsapp[lang]}</div>
                  <div className="text-muted-foreground font-mono">+6281 38192 5599</div>
                  <div className="text-primary font-semibold text-sm mt-1">Irwan, S.H.</div>
                </div>
              </a>

              <a
                href="mailto:irwan@entityhub.web.id?cc=info@entityhub.web.id,order@entityhub.web.id"
                className="flex-1 glass-panel p-8 rounded-3xl flex flex-col items-center justify-center gap-4 hover:bg-white/5 hover:border-secondary/50 transition-all group cursor-pointer border border-white/10"
              >
                <div className="w-16 h-16 rounded-full bg-secondary/20 flex items-center justify-center group-hover:scale-110 transition-transform">
                  <Mail className="w-8 h-8 text-secondary" />
                </div>
                <div className="text-center">
                  <div className="text-lg font-bold mb-1">{t.contact.email[lang]}</div>
                  <div className="text-muted-foreground font-mono">irwan@entityhub.web.id</div>
                  <div className="text-muted-foreground font-mono text-xs mt-1">info@entityhub.web.id</div>
                  <div className="text-muted-foreground font-mono text-xs">order@entityhub.web.id</div>
                </div>
              </a>
            </div>

            <div className="mt-24 text-center">
              <div className="flex items-center justify-center gap-2 font-mono text-sm text-muted-foreground mb-2">
                <div className="w-2 h-2 rounded-full bg-primary animate-pulse" />
                ENTITY HUB © 2026
              </div>
              <p className="text-xs text-white/30">
                {t.contact.footerCredit[lang]}{" "}
                <a
                  href="https://replit.com/pricing"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-primary hover:underline"
                >
                  Replit
                </a>
              </p>
              <p className="text-xs text-white/30 mt-1">{t.contact.footerRights[lang]}</p>
            </div>
          </div>
        </section>

      </div>

      <ChatWidget lang={lang} open={chatOpen} onOpenChange={setChatOpen} />
    </div>
  );
}
