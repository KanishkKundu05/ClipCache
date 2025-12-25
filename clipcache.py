#!/usr/bin/env python3
"""
ClipCache - A clipboard manager for macOS
Slide-out sidebar that shows clipboard history, triggered by Command-Shift-V
"""

import threading
import time
from collections import deque

import rumps
from pynput import keyboard
from AppKit import (
    NSApplication,
    NSWindow,
    NSWindowStyleMaskBorderless,
    NSWindowStyleMaskNonactivatingPanel,
    NSFloatingWindowLevel,
    NSBackingStoreBuffered,
    NSColor,
    NSView,
    NSTextField,
    NSFont,
    NSScrollView,
    NSBezierPath,
    NSPasteboard,
    NSStringPboardType,
    NSMakeRect,
    NSScreen,
    NSLayoutConstraint,
    NSStackView,
    NSUserInterfaceLayoutOrientationVertical,
    NSButton,
    NSBezelStyleRounded,
    NSTextFieldCell,
    NSLineBreakByTruncatingTail,
    NSPanel,
    NSWindowCollectionBehaviorCanJoinAllSpaces,
    NSWindowCollectionBehaviorStationary,
    NSWindowCollectionBehaviorFullScreenAuxiliary,
)
from Quartz import (
    CGEventCreateKeyboardEvent,
    CGEventPost,
    kCGHIDEventTap,
    CGEventSetFlags,
    kCGEventFlagMaskCommand,
)
import objc


# Constants
SIDEBAR_WIDTH = 350
MAX_HISTORY = 50
ANIMATION_DURATION = 0.25


class ClipboardItem:
    """Represents a single clipboard entry"""
    def __init__(self, content, timestamp=None):
        self.content = content
        self.timestamp = timestamp or time.time()

    def preview(self, max_length=100):
        """Return a truncated preview of the content"""
        text = self.content.replace('\n', ' ').strip()
        if len(text) > max_length:
            return text[:max_length] + "..."
        return text


class ClipboardItemView(NSView):
    """Custom view for a single clipboard item"""

    @objc.python_method
    def initWithFrame_index_item_callback_(self, frame, index, item, callback):
        self = objc.super(ClipboardItemView, self).initWithFrame_(frame)
        if self is None:
            return None

        self._index = index
        self._item = item
        self._callback = callback
        self._is_hovered = False

        # Create the label
        label_frame = NSMakeRect(10, 5, frame.size.width - 20, frame.size.height - 10)
        self._label = NSTextField.alloc().initWithFrame_(label_frame)
        self._label.setStringValue_(f"⌘{index + 1}  {item.preview(80)}")
        self._label.setBezeled_(False)
        self._label.setDrawsBackground_(False)
        self._label.setEditable_(False)
        self._label.setSelectable_(False)
        self._label.setFont_(NSFont.systemFontOfSize_(13))
        self._label.setTextColor_(NSColor.whiteColor())
        self._label.cell().setLineBreakMode_(NSLineBreakByTruncatingTail)

        self.addSubview_(self._label)

        # Enable tracking for hover
        self.setWantsLayer_(True)
        self.layer().setCornerRadius_(8)
        self.updateBackground()

        return self

    @objc.python_method
    def updateBackground(self):
        if self._is_hovered:
            self.layer().setBackgroundColor_(NSColor.colorWithWhite_alpha_(1.0, 0.2).CGColor())
        else:
            self.layer().setBackgroundColor_(NSColor.clearColor().CGColor())

    def mouseDown_(self, event):
        if self._callback:
            self._callback(self._index)

    def mouseEntered_(self, event):
        self._is_hovered = True
        self.updateBackground()

    def mouseExited_(self, event):
        self._is_hovered = False
        self.updateBackground()

    def updateTrackingAreas(self):
        # Remove existing tracking areas
        for area in self.trackingAreas():
            self.removeTrackingArea_(area)

        # Add new tracking area
        from AppKit import NSTrackingArea, NSTrackingMouseEnteredAndExited, NSTrackingActiveAlways
        options = NSTrackingMouseEnteredAndExited | NSTrackingActiveAlways
        area = NSTrackingArea.alloc().initWithRect_options_owner_userInfo_(
            self.bounds(), options, self, None
        )
        self.addTrackingArea_(area)


