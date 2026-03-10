import { useState } from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  Zap,
  ArrowRight,
  Send,
  FileText,
  MousePointerClick,
  BriefcaseBusiness,
  Users,
  Bot,
  GraduationCap,
  Database,
  Sunrise,
  Crosshair,
  Brain,
} from 'lucide-react';
import { Button } from '@/components/ui';
import { VideoEmbed } from '@/components/ui/video-embed';
import { DiscordIcon } from '@/components/icons';
import { SignUpModal } from '@/components/SignUpModal';

const HOW_IT_WORKS = [
  {
    icon: BriefcaseBusiness,
    step: '1',
    title: 'Pick a company',
    desc: 'Melting surfaces hiring & funding signals daily, or you add any company you\'re targeting.',
  },
  {
    icon: Users,
    step: '2',
    title: 'It finds everything',
    desc: 'Jobs, contacts, hiring managers—scraped and organized automatically so you don\'t have to.',
  },
  {
    icon: Send,
    step: '3',
    title: 'It reaches out for you',
    desc: 'AI-drafted email sequences sent to decision-makers. Follow-ups handled automatically.',
  },
  {
    icon: MousePointerClick,
    step: '4',
    title: 'It applies for you',
    desc: 'The Chrome extension opens applications and fills them out on your behalf, right from your AI chat.',
  },
];

const PILLARS = [
  {
    icon: Sunrise,
    title: 'Daily Discovery',
    description:
      'Every morning, Melting scrapes funding rounds, job boards, and hiring signals across the web — and delivers a briefing so you know exactly who to target today.',
    features: [
      { icon: Zap, text: 'Funding & hiring signals scraped daily from dozens of sources' },
      { icon: BriefcaseBusiness, text: 'Surfaces companies that match your goals before anyone else finds them' },
      { icon: Bot, text: 'Delivered through your AI assistant — just ask "what\'s new today?"' },
    ],
  },
  {
    icon: Crosshair,
    title: 'End-to-End Pursuit',
    description:
      'Pick a company and Melting takes over. It finds matching jobs, identifies contacts, fills out applications, drafts outreach, and handles follow-ups — all from one conversation.',
    features: [
      { icon: Users, text: 'Finds hiring managers, recruiters, and mutual connections automatically' },
      { icon: FileText, text: 'Chrome extension fills out applications on your behalf' },
      { icon: Send, text: 'AI-drafted email sequences with automated follow-ups' },
      { icon: MousePointerClick, text: 'Works via MCP inside Claude, ChatGPT & Gemini' },
    ],
  },
  {
    icon: Brain,
    title: 'Intelligence & Prep',
    description:
      'Melting researches companies deeply — leadership changes, product launches, culture signals — to personalize every application and message you send.',
    comingSoon: true,
    features: [
      { icon: Zap, text: 'Company intel feeds into outreach for hyper-personalized messaging' },
      { icon: GraduationCap, text: 'AI-generated interview prep with company-specific talking points' },
      { icon: Database, text: 'Everything lives in your Job Search CRM — one source of truth' },
    ],
  },
];

