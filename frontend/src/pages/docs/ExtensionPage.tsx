import { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { Link } from 'react-router-dom';
import { Download, CheckCircle2, ExternalLink, Puzzle, Pin, AlertCircle, AlertTriangle } from 'lucide-react';
import { Button } from '@/components/ui';
import { useAuth } from '@/contexts/AuthContext';

const fade = {
  hidden: { opacity: 0, y: 12 },
  show: (i: number) => ({ opacity: 1, y: 0, transition: { delay: i * 0.08, duration: 0.4 } }),
};

const EXTENSION_URL = "https://chromewebstore.google.com/detail/melting-auto-apply/mcnodjfgbbnnafhccpeeiffoiapibfaj";
const EXTENSION_ZIP_URL = "https://storage.googleapis.com/melting-io-content/extension/melting-extension-latest.zip";
const STATUS_URL = "https://storage.googleapis.com/melting-io-content/extension/status.json";

const connectionSteps = [
  { num: 1, title: "Log into Melting", desc: <>Make sure you're logged into <a href="https://melting.live" target="_blank" rel="noopener noreferrer" className="text-primary hover:underline">melting.live</a></> },
  { num: 2, title: "Click the extension icon", desc: "Click the Melting icon in your Chrome toolbar" },
  { num: 3, title: "Verify connection", desc: "The popup should show \"Connected\" with your email address" },
];

const troubleshooting = [
  { q: "\"Not logged in\" message", a: "Go to melting.live and log in. Make sure you're using the same Chrome profile." },
  { q: "\"Disconnected\" status", a: "Refresh any Melting page to re-establish the connection. Check your internet connection." },
  { q: "Extension not responding", a: "Go to chrome://extensions, find \"Melting Auto-Apply\" and click the refresh icon, or toggle it off and on again." },
];

export function ExtensionPage() {
  const { isAuthenticated } = useAuth();
  const [reviewVersion, setReviewVersion] = useState<string | null>(null);

  useEffect(() => {
    fetch(`${STATUS_URL}?t=${Date.now()}`)
      .then((r) => r.json())
      .then((data) => {
        if (data.is_active) setReviewVersion(data.version);
      })
      .catch(() => {});
  }, []);

  return (
    <div className="space-y-12">
      <motion.div variants={fade} initial="hidden" animate="show" custom={0} className="space-y-4">
        <h1 className="text-4xl font-bold tracking-tight text-foreground" style={{ fontFamily: "'Syne', sans-serif" }}>
          Chrome Extension
        </h1>
        <p className="text-lg text-muted-foreground leading-relaxed max-w-2xl">
          The Melting Chrome extension powers Auto-Apply by filling out job applications directly in your browser.
        </p>
      </motion.div>

      {reviewVersion && (
        <div className="rounded-xl border border-warning/30 bg-warning/20 p-4 flex items-start gap-3">
          <AlertTriangle className="w-5 h-5 text-warning flex-shrink-0 mt-0.5" />
          <div className="text-sm text-foreground">
            <strong>{reviewVersion}</strong> is pending Chrome Web Store review. The store version may be outdated.{' '}
            <a href={EXTENSION_ZIP_URL} className="text-primary hover:underline inline-flex items-center gap-1">
              <Download className="w-3.5 h-3.5" /> Download the latest version manually
            </a>
          </div>
        </div>
      )}
      <motion.div variants={fade} initial="hidden" animate="show" custom={1}>
        <h2 className="text-xl font-bold text-foreground mb-4" style={{ fontFamily: "'Syne', sans-serif" }}>
          Install from Chrome Web Store
        </h2>
        <div className="rounded-xl border border-border bg-card/60 p-6 space-y-6">
          {/* Step 1 */}
          <div className="flex gap-4">
            <div className="w-8 h-8 rounded-full bg-primary flex items-center justify-center text-primary-foreground text-sm font-bold flex-shrink-0">
              1
            </div>
            <div className="space-y-3">
              <h3 className="font-semibold text-foreground text-lg flex items-center gap-2">
                <Download className="w-5 h-5 text-primary" /> Install the Extension
              </h3>
              <p className="text-muted-foreground">
                Click the button below to open the Chrome Web Store and install the Melting Auto-Apply extension.
              </p>
              <Button asChild className="gap-2">
                <a href={EXTENSION_URL} target="_blank" rel="noopener noreferrer">
                  Add to Chrome <ExternalLink className="w-4 h-4" />
                </a>
              </Button>
            </div>
          </div>

          {/* Step 2 */}
          <div className="flex gap-4">
            <div className="w-8 h-8 rounded-full bg-primary flex items-center justify-center text-primary-foreground text-sm font-bold flex-shrink-0">
              2
            </div>
            <div className="space-y-3">
              <h3 className="font-semibold text-foreground text-lg flex items-center gap-2">
                <CheckCircle2 className="w-5 h-5 text-primary" /> Verify Installation
              </h3>
              <p className="text-muted-foreground">
                You should see "Melting Auto-Apply" in your extensions list. Pin it to your toolbar for easy access.
              </p>
              <div className="rounded-lg bg-success/20 border border-success/30 px-4 py-3 flex items-center gap-3">
                <CheckCircle2 className="w-5 h-5 text-success flex-shrink-0" />
                <span className="text-sm text-foreground">Extension should show as "Melting Auto-Apply" with an orange icon</span>
              </div>
              <p className="text-sm text-muted-foreground flex items-center gap-2">
                <Puzzle className="w-4 h-4" /> Click the puzzle piece icon in Chrome's toolbar, then click the <Pin className="w-3.5 h-3.5 inline" /> pin icon next to Melting to keep it visible.
              </p>
            </div>
          </div>
        </div>
      </motion.div>

      {/* Manual Installation - only shown to authenticated users */}
      {isAuthenticated && (
        <motion.div variants={fade} initial="hidden" animate="show" custom={2}>
          <h2 className="text-xl font-bold text-foreground mb-4" style={{ fontFamily: "'Syne', sans-serif" }}>
            Manual Installation
          </h2>
          <div className="rounded-xl border border-border bg-card/60 p-6 space-y-5">
            <p className="text-muted-foreground">
              Use this if the Web Store version is outdated or pending review.
            </p>

            <div className="space-y-4">
              <div className="flex gap-4 items-start">
                <div className="w-7 h-7 rounded-full bg-primary flex items-center justify-center text-primary-foreground text-xs font-bold flex-shrink-0 mt-0.5">1</div>
                <div className="space-y-2">
                  <p className="font-medium text-foreground">Download the extension</p>
                  <Button asChild variant="outline" className="gap-2">
                    <a href={EXTENSION_ZIP_URL}>
                      <Download className="w-4 h-4" /> Download Extension ZIP
                    </a>
                  </Button>
                </div>
              </div>

              <div className="flex gap-4 items-start">
                <div className="w-7 h-7 rounded-full bg-primary flex items-center justify-center text-primary-foreground text-xs font-bold flex-shrink-0 mt-0.5">2</div>
                <p className="font-medium text-foreground">Unzip the downloaded file</p>
              </div>

              <div className="flex gap-4 items-start">
                <div className="w-7 h-7 rounded-full bg-primary flex items-center justify-center text-primary-foreground text-xs font-bold flex-shrink-0 mt-0.5">3</div>
                <p className="font-medium text-foreground">Open <code className="px-1.5 py-0.5 bg-elevated rounded text-sm">chrome://extensions</code></p>
              </div>

              <div className="flex gap-4 items-start">
                <div className="w-7 h-7 rounded-full bg-primary flex items-center justify-center text-primary-foreground text-xs font-bold flex-shrink-0 mt-0.5">4</div>
                <p className="font-medium text-foreground">Enable "Developer mode" (top right toggle)</p>
              </div>

              <div className="flex gap-4 items-start">
                <div className="w-7 h-7 rounded-full bg-primary flex items-center justify-center text-primary-foreground text-xs font-bold flex-shrink-0 mt-0.5">5</div>
                <p className="font-medium text-foreground">Click "Load unpacked"</p>
              </div>

              <div className="flex gap-4 items-start">
                <div className="w-7 h-7 rounded-full bg-primary flex items-center justify-center text-primary-foreground text-xs font-bold flex-shrink-0 mt-0.5">6</div>
                <p className="font-medium text-foreground">Select the unzipped folder</p>
              </div>
            </div>

            <div className="rounded-lg bg-warning/20 border border-warning/30 px-4 py-3 flex items-start gap-3">
              <AlertTriangle className="w-5 h-5 text-warning flex-shrink-0 mt-0.5" />
              <span className="text-sm text-foreground">
                Chrome may show a warning on startup about developer mode extensions. This is normal for manually installed extensions.
              </span>
            </div>
          </div>
        </motion.div>
      )}

      {/* Connecting */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={3}>
        <h2 className="text-xl font-bold text-foreground mb-4" style={{ fontFamily: "'Syne', sans-serif" }}>
          Connecting to Melting
        </h2>
        <div className="rounded-xl border border-border bg-card/60 p-6 space-y-5">
          <p className="text-muted-foreground">
            The extension automatically connects using your Melting login session. No additional credentials needed.
          </p>
          <div className="space-y-4">
            {connectionSteps.map((step) => (
              <div key={step.num} className="flex gap-4 items-start">
                <div className="w-7 h-7 rounded-full bg-primary flex items-center justify-center text-primary-foreground text-xs font-bold flex-shrink-0 mt-0.5">
                  {step.num}
                </div>
                <div>
                  <p className="font-medium text-foreground">{step.title}</p>
                  <p className="text-sm text-muted-foreground">{step.desc}</p>
                </div>
              </div>
            ))}
          </div>
          <div className="rounded-lg bg-success/20 border border-success/30 px-4 py-3 flex items-center gap-3">
            <CheckCircle2 className="w-5 h-5 text-success flex-shrink-0" />
            <span className="text-sm text-foreground font-medium">You're ready to auto-apply!</span>
          </div>
        </div>
      </motion.div>

      {/* Troubleshooting */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={4} className="space-y-4">
        <h2 className="text-xl font-bold text-foreground" style={{ fontFamily: "'Syne', sans-serif" }}>Troubleshooting</h2>
        <div className="space-y-3">
          {troubleshooting.map((item) => (
            <div key={item.q} className="rounded-xl border border-border bg-card/60 p-5 space-y-2">
              <div className="flex items-center gap-2">
                <AlertCircle className="w-4 h-4 text-warning flex-shrink-0" />
                <h3 className="font-semibold text-foreground text-sm">{item.q}</h3>
              </div>
              <p className="text-sm text-muted-foreground pl-6">{item.a}</p>
            </div>
          ))}
        </div>
      </motion.div>

      {/* Next Steps */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={5}>
        <div className="rounded-xl border border-primary/30 bg-primary/10 p-6">
          <h2 className="text-lg font-semibold text-foreground mb-2">Extension installed?</h2>
          <p className="text-muted-foreground leading-relaxed mb-4">
            Learn how to use Auto-Apply to fill out job applications with your AI assistant.
          </p>
          <Button asChild>
            <Link to="/docs/ai-agent/auto-apply">
              Learn Auto-Apply <Download className="h-4 w-4 ml-1" />
            </Link>
          </Button>
        </div>
      </motion.div>
    </div>
  );
}