class SidebarWindow:
    """The sliding sidebar window"""

    def __init__(self, clipboard_history, on_select_callback):
        self.clipboard_history = clipboard_history
        self.on_select_callback = on_select_callback
        self.is_visible = False
        self.panel = None
        self.content_view = None
        self.scroll_view = None
        self._setup_window()

    def _setup_window(self):
        """Create the sidebar panel"""
        screen = NSScreen.mainScreen()
        screen_frame = screen.frame()

        # Position off-screen to the right initially
        window_frame = NSMakeRect(
            screen_frame.size.width,  # Start off-screen
            0,
            SIDEBAR_WIDTH,
            screen_frame.size.height
        )

        # Create a panel (floating window)
        self.panel = NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(
            window_frame,
            NSWindowStyleMaskBorderless | NSWindowStyleMaskNonactivatingPanel,
            NSBackingStoreBuffered,
            False
        )

        self.panel.setLevel_(NSFloatingWindowLevel)
        self.panel.setCollectionBehavior_(
            NSWindowCollectionBehaviorCanJoinAllSpaces |
            NSWindowCollectionBehaviorStationary |
            NSWindowCollectionBehaviorFullScreenAuxiliary
        )
        self.panel.setOpaque_(False)
        self.panel.setBackgroundColor_(NSColor.colorWithWhite_alpha_(0.1, 0.95))
        self.panel.setHasShadow_(True)
        self.panel.setMovable_(False)

        # Create content view
        self._create_content_view()

    def _create_content_view(self):
        """Create the scrollable content view"""
        content_rect = NSMakeRect(0, 0, SIDEBAR_WIDTH, self.panel.frame().size.height)

        # Main container
        self.content_view = NSView.alloc().initWithFrame_(content_rect)
        self.content_view.setWantsLayer_(True)

        # Header
        header_frame = NSMakeRect(0, content_rect.size.height - 60, SIDEBAR_WIDTH, 60)
        header = NSView.alloc().initWithFrame_(header_frame)
        header.setWantsLayer_(True)
        header.layer().setBackgroundColor_(NSColor.colorWithWhite_alpha_(0.0, 0.3).CGColor())

        title_frame = NSMakeRect(15, 15, SIDEBAR_WIDTH - 30, 30)
        title = NSTextField.alloc().initWithFrame_(title_frame)
        title.setStringValue_("ClipCache")
        title.setBezeled_(False)
        title.setDrawsBackground_(False)
        title.setEditable_(False)
        title.setSelectable_(False)
        title.setFont_(NSFont.boldSystemFontOfSize_(20))
        title.setTextColor_(NSColor.whiteColor())
        header.addSubview_(title)

        self.content_view.addSubview_(header)

        # Scroll view for items
        scroll_frame = NSMakeRect(0, 0, SIDEBAR_WIDTH, content_rect.size.height - 60)
        self.scroll_view = NSScrollView.alloc().initWithFrame_(scroll_frame)
        self.scroll_view.setHasVerticalScroller_(True)
        self.scroll_view.setHasHorizontalScroller_(False)
        self.scroll_view.setDrawsBackground_(False)

        # Document view (will hold the items)
        self.items_view = NSView.alloc().initWithFrame_(scroll_frame)
        self.scroll_view.setDocumentView_(self.items_view)

        self.content_view.addSubview_(self.scroll_view)
        self.panel.setContentView_(self.content_view)

    def refresh_items(self):
        """Refresh the list of clipboard items"""
        # Clear existing items
        for subview in list(self.items_view.subviews()):
            subview.removeFromSuperview()

        items = list(self.clipboard_history)
        item_height = 50
        total_height = max(len(items) * item_height, self.scroll_view.frame().size.height)

        self.items_view.setFrame_(NSMakeRect(0, 0, SIDEBAR_WIDTH, total_height))

        for i, item in enumerate(items):
            y_pos = total_height - (i + 1) * item_height
            item_frame = NSMakeRect(10, y_pos, SIDEBAR_WIDTH - 20, item_height - 5)

            item_view = ClipboardItemView.alloc().initWithFrame_index_item_callback_(
                item_frame, i, item, self._on_item_click
            )
            self.items_view.addSubview_(item_view)

    def _on_item_click(self, index):
        """Handle clicking on an item"""
        self.on_select_callback(index)
        self.hide()

    def show(self):
        """Slide the sidebar in from the right"""
        if self.is_visible:
            return

        self.refresh_items()

        screen = NSScreen.mainScreen()
        screen_frame = screen.frame()

        # Start position (off-screen)
        start_frame = NSMakeRect(
            screen_frame.size.width,
            0,
            SIDEBAR_WIDTH,
            screen_frame.size.height
        )
        self.panel.setFrame_display_(start_frame, True)
        self.panel.orderFront_(None)

        # End position (visible)
        end_frame = NSMakeRect(
            screen_frame.size.width - SIDEBAR_WIDTH,
            0,
            SIDEBAR_WIDTH,
            screen_frame.size.height
        )

        # Animate
        self.panel.setFrame_display_animate_(end_frame, True, True)
        self.is_visible = True

    def hide(self):
        """Slide the sidebar out to the right"""
        if not self.is_visible:
            return

        screen = NSScreen.mainScreen()
        screen_frame = screen.frame()

        # End position (off-screen)
        end_frame = NSMakeRect(
            screen_frame.size.width,
            0,
            SIDEBAR_WIDTH,
            screen_frame.size.height
        )

        # Animate
        self.panel.setFrame_display_animate_(end_frame, True, True)
        self.panel.orderOut_(None)
        self.is_visible = False

    def toggle(self):
        """Toggle sidebar visibility"""
        if self.is_visible:
            self.hide()
        else:
            self.show()