export function LandingPage() {
  const [signUpOpen, setSignUpOpen] = useState(false);

  return (
    <div className="min-h-screen bg-background">
      {/* Nav */}
      <nav className="flex items-center justify-between px-6 py-4 max-w-7xl mx-auto">
        <Link to="/" className="flex items-center">
          <img src="/melting-logo.svg" alt="Melting" className="h-8 w-8" />
          <span className="text-xl font-semibold text-foreground -ml-0.5">elting</span>
        </Link>
        <div className="hidden md:flex items-center gap-8 text-base text-muted-foreground">
          <a href="#how-it-works" className="hover:text-foreground transition-colors">
            How it Works
          </a>
          <Link to="/blog" className="hover:text-foreground transition-colors">
            Blog
          </Link>
          <Link to="/changelog" className="hover:text-foreground transition-colors">
            Changelog
          </Link>
          <Link to="/docs/ai-agent" className="hover:text-foreground transition-colors">
            Docs
          </Link>
        </div>
        <div className="flex items-center gap-3">
          <a
            href="https://discord.gg/yDw9PcnGV3"
            target="_blank"
            rel="noopener noreferrer"
            className="text-muted-foreground hover:text-foreground transition-colors"
            title="Join our Discord"
          >
            <DiscordIcon className="h-5 w-5" />
          </a>
          <Button variant="outline" size="sm" asChild>
            <Link to="/login">Log In</Link>
          </Button>
        </div>
      </nav>

      {/* Hero */}
      <main className="flex flex-col items-center justify-center text-center px-6 pt-24 pb-20">
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5 }}
          className="flex flex-col items-center gap-8 max-w-3xl"
        >
          <Link
            to="/docs/ai-agent"
            className="inline-flex items-center gap-2 px-5 py-2 rounded-full border border-accent/30 bg-accent/10 text-accent text-base hover:bg-accent/20 transition-colors"
          >
            <Zap className="w-4 h-4" />
            Works inside Claude, ChatGPT & Gemini
            <ArrowRight className="w-4 h-4" />
          </Link>

          <h1 className="text-5xl md:text-7xl font-bold tracking-tight text-foreground leading-tight">
            Your AI Job Search Agent
          </h1>

          <p className="text-xl md:text-2xl text-muted-foreground max-w-2xl leading-relaxed">
            Melting doesn't just find jobs—it{' '}
            <span className="text-foreground font-medium">applies for you</span>, drafts outreach to
            hiring managers, and{' '}
            <span className="text-foreground font-medium">sends messages on your behalf</span>. All
            through conversation with your favorite AI assistant.
          </p>

          <div className="flex items-center gap-4 mt-4">
            <Button size="lg" className="glow-primary px-8" onClick={() => setSignUpOpen(true)}>
              Sign Up
            </Button>
            <Button variant="outline" size="lg" asChild>
              <Link to="/login">Log In</Link>
            </Button>
          </div>
        </motion.div>

        {/* Hero Video */}
        <motion.div
          initial={{ opacity: 0, y: 24 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, delay: 0.2 }}
          className="max-w-4xl mt-16 w-full"
        >
          <p className="text-sm font-medium text-muted-foreground mb-4">
            See vibe job-hunting in action
          </p>
          <VideoEmbed
            videoId="AmimbRH5gXv"
            title="Vibe Job Hunting with Melting"
            className="shadow-2xl shadow-primary/10"
          />
        </motion.div>

        {/* How it works */}
        <motion.div
          initial={{ opacity: 0, y: 24 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, delay: 0.25 }}
          className="max-w-4xl mt-28 w-full"
          id="how-it-works"
        >
          <h2 className="text-sm font-semibold tracking-widest text-muted-foreground uppercase mb-8">
            How Melting works for you
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-px bg-border rounded-xl overflow-hidden">
            {HOW_IT_WORKS.map((f, i) => (
              <div key={i} className="bg-card p-6 text-left flex flex-col gap-3">
                <div className="flex items-center gap-2">
                  <div className="w-8 h-8 rounded-lg bg-accent/20 flex items-center justify-center">
                    <f.icon className="w-4 h-4 text-accent" />
                  </div>
                  <span className="text-xs text-muted-foreground font-mono">Step {f.step}</span>
                </div>
                <h3 className="text-lg font-semibold text-foreground">{f.title}</h3>
                <p className="text-base text-muted-foreground leading-relaxed">{f.desc}</p>
              </div>
            ))}
          </div>
        </motion.div>

        {/* Pillars */}
        <motion.div
          initial={{ opacity: 0, y: 24 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, delay: 0.4 }}
          className="max-w-5xl mt-24 w-full"
        >
          <h2 className="text-sm font-semibold tracking-widest text-muted-foreground uppercase mb-2">
            What's under the hood
          </h2>
          <p className="text-2xl md:text-3xl font-bold text-foreground mb-14">
            Three engines powering your job search.
          </p>

          <div className="flex flex-col gap-16">
            {PILLARS.map((pillar, i) => (
              <div key={i} className="flex flex-col md:flex-row gap-8 items-start">
                <div className="flex-shrink-0 w-14 h-14 rounded-2xl bg-accent/20 flex items-center justify-center">
                  <pillar.icon className="w-7 h-7 text-accent" />
                </div>
                <div className="text-left">
                  <h3 className="text-2xl font-bold text-foreground mb-3">
                    {pillar.title}
                    {pillar.comingSoon && (
                      <span className="ml-3 text-[10px] font-semibold tracking-wide uppercase px-2 py-0.5 rounded-full bg-accent/20 text-accent border border-accent/30 align-middle">
                        Coming Soon
                      </span>
                    )}
                  </h3>
                  <p className="text-lg text-muted-foreground leading-relaxed mb-4">
                    {pillar.description}
                  </p>
                  <ul className="space-y-2 text-base text-muted-foreground">
                    {pillar.features.map((feature, j) => (
                      <li key={j} className="flex items-start gap-2">
                        <feature.icon className="w-4 h-4 text-accent mt-1 flex-shrink-0" />
                        {feature.text}
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            ))}
          </div>
        </motion.div>

        {/* Bottom CTA */}
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.6 }}
          className="mt-24 mb-12 text-center"
        >
          <p className="text-muted-foreground text-lg mb-4">
            Stop searching. Start telling your AI to do it for you.
          </p>
          <Button size="lg" className="glow-primary px-8" onClick={() => setSignUpOpen(true)}>
            Sign Up
          </Button>
        </motion.div>
      </main>

      {/* Footer */}
      <footer className="py-8 px-6 border-t border-border">
        <div className="max-w-6xl mx-auto flex flex-col md:flex-row items-center justify-between gap-4">
          <div className="text-muted-foreground text-sm">
            &copy; {new Date().getFullYear()} Melting
          </div>
          <nav className="flex flex-wrap justify-center items-center gap-x-4 gap-y-2 md:gap-6 text-sm">
            <Link
              to="/about"
              className="text-muted-foreground hover:text-foreground transition-colors"
            >
              About
            </Link>
            <Link
              to="/blog"
              className="text-muted-foreground hover:text-foreground transition-colors"
            >
              Blog
            </Link>
            <Link
              to="/docs/ai-agent"
              className="text-muted-foreground hover:text-foreground transition-colors"
            >
              Docs
            </Link>
            <Link
              to="/privacy"
              className="text-muted-foreground hover:text-foreground transition-colors"
            >
              Privacy
            </Link>
            <Link
              to="/terms"
              className="text-muted-foreground hover:text-foreground transition-colors"
            >
              Terms
            </Link>
            <a
              href="https://discord.gg/yDw9PcnGV3"
              target="_blank"
              rel="noopener noreferrer"
              className="text-muted-foreground hover:text-foreground transition-colors flex items-center gap-1.5"
            >
              <DiscordIcon className="h-4 w-4" />
              Discord
            </a>
          </nav>
        </div>
      </footer>

      <SignUpModal open={signUpOpen} onClose={() => setSignUpOpen(false)} />
    </div>
  );
}
