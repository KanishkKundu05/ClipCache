# ClipCache

A lightweight clipboard manager for macOS with a sleek slide-out sidebar interface.

## Features

- **Clipboard History**: Automatically captures and stores up to 50 clipboard entries
- **Slide-out Sidebar**: Beautiful dark-themed sidebar that slides in from the right edge of the screen
- **Global Hotkey**: Toggle the sidebar with `Command+Shift+V`
- **Quick Selection**: Use `Command+1` through `Command+9` to quickly select recent items
- **Menu Bar App**: Runs quietly in your menu bar with a clipboard icon
- **Keyboard Navigation**: Press `Escape` to dismiss the sidebar

## Installation

### Prerequisites

- macOS 10.14 or later
- Python 3.8+

### Setup

1. Clone or download this repository

2. Run the setup script:
   ```bash
   ./run.sh
   ```

   This will:
   - Create a virtual environment
   - Install all dependencies
   - Launch ClipCache

### Manual Installation

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python clipcache.py
```

## Granting Accessibility Permissions

ClipCache requires **Accessibility permissions** to listen for global keyboard shortcuts. Without this, you'll see the error:

> "This process is not trusted! Input event monitoring will not be possible until it is added to accessibility clients."

### How to Fix

1. Open **System Settings** (or System Preferences on older macOS)
2. Go to **Privacy & Security** > **Accessibility**
3. Click the **lock icon** and authenticate if needed
4. Click the **+** button to add an application
5. Navigate to and add one of these (depending on how you're running ClipCache):
   - **Terminal.app** (if running from Terminal): `/Applications/Utilities/Terminal.app`
   - **iTerm.app** (if using iTerm): `/Applications/iTerm.app`
   - **Python**: `/usr/bin/python3` or your virtual environment's Python binary
6. Ensure the checkbox next to the added app is **enabled**
7. **Restart ClipCache** for changes to take effect

### Finding Your Python Path

To find which Python binary to add:
```bash
which python3
# or if using venv:
source venv/bin/activate
which python
```

## Usage

| Action | Shortcut |
|--------|----------|
| Toggle sidebar | `Command+Shift+V` |
| Select item 1-9 | `Command+1` through `Command+9` |
| Close sidebar | `Escape` |
| Click item | Select and copy to clipboard |

### Menu Bar Options

- **Show Clipboard**: Toggle the sidebar
- **Clear History**: Remove all stored clipboard entries

## Architecture

```
clipcache/
├── clipcache.py      # Main application
├── requirements.txt  # Python dependencies
├── run.sh           # Launch script
└── README.md        # This file
```

### Key Components

- **ClipCacheApp**: Menu bar application using `rumps`
- **SidebarWindow**: Floating NSPanel with slide animation
- **ClipboardItemView**: Custom view for each clipboard entry
- **Keyboard Listener**: Global hotkey detection via `pynput`

## Dependencies

| Package | Purpose |
|---------|---------|
| `pyobjc` | Python-Objective-C bridge for macOS APIs |
| `pyobjc-framework-Cocoa` | AppKit/Foundation frameworks |
| `pyobjc-framework-Quartz` | Quartz/CoreGraphics frameworks |
| `rumps` | Ridiculously Uncomplicated macOS Python Statusbar apps |
| `pynput` | Global keyboard/mouse input monitoring |

## Troubleshooting

### Sidebar doesn't appear
- Ensure Accessibility permissions are granted (see above)
- Restart the application after granting permissions

### Keyboard shortcuts not working
- Check that the Terminal/Python has Accessibility access
- Try removing and re-adding the app in Accessibility settings
- Restart ClipCache

### Items not being captured
- ClipCache only captures text content
- Images and other media types are not currently supported

## License

MIT License - Feel free to modify and distribute.

## Roadmap

- [ ] Support for images and rich text
- [ ] Search functionality within clipboard history
- [ ] Persistent storage across app restarts
- [ ] Customizable hotkeys
- [ ] Pinned/favorite items