class ClipCacheApp(rumps.App):
    """Main menu bar application"""

    def __init__(self):
        super().__init__("ClipCache", icon=None, title="📋")

        # Clipboard history (most recent first)
        self.clipboard_history = deque(maxlen=MAX_HISTORY)
        self.last_clipboard_content = None

        # Create sidebar
        self.sidebar = SidebarWindow(self.clipboard_history, self.select_item)

        # Setup menu
        self.menu = [
            rumps.MenuItem("Show Clipboard (⌘⇧V)", callback=self.toggle_sidebar),
            None,  # Separator
            rumps.MenuItem("Clear History", callback=self.clear_history),
        ]

        # Start clipboard monitoring
        self.clipboard_thread = threading.Thread(target=self.monitor_clipboard, daemon=True)
        self.clipboard_thread.start()

        # Start keyboard listener
        self.setup_keyboard_listener()

    def monitor_clipboard(self):
        """Monitor clipboard for changes"""
        pasteboard = NSPasteboard.generalPasteboard()
        last_change_count = pasteboard.changeCount()

        while True:
            current_change_count = pasteboard.changeCount()

            if current_change_count != last_change_count:
                last_change_count = current_change_count

                # Get clipboard content
                content = pasteboard.stringForType_(NSStringPboardType)

                if content and content != self.last_clipboard_content:
                    self.last_clipboard_content = content
                    self.clipboard_history.appendleft(ClipboardItem(content))

            time.sleep(0.5)

    def setup_keyboard_listener(self):
        """Setup global keyboard shortcuts"""
        self.pressed_keys = set()

        def on_press(key):
            self.pressed_keys.add(key)

            # Check for Command+Shift+V
            cmd_pressed = keyboard.Key.cmd in self.pressed_keys or keyboard.Key.cmd_r in self.pressed_keys
            shift_pressed = keyboard.Key.shift in self.pressed_keys or keyboard.Key.shift_r in self.pressed_keys

            try:
                if cmd_pressed and shift_pressed and hasattr(key, 'char') and key.char == 'v':
                    # Toggle sidebar on main thread
                    self.toggle_sidebar(None)
                    return False  # Don't propagate
            except AttributeError:
                pass

            # Check for Command+1 through Command+9 when sidebar is visible
            if self.sidebar.is_visible and cmd_pressed:
                try:
                    if hasattr(key, 'char') and key.char and key.char.isdigit():
                        index = int(key.char) - 1
                        if 0 <= index < len(self.clipboard_history):
                            self.select_item(index)
                            return False
                except (AttributeError, ValueError):
                    pass

            # Check for Escape to close sidebar
            if self.sidebar.is_visible and key == keyboard.Key.esc:
                self.sidebar.hide()
                return False

        def on_release(key):
            self.pressed_keys.discard(key)

        self.keyboard_listener = keyboard.Listener(on_press=on_press, on_release=on_release)
        self.keyboard_listener.start()

    def toggle_sidebar(self, sender):
        """Toggle the sidebar visibility"""
        # Run on main thread
        from PyObjCTools import AppHelper
        AppHelper.callAfter(self.sidebar.toggle)

    def select_item(self, index):
        """Select an item from history and copy it to clipboard"""
        if 0 <= index < len(self.clipboard_history):
            items = list(self.clipboard_history)
            item = items[index]

            # Copy to clipboard
            pasteboard = NSPasteboard.generalPasteboard()
            pasteboard.clearContents()
            pasteboard.setString_forType_(item.content, NSStringPboardType)

            # Update last content to avoid re-adding
            self.last_clipboard_content = item.content

            # Hide sidebar
            from PyObjCTools import AppHelper
            AppHelper.callAfter(self.sidebar.hide)

    def clear_history(self, sender):
        """Clear clipboard history"""
        self.clipboard_history.clear()
        self.last_clipboard_content = None
        rumps.notification(
            title="ClipCache",
            subtitle="History Cleared",
            message="All clipboard history has been cleared."
        )


def main():
    """Main entry point"""
    app = ClipCacheApp()
    app.run()


if __name__ == "__main__":
    main()
