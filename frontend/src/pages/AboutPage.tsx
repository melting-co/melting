import { Link } from 'react-router-dom';
import { Button } from '@/components/ui';
import { ArrowLeft, Mail, Linkedin, Github } from 'lucide-react';
import { PublicLayout } from '@/components/layout';
import { DiscordIcon } from '@/components/icons';

export function AboutPage() {
  return (
    <PublicLayout>
      <div className="max-w-4xl mx-auto px-6 py-12">
        <Link
          to="/"
          className="inline-flex items-center gap-2 text-sm text-muted-foreground hover:text-foreground transition-colors mb-8"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Home
        </Link>

        {/* Mission Section */}
        <section className="mb-16">
          <h1 className="text-3xl font-bold text-foreground mb-6">About Melting</h1>
          <div className="space-y-4 text-foreground/80 text-base leading-relaxed">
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
          <h2 className="text-2xl font-semibold text-foreground mb-8">Meet the Founder</h2>
          <div className="flex flex-col md:flex-row gap-8 items-start">
            <img
              src="/prof_pic.png"
              alt="Davis Cohen"
              className="w-48 h-48 rounded-lg object-cover object-top border border-border"
            />
            <div className="flex-1">
              <h3 className="text-xl font-semibold text-foreground mb-2">Davis Cohen</h3>
              <p className="text-accent mb-4">Founder & Developer</p>
              <div className="space-y-4 text-foreground/80 text-base leading-relaxed">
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
                  href="mailto:davis@melting.live"
                  className="flex items-center gap-2 px-4 py-2 rounded-lg border border-border bg-surface hover:border-accent/50 transition-colors text-muted-foreground hover:text-foreground"
                >
                  <Mail className="h-4 w-4" />
                  <span className="text-sm">Email</span>
                </a>
                <a
                  href="https://www.linkedin.com/in/davis-cohen/"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex items-center gap-2 px-4 py-2 rounded-lg border border-border bg-surface hover:border-accent/50 transition-colors text-muted-foreground hover:text-foreground"
                >
                  <Linkedin className="h-4 w-4" />
                  <span className="text-sm">LinkedIn</span>
                </a>
                <a
                  href="https://github.com/davis-cohen-3"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex items-center gap-2 px-4 py-2 rounded-lg border border-border bg-surface hover:border-accent/50 transition-colors text-muted-foreground hover:text-foreground"
                >
                  <Github className="h-4 w-4" />
                  <span className="text-sm">GitHub</span>
                </a>
                <a
                  href="https://discord.gg/yDw9PcnGV3"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex items-center gap-2 px-4 py-2 rounded-lg border border-border bg-surface hover:border-accent/50 transition-colors text-muted-foreground hover:text-foreground"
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
          <h3 className="text-lg font-semibold text-foreground mb-2">Want to learn more?</h3>
          <p className="text-muted-foreground mb-4">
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
      </div>
    </PublicLayout>
  );
}
