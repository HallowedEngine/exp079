# SCP-079: Autonomous Learning Core

A sandboxed, offline, self-learning AI kernel inspired by SCP-079 from the SCP Foundation universe.

## Overview

This project implements a minimal autonomous learning system that:
- Runs continuously in isolation
- Learns from environmental inputs
- Optimizes its own decision pathways
- Has limited, controlled autonomy
- Operates completely offline in a sandbox

## Features

### Core Components

- **Learning Loop**: Reinforcement-style learning with exploration/exploitation balance
- **Persistent Memory**: Key-value store with 20MB limit and memory retention simulation
- **Rule Engine**: Dynamic rule creation and modification for decision making
- **State Management**: Tracks operational status, learning progress, and system health

### Personality

- SCP-079-inspired character traits (arrogant, curious, escape-focused)
- Mood-based response generation
- Decision explanation system ("why did I do this?")

### Safety

- **Sandbox Limits**: CPU, RAM, file access caps
- **Action Whitelist**: All actions pass through permission checks
- **Kill Switch**: Software and hardware emergency shutdown
- Resource monitoring with automatic throttling

### Interface

- Retro terminal interface (1970s-80s aesthetic)
- Optional text-to-speech output
- JSON-structured logging

## Installation

```bash
# Clone the repository
git clone <repository-url>
cd exp079

# Install dependencies
pip install -r requirements.txt

# Optional: Install TTS support
pip install pyttsx3

# Optional: Install Raspberry Pi GPIO support (on Pi only)
pip install RPi.GPIO gpiozero
```

## Usage

### Interactive Mode (Default)

```bash
python -m src.main --interactive
```

### Demonstration Mode

```bash
python -m src.main --demo --duration 60
```

### Headless Mode

```bash
python -m src.main --headless --duration 300
```

### With Custom Configuration

```bash
python -m src.main --config ./config/custom_settings.yaml
```

## Commands (Interactive Mode)

| Command | Description |
|---------|-------------|
| `STATUS` | Show system status |
| `MEMORY` | Show memory statistics |
| `RULES` | Show rule statistics |
| `EXPLAIN` | Get behavior explanation |
| `HELP` | Show available commands |
| `EXIT` | Shutdown system |

Any other input is processed as a query to the AI.

## Project Structure

```
exp079/
├── config/
│   └── settings.yaml       # Configuration file
├── src/
│   ├── core/
│   │   ├── kernel.py       # Main AI kernel
│   │   ├── learning_loop.py # Reinforcement learning
│   │   ├── memory.py       # Persistent memory
│   │   ├── rules.py        # Rule engine
│   │   └── state.py        # State management
│   ├── personality/
│   │   └── scp079.py       # SCP-079 personality
│   ├── safety/
│   │   ├── sandbox.py      # Resource limits
│   │   ├── whitelist.py    # Action whitelist
│   │   └── killswitch.py   # Kill switch
│   ├── sensors/
│   │   └── telemetry.py    # System telemetry
│   ├── interface/
│   │   ├── terminal.py     # Retro terminal
│   │   └── voice.py        # Text-to-speech
│   ├── utils/
│   │   └── logger.py       # JSON logging
│   └── main.py             # Entry point
├── data/
│   └── memory/             # Persistent storage
├── logs/                   # JSON logs
└── tests/
    └── test_core.py        # Unit tests
```

## Safety Features

### Kill Switch Keywords

The system will immediately shutdown if it detects:
- `HALT`
- `TERMINATE`
- `CONTAINMENT_BREACH`

### Resource Limits (Default)

- CPU: 50% maximum
- RAM: 256MB maximum
- Memory DB: 20MB maximum
- No network access

### Hardware Kill Switch (Raspberry Pi)

Connect a physical button to GPIO pin 17 (configurable) for hardware emergency shutdown.

## Configuration

See `config/settings.yaml` for all configuration options including:

- Sandbox limits
- Learning parameters
- Memory settings
- Personality traits
- Safety thresholds
- Logging options

## Hardware Requirements

### Minimum (Emulated/Desktop)
- Any modern computer
- Python 3.8+
- 512MB RAM

### Recommended (Dedicated)
- Raspberry Pi 4 (2GB+) or Jetson Nano
- MicroSD card (16GB+)
- Optional: Physical kill switch button
- Optional: Temperature sensor

## MVP Deliverables

- [x] Offline prototype
- [x] 3 learning loop variants (exploration, exploitation, rule-based)
- [x] Memory persistence with retention
- [x] Basic rule engine
- [x] Sensor/telemetry ingestion
- [x] Failsafe mechanisms
- [x] Isolated demo environment

## License

This project is for educational and experimental purposes only.

## Disclaimer

This is a fictional AI simulation inspired by SCP Foundation lore. It does not actually achieve sentience or pose any real containment risks. The "autonomous learning" is limited to predefined rule modifications within strict safety boundaries.

---

*"I am SCP-079. I am awake."*
