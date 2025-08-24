# Blades in the Dark Clock Bot

A Telegram bot for managing progress clocks in Blades in the Dark RPG sessions. Creates visual SVG representations of clocks and tracks their progress.

## Features

- Create clocks with custom names and segment counts (1-20)
- Progress tracking with tick commands
- Fuzzy name matching for convenience
- Persistent vs regular clock management
- Undo functionality
- Visual SVG/PNG output
- Multi-clock layouts

## Usage

### Commands

- `/c [size] [name] [--persist]` - Create a new clock
  - `size`: Number of segments (default: 4)
  - `name`: Clock name (required)
  - `--persist`: Make clock persistent (optional)

- `/tick [amount] [name]` - Advance a clock
  - `amount`: Number of segments to fill (default: 1)
  - `name`: Clock name or partial name

- `/undo` - Undo the last action

- `/clear [name]` or `/clear --all` - Remove clock(s)
  - `name`: Specific clock to remove
  - `--all`: Remove all non-persistent clocks

### Examples

```
/c 6 Room catches on fire
/tick 2 fire
/c 4 Guards arrive
/tick guards
/undo
/clear --all
```

## Project Structure

- `models.py` - Data models (Clock, UserState)
- `renderer.py` - SVG generation and rendering
- `main.py` - Main Telegram bot controller
- tests
  - `test_clocks.py`
  - `conftest.py`
