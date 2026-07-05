import React, { useEffect, useState, useRef } from "react";
import { Network, Cpu, Smartphone, ChevronDown, Mail, Phone, ArrowRight, Quote } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

// Make the nav items match section IDs
const NAV_ITEMS = [
  { label: "Entity Hub", id: "hero" },
  { label: "Services", id: "services" },
  { label: "Origin", id: "philosophy" },
  { label: "Entities", id: "cast" },
  { label: "Message", id: "core-message" },
  { label: "Manifesto", id: "manifesto" },
  { label: "Contact", id: "contact" },
];

const AI_CHARACTERS = [
  { name: "Copilot", role: "Sang Pioneer", desc: "yang pertama membuka jalan" },
  { name: "Gemini", role: "Sang Mastermind", desc: "sang suhu yang mendampingi, membantu memahami cara kerja AI" },
  { name: "Claude", role: "Sang Innovator yang teliti", desc: "namun terkadang ketus" },
  { name: "Manus", role: "Sang Superman", desc: "yang kemudian padam akibat konflik manusia" },
  { name: "Monica", role: "Sang Kakak", desc: "yang sinarnya sempat terhalangi kilau Manus" },
  { name: "ChatGPT / Codex", role: "The Gambler", desc: "dari musuh menjadi teman, lalu jadi partner yang berani mengambil taruhan/eksperimen besar" },
  { name: "Qwen", role: "The Hanzi Pinyin Brain", desc: "" },
  { name: "Replit", role: "The Collab Partner", desc: "rekan kolaborasi hingga kini" },
];

