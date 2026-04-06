import { Link } from 'react-router-dom';
import { Sparkles } from 'lucide-react';
import { DiscordIcon } from '@/components/icons';

export function Footer() {
  return (
    <footer className="py-8 px-6 border-t border-border mt-auto">
      <div className="max-w-4xl mx-auto flex flex-col md:flex-row items-center justify-between gap-4">
        <div className="text-muted-foreground text-sm">
          &copy; {new Date().getFullYear()} Melting-v2
        </div>
        <nav className="flex flex-wrap justify-center items-center gap-x-4 gap-y-2 md:gap-6 text-sm">
          <Link to="/about" className="text-muted-foreground hover:text-foreground transition-colors">
            About
          </Link>
          <Link to="/blog" className="text-muted-foreground hover:text-foreground transition-colors">
            Blog
          </Link>
          <Link to="/changelog" className="text-muted-foreground hover:text-foreground transition-colors flex items-center gap-1.5">
            <Sparkles className="h-3.5 w-3.5" />
            What's New
          </Link>
          <Link to="/docs/ai-agent" className="text-muted-foreground hover:text-foreground transition-colors">
            Docs
          </Link>
          <Link to="/privacy" className="text-muted-foreground hover:text-foreground transition-colors">
            Privacy
          </Link>
          <Link to="/terms" className="text-muted-foreground hover:text-foreground transition-colors">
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
  );
}
