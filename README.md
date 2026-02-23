# 🐚 ShellCore

**Your AI. Your Rules. Zero Complexity. Any Hardware.**

ShellCore is an AI agent platform that runs anywhere — from a Raspberry Pi Zero 2W with 512MB RAM to modern servers. It adapts to your hardware automatically, providing the best possible experience without manual configuration.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/)
[![Docker](https://img.shields.io/badge/docker-supported-blue.svg)](https://www.docker.com/)

---

## 🚀 Super Quick Start (30 seconds)

### Option 1: One-Line Installer (Recommended)

```bash
curl -fsSL https://raw.githubusercontent.com/yourusername/shellcore/main/install.sh | bash
```

This will:
1. ✅ Check and install prerequisites (Docker, Git)
2. ✅ Clone the repository
3. ✅ Run interactive setup wizard
4. ✅ Create configuration files
5. ✅ Start ShellCore

### Option 2: Manual Setup

```bash
# Clone the repository
git clone https://github.com/yourusername/shellcore && cd shellcore

# Run interactive setup wizard
./setup.sh
```

### Option 3: Web-Based Setup

```bash
git clone https://github.com/yourusername/shellcore && cd shellcore
./setup.sh --web
```

Then open http://localhost:8080 in your browser.

---

## 📊 What Happens During Setup?

```
┌─────────────────────────────────────────────────────────────┐
│  🐚 ShellCore Setup Wizard                                  │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  Step 1: Hardware Detection                                 │
│  ├── Detects your RAM, CPU, Architecture                    │
│  └── Recommends optimal profile (NANO/LITE/FULL)            │
│                                                             │
│  Step 2: API Key Configuration                              │
│  ├── Enter OpenAI API Key (required)                        │
│  └── Select GPT model (4o-mini recommended)                 │
│                                                             │
│  Step 3: Connect Channels (Optional)                        │
│  ├── Telegram Bot Token                                     │
│  ├── Discord Bot Token                                      │
│  └── WebChat (always enabled)                               │
│                                                             │
│  Step 4: Launch!                                            │
│  └── Run: docker compose up                                 │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## 🎯 Resource Profiles

ShellCore automatically selects the best profile for your hardware:

| Profile | RAM | Best For | Features |
|---------|-----|----------|----------|
| **NANO** | 256-512 MB | Raspberry Pi, 512MB VPS | Core agent, SQLite, Telegram/Discord |
| **LITE** | 512MB-1.5 GB | 1GB VPS, old laptop | + Redis, sqlite-vss, WhatsApp |
| **FULL** | 2 GB+ | Modern servers | + Chroma, Prometheus, PostgreSQL |

**No manual configuration needed!** ShellCore auto-detects and selects the optimal profile.

---

## 💬 Supported Channels

| Channel | NANO | LITE | FULL |
|---------|:----:|:----:|:----:|
| Telegram | ✅ | ✅ | ✅ |
| Discord | ✅ | ✅ | ✅ |
| WebChat | ✅ | ✅ | ✅ |
| WhatsApp | ❌ | ✅ | ✅ |
| Signal | ❌ | ❌ | ✅ |
| Matrix | ❌ | ❌ | ✅ |

---

## 🎮 Usage

### Start ShellCore

```bash
# Auto-detect profile (recommended)
docker compose up

# Or force a specific profile
docker compose -f docker-compose.lite.yml up
docker compose -f docker-compose.full.yml up

# Run in background
docker compose up -d

# View logs
docker compose logs -f
```

### Access ShellCore

| Service | URL |
|---------|-----|
| Web UI | http://localhost:8000 |
| API Documentation | http://localhost:8000/docs |
| Health Check | http://localhost:8000/api/health |
| Metrics | http://localhost:8000/api/metrics |

### Chat with Your AI

1. **WebChat**: Open http://localhost:8000 and start chatting
2. **Telegram**: Message your bot on Telegram
3. **Discord**: DM your bot or mention it in a channel

---

## ⚙️ Configuration

Configuration files are created automatically during setup:

- **`.env`** - API keys and secrets
- **`config.yaml`** - Advanced configuration

### Edit Configuration

```bash
# Edit API keys
nano .env

# Edit advanced settings
nano config.yaml
```

### Environment Variables

| Variable | Description | Required |
|----------|-------------|:--------:|
| `OPENAI_API_KEY` | OpenAI API key | ✅ |
| `TELEGRAM_BOT_TOKEN` | Telegram bot token | ❌ |
| `DISCORD_BOT_TOKEN` | Discord bot token | ❌ |
| `PROFILE` | Force profile: nano/lite/full/auto | ❌ |

---

## 🐳 Docker Deployment

### Pre-built Images

```bash
# Pull and run NANO profile
docker run -p 8000:8000 \
  -e OPENAI_API_KEY=your_key \
  ghcr.io/yourusername/shellcore:nano

# Pull and run LITE profile
docker run -p 8000:8000 \
  -e OPENAI_API_KEY=your_key \
  ghcr.io/yourusername/shellcore:lite
```

### Multi-Architecture Support

All images support:
- `linux/amd64` (x86_64 servers)
- `linux/arm64` (Raspberry Pi 4, Apple Silicon)
- `linux/arm/v7` (Raspberry Pi 3, Zero 2W)

---

## 📁 Project Structure

```
shellcore/
├── 📄 setup.sh              # Interactive setup wizard
├── 📄 install.sh            # One-line installer
├── 📄 config.example.yaml   # Configuration template
├── 📄 docker-compose.yml    # NANO profile
├── 📄 docker-compose.lite.yml
├── 📄 docker-compose.full.yml
├── 📁 src/                  # Python source code
│   ├── core/               # Agent, config, event bus
│   ├── channels/           # Telegram, Discord, WhatsApp
│   ├── memory/             # SQLite, sqlite-vss, Chroma
│   ├── security/           # Vault, audit logs
│   └── web/                # API routes
├── 📁 setup/               # Web-based setup wizard
│   └── index.html
├── 📁 web/static/          # NANO Web UI
└── 📁 docker/              # Docker configurations
```

---

## 🔧 Development

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.nano.txt

# Run locally
cd src
python main.py
```

---

## 🧪 Testing

```bash
# Run tests
pytest tests/

# Run specific test file
pytest tests/test_config.py -v
```

---

## 🤝 Contributing

Contributions are welcome! Please read our [Contributing Guide](CONTRIBUTING.md).

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/amazing`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing`)
5. Open a Pull Request

---

## 📄 License

ShellCore is licensed under the [MIT License](LICENSE).

---

## 🙏 Acknowledgments

- Built with [FastAPI](https://fastapi.tiangolo.com/)
- Async support from [asyncio](https://docs.python.org/3/library/asyncio.html)
- Vector search powered by [sqlite-vss](https://github.com/asg017/sqlite-vss) and [Chroma](https://www.trychroma.com/)

---

<p align="center">
  <strong>Your AI. Your Rules. Zero Complexity. Any Hardware.</strong><br><br>
  🦀 Runs Anywhere. Even on a Raspberry Pi.
</p>

<p align="center">
  <a href="https://github.com/yourusername/shellcore">GitHub</a> •
  <a href="https://github.com/yourusername/shellcore/issues">Issues</a> •
  <a href="https://github.com/yourusername/shellcore/discussions">Discussions</a>
</p>
