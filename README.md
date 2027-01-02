<p align="center">
  <a href="https://optivance.3bqriino.com">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="assets/github/logo-wordmark-dark.svg" />
      <img src="assets/github/logo-wordmark.svg" alt="OPTIVANCE" width="420" />
    </picture>
  </a>
</p>

<h3 align="center">Free, open-source SEO tool. Runs on your computer.</h3>

<p align="center">
  <a href="https://github.com/3bqriino/optivance/releases"><img src="https://img.shields.io/badge/version-v1.5.1--beta.1-FBC43A?style=flat-square&labelColor=111110" alt="v1.5.1-beta.1" /></a>
  <a href="https://github.com/3bqriino/optivance/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/3bqriino/optivance/ci.yml?branch=main&style=flat-square&label=CI&labelColor=111110&color=409A5D" alt="CI" /></a>
  <a href="docs/installation.md"><img src="https://img.shields.io/badge/python-3.11%2B-409A5D?style=flat-square&labelColor=111110" alt="Python 3.11+" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-F5EFDF?style=flat-square&labelColor=111110" alt="MIT" /></a>
</p>

<p align="center">
  <strong>English</strong> · <a href="README.ar.md">العربية</a> · <a href="https://optivance.3bqriino.com">Website</a>
</p>

<p align="center"><img src="assets/github/readme-hero-en.png" alt="Optivance screen: a health index of 43.3, 31 issues sorted by priority, and how to fix the selected one" width="100%" /></p>
<p align="center"><sub>A real audit of a demo store.</sub></p>

## How it works

<p align="center"><img src="assets/github/readme-steps-en.png" alt="1. Paste a link. 2. See issues by priority. 3. Fix and report." width="100%" /></p>

## Start

You only need Python 3.11+. Nothing else to install.

```bash
git clone https://github.com/3bqriino/optivance.git
cd optivance
python -m optivance gui
```

Prefer the terminal? `python -m optivance audit https://your-site.com` · [all commands](docs/commands.md)

Using an AI agent? Point Claude, Codex or Antigravity at this folder; it reads [SKILL.md](SKILL.md).

## What it does

<p align="center"><img src="assets/github/readme-features-en.png" alt="Full site audit, stores and content, structure and links, AI answers, clients and tasks, moves and changes, and Arabic search" width="100%" /></p>

**[See every feature →](docs/features.md)**

## Why trust it

<p align="center"><img src="assets/github/readme-trust-en.png" alt="Runs on your PC and free, read-only, and no fake data" width="100%" /></p>

258 tests · 16/16 benchmarks · [results](docs/benchmarks.md) · [security](SECURITY.md) · [known limits](docs/limitations.md)

## Roadmap

<p align="center"><img src="assets/github/readme-roadmap-en.png" alt="v1.1 to v1.5 are done. v1.6, connected accounts, is next." width="100%" /></p>

v1.6 works with your own free accounts (like Google Search Console), so you will need to sign in yourself. [Full plan](docs/roadmap/ROADMAP.md)

---

Optivance is in **beta**: commands and reports can still change. Something wrong? [Open an issue](https://github.com/3bqriino/optivance/issues).

[Docs](docs/quickstart.md) · [Architecture](docs/architecture.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [MIT License](LICENSE) · [Sources](SOURCES.md)

Made by [@3bqriino](https://github.com/3bqriino), with help from [Google Antigravity](https://github.com/google-antigravity) and Claude.