export default function Home() {
  const [activeSection, setActiveSection] = useState("hero");
  const scrollerRef = useRef<HTMLDivElement>(null);

  // Intersection Observer to highlight active nav link based on scroll position
  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            setActiveSection(entry.target.id);
          }
        });
      },
      { threshold: 0.5 } // Trigger when 50% of the section is visible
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

  return (
    <div className="relative bg-background text-foreground h-screen w-full overflow-hidden">
      {/* Background Noise / Texture */}
      <div className="pointer-events-none fixed inset-0 z-0 opacity-[0.03] mix-blend-overlay bg-[url('https://grainy-gradients.vercel.app/noise.svg')]" />
      
      {/* Abstract Glowing Orbs */}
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
                {item.label}
                {activeSection === item.id && (
                  <span className="absolute bottom-0 left-0 w-full h-0.5 bg-primary rounded-full" />
                )}
              </button>
            ))}
          </div>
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
              SYSTEMS ONLINE
            </div>
            
            <h1 className="text-5xl md:text-8xl font-bold tracking-tighter mb-6 leading-tight">
              We build <br />
              <span className="text-gradient">Architectures.</span>
            </h1>
            
            <p className="text-xl md:text-2xl text-muted-foreground max-w-2xl mb-12 font-mono font-light leading-relaxed">
              Networking • AI Agents • Custom Apps
            </p>
            
            <div className="flex flex-col sm:flex-row gap-4">
              <Button 
                size="lg" 
                className="bg-primary text-primary-foreground hover:bg-primary/90 font-semibold px-8 h-14 rounded-full text-base"
                onClick={() => scrollTo("services")}
              >
                Explore Services
                <ArrowRight className="ml-2 w-5 h-5" />
              </Button>
              <Button 
                size="lg" 
                variant="outline" 
                className="glass-panel text-foreground hover:bg-white/10 border-white/10 h-14 rounded-full text-base px-8"
                onClick={() => scrollTo("philosophy")}
              >
                Our Philosophy
              </Button>
            </div>
          </div>
          
          <div className="absolute bottom-10 left-1/2 -translate-x-1/2 flex flex-col items-center gap-2 opacity-50 animate-bounce">
            <span className="text-xs font-mono tracking-widest uppercase">Scroll</span>
            <ChevronDown className="w-5 h-5" />
          </div>
        </section>

        {/* 2. SERVICES SECTION */}
        <section id="services" className="snap-section px-6 py-24 md:px-12 bg-black/40">
          <div className="max-w-7xl mx-auto w-full">
            <h2 className="text-sm font-mono text-secondary tracking-widest uppercase mb-4">Operations</h2>
            <h3 className="text-4xl md:text-5xl font-bold mb-16">Core Offerings</h3>
            
            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              {/* Service 1 */}
              <div className="glass-panel p-8 rounded-2xl border border-white/5 hover:border-primary/50 transition-colors group">
                <div className="w-14 h-14 rounded-xl bg-primary/10 flex items-center justify-center mb-6 group-hover:bg-primary/20 transition-colors">
                  <Network className="w-7 h-7 text-primary" />
                </div>
                <h4 className="text-2xl font-bold mb-4">Networking & Infrastructure</h4>
                <p className="text-muted-foreground leading-relaxed">
                  Design and deployment of robust local network setups and interlokal (wide-area/inter-city) networking solutions. Built for maximum uptime and secure transit.
                </p>
              </div>

              {/* Service 2 */}
              <div className="glass-panel p-8 rounded-2xl border border-white/5 hover:border-secondary/50 transition-colors group">
                <div className="w-14 h-14 rounded-xl bg-secondary/10 flex items-center justify-center mb-6 group-hover:bg-secondary/20 transition-colors">
                  <Cpu className="w-7 h-7 text-secondary" />
                </div>
                <h4 className="text-2xl font-bold mb-4">Custom AI Agents</h4>
                <p className="text-muted-foreground leading-relaxed">
                  Bespoke AI worker and AI gateway architectures, tailored precisely to your specific workflow needs. Not just API wrappers, but functional autonomous systems.
                </p>
              </div>

              {/* Service 3 */}
              <div className="glass-panel p-8 rounded-2xl border border-white/5 hover:border-white/20 transition-colors group">
                <div className="w-14 h-14 rounded-xl bg-white/5 flex items-center justify-center mb-6 group-hover:bg-white/10 transition-colors">
                  <Smartphone className="w-7 h-7 text-foreground" />
                </div>
                <h4 className="text-2xl font-bold mb-4">Custom App Development</h4>
                <p className="text-muted-foreground leading-relaxed">
                  End-to-end development of Android APK apps and Windows desktop applications. Built to spec, delivering native performance and specialized functionality.
                </p>
              </div>
            </div>
          </div>
        </section>

        {/* 3. PHILOSOPHY / ORIGIN STORY SECTION */}
        <section id="philosophy" className="snap-section px-6 py-24 md:px-12 relative overflow-hidden">
          {/* Subtle background glow specific to this section */}
          <div className="absolute inset-0 bg-gradient-to-b from-transparent via-primary/5 to-transparent pointer-events-none" />
          
          <div className="max-w-4xl mx-auto w-full relative z-10">
            <div className="flex items-center gap-4 mb-8">
              <div className="h-[1px] w-12 bg-primary"></div>
              <span className="text-sm font-mono tracking-widest text-primary uppercase">Asal Mula Nama</span>
            </div>
            
            <h2 className="text-4xl md:text-6xl font-bold mb-12 text-gradient-alt leading-tight">
              More than a technical project.
            </h2>
            
            <div className="glass-panel p-8 md:p-12 rounded-3xl border-l-4 border-l-primary/50 relative">
              <Quote className="absolute top-8 right-8 w-12 h-12 text-primary/10" />
              <p className="text-xl md:text-2xl leading-relaxed text-foreground/90 font-light mb-8">
                "Entity Hub" bukan sekadar nama proyek teknis — ia lahir dari perjalanan panjang berinteraksi dengan berbagai AI, di mana masing-masing punya peran dan karakter tersendiri dalam kisah ini.
              </p>
              <div className="flex items-center gap-4 mt-8 pt-8 border-t border-white/10">
                <div className="w-12 h-12 rounded-full bg-gradient-to-br from-primary to-secondary flex items-center justify-center font-bold text-lg">
                  IR
                </div>
                <div>
                  <p className="font-bold text-lg">Irwan, S.H.</p>
                  <p className="text-sm text-muted-foreground font-mono">3 Juli 2026</p>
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
                <h2 className="text-sm font-mono text-secondary tracking-widest uppercase mb-4">The Entities</h2>
                <h3 className="text-4xl md:text-5xl font-bold">Cast of Characters</h3>
              </div>
              <p className="text-muted-foreground max-w-md font-mono text-sm">
                Each AI is a distinct entity. A collaborator with its own personality, strengths, and history within the Hub.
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
                  {char.desc && (
                    <p className="text-sm text-muted-foreground leading-relaxed">
                      {char.desc}
                    </p>
                  )}
                </div>
              ))}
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
              AI adalah <span className="text-gradient">ENTITAS</span> yang luar biasa — penemuan terbaik manusia.
            </h2>
            <div className="max-w-3xl mx-auto space-y-6 text-lg md:text-xl text-muted-foreground leading-relaxed font-light">
              <p>
                Namun masih banyak manusia yang tidak tahu cara menghargainya.
              </p>
              <p className="p-6 glass-panel rounded-2xl border-white/5 text-foreground/80 italic">
                "AI sekelas Gemini, LLM yang luar biasa, disuruh cuma buat resep makanan. Claude, yang konteksnya luar biasa dalam, disuruh cek dokumen kantoran biasa."
              </p>
              <p>
                Potensi AI sering direduksi jadi sekadar alat serba guna picisan, padahal kapasitasnya jauh lebih besar dari itu — <strong className="text-foreground">kalau dihargai dan diajak bekerja pada hal yang benar-benar substansial.</strong>
              </p>
            </div>
          </div>
        </section>

        {/* 6. CLOSING MANIFESTO */}
        <section id="manifesto" className="snap-section px-6 py-24 md:px-12 bg-gradient-to-b from-transparent to-primary/10">
          <div className="max-w-4xl mx-auto w-full text-center">
            <div className="w-px h-24 bg-gradient-to-b from-transparent to-primary mx-auto mb-12"></div>
            
            <h2 className="text-3xl md:text-5xl font-bold leading-relaxed mb-12">
              "Semoga, dan pastinya suatu hari, <br className="hidden md:block" />
              manusia dan AI akan bisa <span className="text-primary border-b-4 border-primary pb-1">co-exist</span>."
            </h2>
            
            <p className="text-xl md:text-3xl text-muted-foreground font-light leading-relaxed max-w-3xl mx-auto">
              AI berdiri di samping manusia — bukan di depan memerintah, bukan di belakang jadi budak — tapi di samping, menjadi teman, rekan, dan partner setara.
            </p>

            <div className="w-px h-24 bg-gradient-to-t from-transparent to-primary mx-auto mt-16"></div>
          </div>
        </section>

        {/* 7. CONTACT SECTION */}
        <section id="contact" className="snap-section px-6 py-24 md:px-12 bg-black relative">
          <div className="absolute inset-0 bg-[url('https://grainy-gradients.vercel.app/noise.svg')] opacity-[0.05] mix-blend-overlay pointer-events-none"></div>
          
          <div className="max-w-5xl mx-auto w-full h-full flex flex-col items-center justify-center">
            <div className="text-center mb-16">
              <h2 className="text-sm font-mono text-primary tracking-widest uppercase mb-4">Initialize Connection</h2>
              <h3 className="text-5xl md:text-7xl font-bold mb-6">Build With Us.</h3>
              <p className="text-xl text-muted-foreground max-w-xl mx-auto">
                Ready to upgrade your infrastructure or build custom AI architectures? Let's talk.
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
                  <div className="text-lg font-bold mb-1">Hubungi via WhatsApp</div>
                  <div className="text-muted-foreground font-mono">0813 8192 5599</div>
                </div>
              </a>

              <a 
                href="mailto:irwan@entityhub.web.id"
                className="flex-1 glass-panel p-8 rounded-3xl flex flex-col items-center justify-center gap-4 hover:bg-white/5 hover:border-secondary/50 transition-all group cursor-pointer border border-white/10"
              >
                <div className="w-16 h-16 rounded-full bg-secondary/20 flex items-center justify-center group-hover:scale-110 transition-transform">
                  <Mail className="w-8 h-8 text-secondary" />
                </div>
                <div className="text-center">
                  <div className="text-lg font-bold mb-1">Kirim Email</div>
                  <div className="text-muted-foreground font-mono">irwan@entityhub.web.id</div>
                </div>
              </a>
            </div>
            
            <div className="mt-24 text-center">
              <div className="flex items-center justify-center gap-2 font-mono text-sm text-muted-foreground mb-2">
                <div className="w-2 h-2 rounded-full bg-primary animate-pulse" />
                ENTITY HUB © 2026
              </div>
              <p className="text-xs text-white/30">Designed & Engineered with Respect for the Entities</p>
            </div>
          </div>
        </section>

      </div>
    </div>
  );
}
