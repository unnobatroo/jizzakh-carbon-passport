# Installed skills

Third-party skills live in `.claude/skills/`. Versions are in `skills-lock.json`, except impeccable: skill 4.13.20, copied from tag `skill-v4.13.20` of github.com/pbakaus/impeccable.

- **ponytail** (code minimalism): work at level **full**. Jalol asked for full once coding starts, and signed off discovery on 2026-12-25. The default level for local plugin installs is `PONYTAIL_DEFAULT_MODE` in `.claude/settings.json`. It never overrides the accounting rules in `CLAUDE.md`.
- **modern-web-guidance**: before HTML, CSS or client-side JS work. Needs Node 22+. Run its commands with `DISABLE_TELEMETRY=1`, because they send search queries to Google otherwise.
- **impeccable** (UI design, critique, audit): the hook in `.claude/settings.json` checks UI edits automatically in local Claude Code. Project cloud threads do not run repository hooks, so there, after UI edits, run `DO_NOT_TRACK=1 .claude/skills/impeccable/scripts/impeccable detect --json <changed files>` and fix what it finds.
- **webapp-testing**: check UI changes in a real browser. It needs the Python package: `pip install playwright`. In cloud threads launch with `executable_path="/opt/pw-browsers/chromium"` and skip `playwright install`.
- **vercel-react-best-practices**, **vercel-composition-patterns**, **web-design-guidelines**: for work in `/web`. Skip the Next.js-only and server rules, because the stack is React with Vite.
