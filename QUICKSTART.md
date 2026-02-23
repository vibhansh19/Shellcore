# ShellCore Quick Start Guide

Get ShellCore running in under 60 seconds!

---

## ⚡ 30-Second Setup

### Step 1: Install (10 seconds)

```bash
curl -fsSL https://raw.githubusercontent.com/yourusername/shellcore/main/install.sh | bash
```

Or manually:

```bash
git clone https://github.com/yourusername/shellcore && cd shellcore
./setup.sh
```

### Step 2: Enter API Key (15 seconds)

The setup wizard will ask for:
- **OpenAI API Key** (required) - Get from https://platform.openai.com/api-keys
- **Telegram Token** (optional) - Get from @BotFather
- **Discord Token** (optional) - Get from Discord Developer Portal

### Step 3: Start (5 seconds)

```bash
docker compose up
```

Done! 🎉

---

## 🌐 Access Your AI

| Method | How |
|--------|-----|
| **Web Browser** | http://localhost:8000 |
| **Telegram** | Message your bot |
| **Discord** | DM or mention your bot |

---

## 🎮 Common Commands

```bash
# Start ShellCore
docker compose up

# Start in background
docker compose up -d

# Stop ShellCore
docker compose down

# View logs
docker compose logs -f

# Restart
docker compose restart

# Update to latest version
git pull
docker compose up --build
```

---

## 🔧 Troubleshooting

### "Missing .env file"

Run the setup wizard:
```bash
./setup.sh
```

### "Docker not found"

Install Docker:
```bash
# Ubuntu/Debian
curl -fsSL https://get.docker.com | sh

# Or follow: https://docs.docker.com/get-docker/
```

### "OpenAI API error"

Check your API key:
```bash
# Edit .env
nano .env

# Verify the key is correct
# Should start with "sk-"
```

### "Out of memory"

Switch to NANO profile:
```bash
# Edit .env
nano .env

# Change PROFILE to nano
PROFILE=nano

# Restart
docker compose down
docker compose up
```

---

## 📊 Check System Status

```bash
# View API status
curl http://localhost:8000/api/health

# View system status
curl http://localhost:8000/api/status

# View hardware info
curl http://localhost:8000/api/hardware
```

---

## 💡 Tips

1. **Auto-start on boot** (Linux):
   ```bash
   sudo systemctl enable shellcore
   ```

2. **Backup your data**:
   ```bash
   cp -r data data-backup
   ```

3. **Update regularly**:
   ```bash
   git pull && docker compose up --build
   ```

---

## 🆘 Need Help?

- 📖 Full Docs: [README.md](README.md)
- 🐛 Issues: https://github.com/yourusername/shellcore/issues
- 💬 Discussions: https://github.com/yourusername/shellcore/discussions

---

**Happy chatting! 🐚**
