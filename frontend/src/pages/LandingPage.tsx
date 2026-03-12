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
  Clock,
  CheckCircle2,
  MessageSquare,
} from 'lucide-react';
import { Button } from '@/components/ui';
import { VideoEmbed } from '@/components/ui/video-embed';
import { DiscordIcon } from '@/components/icons';
import { SignUpModal } from '@/components/SignUpModal';

const HOW_IT_WORKS = [
  {
    icon: BriefcaseBusiness,
    step: '1',
    title: 'Tell it where you want to work',
    desc: '"I\'m interested in Stripe" — that\'s all it takes. Melting finds open roles, hiring managers, and their contact info.',
  },
  {
    icon: Users,
    step: '2',
    title: 'It builds your target list',
    desc: 'Jobs, contacts, recruiters — scraped and organized so you never have to dig through LinkedIn again.',
  },
  {
    icon: Send,
    step: '3',
    title: 'It writes and sends outreach',
    desc: 'Personalized emails to decision-makers, drafted and sent on your behalf. Follow-ups handled automatically.',
  },
  {
    icon: MousePointerClick,
    step: '4',
    title: 'It fills out your applications',
    desc: 'A Chrome extension opens each application form and fills it out for you — tailored resume and all.',
  },
];

const PILLARS = [
  {
    icon: Sunrise,
    title: 'Never miss an opportunity',
    description:
      'Every morning, Melting scans funding rounds, job boards, and hiring signals across the web — then tells you exactly which companies to target today.',
    features: [
      { icon: Zap, text: 'Fresh hiring and funding signals delivered daily from dozens of sources' },
      { icon: BriefcaseBusiness, text: 'Finds companies that match your goals before anyone else spots them' },
      { icon: Bot, text: 'Just ask "what\'s new today?" and get a personalized briefing' },
    ],
  },
  {
    icon: Crosshair,
    title: 'Go from interested to applied in one conversation',
    description:
      'Pick a company and Melting handles the rest — finding matching jobs, identifying contacts, submitting applications, and following up — all from one chat.',
    features: [
      { icon: Users, text: 'Finds hiring managers, recruiters, and mutual connections automatically' },
      { icon: FileText, text: 'Fills out application forms on your behalf with a tailored resume' },
      { icon: Send, text: 'Writes and sends email sequences with automated follow-ups' },
      { icon: MessageSquare, text: 'Works through ChatGPT, Claude, or Gemini — whichever you prefer' },
    ],
  },
  {
    icon: Brain,
    title: 'Show up to every interview prepared',
    description:
      'Melting researches companies deeply — leadership changes, product launches, culture signals — to personalize every application and prep you for conversations.',
    comingSoon: true,
    features: [
      { icon: Zap, text: 'Company research feeds into your outreach for hyper-personalized messaging' },
      { icon: GraduationCap, text: 'Interview prep with company-specific talking points and questions' },
      { icon: Database, text: 'Everything lives in one place — your personal job search CRM' },
    ],
  },
];

