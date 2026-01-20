import { Link } from 'react-router-dom';
import { Button } from '@/components/ui';
import { ArrowLeft, Mail, Linkedin, Github } from 'lucide-react';

// Discord icon - lucide-react doesn't include it
function DiscordIcon({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="currentColor">
      <path d="M20.317 4.37a19.791 19.791 0 0 0-4.885-1.515.074.074 0 0 0-.079.037c-.21.375-.444.864-.608 1.25a18.27 18.27 0 0 0-5.487 0 12.64 12.64 0 0 0-.617-1.25.077.077 0 0 0-.079-.037A19.736 19.736 0 0 0 3.677 4.37a.07.07 0 0 0-.032.027C.533 9.046-.32 13.58.099 18.057a.082.082 0 0 0 .031.057 19.9 19.9 0 0 0 5.993 3.03.078.078 0 0 0 .084-.028 14.09 14.09 0 0 0 1.226-1.994.076.076 0 0 0-.041-.106 13.107 13.107 0 0 1-1.872-.892.077.077 0 0 1-.008-.128 10.2 10.2 0 0 0 .372-.292.074.074 0 0 1 .077-.01c3.928 1.793 8.18 1.793 12.062 0a.074.074 0 0 1 .078.01c.12.098.246.198.373.292a.077.077 0 0 1-.006.127 12.299 12.299 0 0 1-1.873.892.077.077 0 0 0-.041.107c.36.698.772 1.362 1.225 1.993a.076.076 0 0 0 .084.028 19.839 19.839 0 0 0 6.002-3.03.077.077 0 0 0 .032-.054c.5-5.177-.838-9.674-3.549-13.66a.061.061 0 0 0-.031-.03zM8.02 15.33c-1.183 0-2.157-1.085-2.157-2.419 0-1.333.956-2.419 2.157-2.419 1.21 0 2.176 1.096 2.157 2.42 0 1.333-.956 2.418-2.157 2.418zm7.975 0c-1.183 0-2.157-1.085-2.157-2.419 0-1.333.955-2.419 2.157-2.419 1.21 0 2.176 1.096 2.157 2.42 0 1.333-.946 2.418-2.157 2.418z" />
    </svg>
  );
}

export function AboutPage() {
  return (
    <div className="min-h-screen bg-background">
      {/* Header */}
      <header className="border-b border-border">
        <div className="max-w-4xl mx-auto px-6 py-4 flex items-center justify-between">
          <Link to="/" className="flex items-center">
            <img src="/melting-logo.svg" alt="Melting" className="h-8 w-8" />
            <span className="text-xl font-semibold text-primary -ml-0.5">elting</span>
          </Link>
          <div className="flex items-center gap-6">
            <Link
              to="/blog"
              className="text-sm font-medium text-secondary hover:text-primary transition-colors"
            >
              Blog
            </Link>
            <Link
              to="/docs/mcp"
              className="text-sm font-medium text-secondary hover:text-primary transition-colors"
            >
              Docs
            </Link>
            <Button asChild>
              <Link to="/login">Log In</Link>
            </Button>
          </div>
        </div>
      </header>

      {/* Content */}
      <main className="max-w-4xl mx-auto px-6 py-12">
        <Link
          to="/"
          className="inline-flex items-center gap-2 text-sm text-secondary hover:text-primary transition-colors mb-8"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Home
        </Link>

        {/* Mission Section */}
        <section className="mb-16">
          <h1 className="text-3xl font-bold text-primary mb-6">About Melting</h1>
          <div className="space-y-4 text-primary/80 text-base leading-relaxed">
            <p className="text-lg">
              Melting is a job search agent and AI career coach that works directly inside the AI chat tools you already use—like ChatGPT, Claude, or Gemini.
            </p>
            <p>
              If companies across every industry are using AI to automate expensive manual work, job seekers should have access to the same leverage. The productivity gains are real—time saved on admin work is time you can spend developing skills, prepping for interviews, building projects, or just making ends meet.
            </p>
            <p>
              While most AI development focuses on enterprise software, someone needs to build tools for everyday people. Melting is the beginning of this initiative.
            </p>
          </div>
        </section>

        {/* Founder Section */}
        <section className="mb-16">
          <h2 className="text-2xl font-semibold text-primary mb-8">Meet the Founder</h2>
          <div className="flex flex-col md:flex-row gap-8 items-start">
            <img
              src="/prof_pic.png"
              alt="Davis Cohen"
              className="w-48 h-48 rounded-lg object-cover object-top border border-border"
            />
            <div className="flex-1">
              <h3 className="text-xl font-semibold text-primary mb-2">Davis Cohen</h3>
              <p className="text-accent mb-4">Founder & Developer</p>
              <div className="space-y-4 text-primary/80 text-base leading-relaxed">
                <p>
                  In March 2025, I was job searching. My daily workflow involved managing a Google Sheet of target companies, tracking contacts with emails, LinkedIn URLs, and outreach status—for over 150 companies. It was tedious, tiring, and slow.
                </p>
                <p>
                  I hated the idea of losing track of where things stood. I wanted to know at any moment: What's my status at Google? Has anyone replied? How many applications are still pending? Which leads have gone cold?
                </p>
                <p>
                  This is exactly what Melting solves.
                </p>
                <p>
                  I spend 12–16 hours a day maintaining the codebase, improving the product, and adding more features. I'm looking for people to help me get Melting into more hands, fellow developers to build with me, and advice from those who've done this before.
                </p>
              </div>

              {/* Contact Links */}
              <div className="flex items-center gap-4 mt-6">
                <a
                  href="mailto:davis0melting@gmail.com"
                  className="flex items-center gap-2 px-4 py-2 rounded-lg border border-border bg-surface hover:border-accent/50 transition-colors text-secondary hover:text-primary"
                >
                  <Mail className="h-4 w-4" />
                  <span className="text-sm">Email</span>
                </a>
                <a
                  href="https://www.linkedin.com/in/davis-cohen/"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex items-center gap-2 px-4 py-2 rounded-lg border border-border bg-surface hover:border-accent/50 transition-colors text-secondary hover:text-primary"
                >
                  <Linkedin className="h-4 w-4" />
                  <span className="text-sm">LinkedIn</span>
                </a>
                <a
                  href="https://github.com/davis-cohen-3"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex items-center gap-2 px-4 py-2 rounded-lg border border-border bg-surface hover:border-accent/50 transition-colors text-secondary hover:text-primary"
                >
                  <Github className="h-4 w-4" />
                  <span className="text-sm">GitHub</span>
                </a>
                <a
                  href="https://discord.gg/yDw9PcnGV3"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex items-center gap-2 px-4 py-2 rounded-lg border border-border bg-surface hover:border-accent/50 transition-colors text-secondary hover:text-primary"
                >
                  <DiscordIcon className="h-4 w-4" />
                  <span className="text-sm">Discord</span>
                </a>
              </div>
            </div>
          </div>
        </section>

        {/* Read More */}
        <section className="p-6 rounded-lg border border-border bg-surface">
          <h3 className="text-lg font-semibold text-primary mb-2">Want to learn more?</h3>
          <p className="text-secondary mb-4">
            Read my full story on why I built Melting and what's next.
          </p>
          <div className="flex gap-3">
            <Button asChild>
              <Link to="/blog/the-future-of-job-hunting">Read the Blog Post</Link>
            </Button>
            <Button variant="outline" asChild>
              <a
                href="https://medium.com/@daviscohen090"
                target="_blank"
                rel="noopener noreferrer"
              >
                Follow on Medium
              </a>
            </Button>
          </div>
        </section>
      </main>

      {/* Footer */}
      <footer className="py-8 px-6 border-t border-border mt-auto">
        <div className="max-w-4xl mx-auto flex flex-col md:flex-row items-center justify-between gap-4">
          <div className="text-secondary text-sm">
            &copy; {new Date().getFullYear()} Melting
          </div>
          <nav className="flex flex-wrap justify-center items-center gap-x-4 gap-y-2 md:gap-6 text-sm">
            <Link to="/about" className="text-secondary hover:text-primary transition-colors">
              About
            </Link>
            <Link to="/blog" className="text-secondary hover:text-primary transition-colors">
              Blog
            </Link>
            <Link to="/docs/mcp" className="text-secondary hover:text-primary transition-colors">
              Docs
            </Link>
            <Link to="/privacy" className="text-secondary hover:text-primary transition-colors">
              Privacy
            </Link>
            <Link to="/terms" className="text-secondary hover:text-primary transition-colors">
              Terms
            </Link>
            <a
              href="https://discord.gg/yDw9PcnGV3"
              target="_blank"
              rel="noopener noreferrer"
              className="text-secondary hover:text-primary transition-colors flex items-center gap-1.5"
            >
              <DiscordIcon className="h-4 w-4" />
              Discord
            </a>
          </nav>
        </div>
      </footer>
    </div>
  );
}