const BEFORE_AFTER = [
  {
    before: 'Spend 3+ hours/day searching and applying',
    after: '15 minutes reviewing what Melting did for you',
  },
  {
    before: 'Copy-paste the same cover letter everywhere',
    after: 'Every application tailored to the role automatically',
  },
  {
    before: 'Forget to follow up with contacts',
    after: 'Automated follow-up sequences that run on schedule',
  },
  {
    before: 'Miss great roles because you didn\'t see them in time',
    after: 'Daily alerts on new jobs and funding signals',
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
            <MessageSquare className="w-4 h-4" />
            Just chat to job search — works with ChatGPT, Claude & Gemini
            <ArrowRight className="w-4 h-4" />
          </Link>

          <h1 className="text-5xl md:text-7xl font-bold tracking-tight text-foreground leading-tight">
            Land more interviews,
            <br />
            <span className="text-accent">without the grind</span>
          </h1>

          <p className="text-xl md:text-2xl text-muted-foreground max-w-2xl leading-relaxed">
            Melting finds jobs you'd love, reaches out to hiring managers, and submits
            applications —{' '}
            <span className="text-foreground font-medium">
              so you can focus on prepping for interviews, not filling out forms
            </span>.
          </p>

          <div className="flex flex-col items-center gap-3 mt-4">
            <div className="flex items-center gap-4">
              <Button size="lg" className="glow-primary px-8" onClick={() => setSignUpOpen(true)}>
                Get Started Free
              </Button>
              <Button variant="outline" size="lg" asChild>
                <Link to="/login">Log In</Link>
              </Button>
            </div>
            <p className="text-sm text-muted-foreground">No credit card required</p>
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
            Watch: apply to 5 jobs in under 10 minutes
          </p>
          <VideoEmbed
            videoId="AmimbRH5gXv"
            title="Job search on autopilot with Melting"
            className="shadow-2xl shadow-primary/10"
          />
        </motion.div>

        {/* Before / After */}
        <motion.div
          initial={{ opacity: 0, y: 24 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, delay: 0.2 }}
          className="max-w-4xl mt-28 w-full"
        >
          <h2 className="text-sm font-semibold tracking-widest text-muted-foreground uppercase mb-2">
            The difference
          </h2>
          <p className="text-2xl md:text-3xl font-bold text-foreground mb-10">
            What your job search looks like with Melting
          </p>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-px bg-border rounded-xl overflow-hidden">
            <div className="bg-card p-6">
              <div className="flex items-center gap-2 mb-5">
                <Clock className="w-5 h-5 text-error" />
                <span className="text-base font-semibold text-error">Without Melting</span>
              </div>
              <ul className="space-y-4">
                {BEFORE_AFTER.map((item, i) => (
                  <li key={i} className="flex items-start gap-3 text-base text-muted-foreground">
                    <span className="text-error mt-0.5">✕</span>
                    {item.before}
                  </li>
                ))}
              </ul>
            </div>
            <div className="bg-card p-6">
              <div className="flex items-center gap-2 mb-5">
                <CheckCircle2 className="w-5 h-5 text-success" />
                <span className="text-base font-semibold text-success">With Melting</span>
              </div>
              <ul className="space-y-4">
                {BEFORE_AFTER.map((item, i) => (
                  <li key={i} className="flex items-start gap-3 text-base text-muted-foreground">
                    <CheckCircle2 className="w-4 h-4 text-success mt-0.5 flex-shrink-0" />
                    {item.after}
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </motion.div>

        {/* How it works */}
        <motion.div
          initial={{ opacity: 0, y: 24 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, delay: 0.25 }}
          className="max-w-4xl mt-28 w-full"
          id="how-it-works"
        >
          <h2 className="text-sm font-semibold tracking-widest text-muted-foreground uppercase mb-2">
            How it works
          </h2>
          <p className="text-2xl md:text-3xl font-bold text-foreground mb-10">
            Four steps. One conversation. Done.
          </p>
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
            What you get
          </h2>
          <p className="text-2xl md:text-3xl font-bold text-foreground mb-14">
            Three ways Melting works for you.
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

        {/* FAQ */}
        <motion.div
          initial={{ opacity: 0, y: 24 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, delay: 0.5 }}
          className="max-w-3xl mt-24 w-full"
        >
          <h2 className="text-sm font-semibold tracking-widest text-muted-foreground uppercase mb-2">
            Common questions
          </h2>
          <p className="text-2xl md:text-3xl font-bold text-foreground mb-10">
            Everything you need to know
          </p>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6 text-left">
            {[
              {
                q: 'Is it free?',
                a: 'Yes — Melting is free to get started. Sign up and start your first application today.',
              },
              {
                q: 'Do I need to know anything about AI?',
                a: 'Not at all. If you can type a message, you can use Melting. It works through a simple chat interface.',
              },
              {
                q: 'Will companies know I used this?',
                a: 'No. Your applications and outreach look completely natural — written and personalized to each company.',
              },
              {
                q: 'What AI tools does it work with?',
                a: 'Melting works inside ChatGPT, Claude, and Gemini. Use whichever one you already have.',
              },
            ].map((faq, i) => (
              <div key={i} className="bg-card border border-border rounded-xl p-5">
                <h3 className="text-base font-semibold text-foreground mb-2">{faq.q}</h3>
                <p className="text-base text-muted-foreground leading-relaxed">{faq.a}</p>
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
          <p className="text-2xl font-bold text-foreground mb-2">
            Ready to stop grinding and start landing?
          </p>
          <p className="text-muted-foreground text-lg mb-6">
            Start your first application in under 5 minutes.
          </p>
          <Button size="lg" className="glow-primary px-8" onClick={() => setSignUpOpen(true)}>
            Get Started Free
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
