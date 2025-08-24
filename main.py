"""Main Telegram bot controller for Blades in the Dark clocks."""

import asyncio
import io
from typing import Dict

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

from models import Clock, UserState
from renderer import ClockRenderer


class ClockBot:
    """Main bot controller."""

    def __init__(self, token: str):
        self.application = Application.builder().token(token).build()
        self.user_states: Dict[int, UserState] = {}
        self.renderer = ClockRenderer()
        self._setup_handlers()

    def _setup_handlers(self) -> None:
        """Register command handlers."""
        handlers = [
            ("create", self.create_clock),
            ("new", self.create_clock),
            ("c", self.create_clock),
            ("clock", self.create_clock),
            ("tick", self.tick_clock),
            ("undo", self.undo_action),
            ("clear", self.clear_clocks),
            ("remove", self.clear_clocks),
            ("rm", self.clear_clocks),
            ("delete", self.clear_clocks),
        ]

        for command, handler in handlers:
            self.application.add_handler(CommandHandler(command, handler))

    def _get_user_state(self, user_id: int) -> UserState:
        """Get or create user state."""
        if user_id not in self.user_states:
            self.user_states[user_id] = UserState()
        return self.user_states[user_id]

    async def create_clock(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """Handle /create, /new, /c commands."""
        if not context.args:
            await update.message.reply_text("Usage: /c [size] [name] [--persist]")
            return

        args = context.args[:]
        persist = "--persist" in args
        if persist:
            args.remove("--persist")

        # Parse size (optional, defaults to 4)
        size = 4
        name_parts = args[:]

        if args and args[0].isdigit():
            size = int(args[0])
            name_parts = args[1:]

        if not name_parts:
            await update.message.reply_text("Clock name is required")
            return

        name = " ".join(name_parts)
        user_state = self._get_user_state(update.effective_user.id)

        # Check for duplicate names
        if user_state.find_clock(name):
            await update.message.reply_text(f"Clock '{name}' already exists")
            return

        try:
            clock = Clock(name=name, size=size, persist=persist)
            user_state.add_clock(clock)
            await self._send_clock_image(update, user_state)
        except AssertionError as e:
            await update.message.reply_text(f"Error: {e}")

    async def tick_clock(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """Handle /tick command."""
        if not context.args:
            await update.message.reply_text("Usage: /tick [amount] [clock name]")
            return

        args = context.args[:]
        amount = 1

        # Check if first arg is a number
        if args[0].isdigit():
            amount = int(args[0])
            clock_query = " ".join(args[1:])
        else:
            clock_query = " ".join(args)

        if not clock_query:
            await update.message.reply_text("Clock name is required")
            return

        user_state = self._get_user_state(update.effective_user.id)
        clock = user_state.tick_clock(clock_query, amount)

        if not clock:
            await update.message.reply_text(f"Clock matching '{clock_query}' not found")
            return

        await self._send_clock_image(update, user_state)

    async def undo_action(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """Handle /undo command."""
        user_state = self._get_user_state(update.effective_user.id)

        if user_state.undo_last_action():
            await self._send_clock_image(update, user_state)
        else:
            await update.message.reply_text("Nothing to undo")

    async def clear_clocks(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """Handle /clear, /remove, /rm, /delete commands."""
        user_state = self._get_user_state(update.effective_user.id)

        if context.args and context.args[0] == "--all":
            count = user_state.clear_non_persistent()
            await update.message.reply_text(f"Removed {count} non-persistent clocks")
        elif context.args:
            clock_name = " ".join(context.args)
            if user_state.remove_clock(clock_name):
                await update.message.reply_text(f"Removed clock '{clock_name}'")
            else:
                await update.message.reply_text(f"Clock '{clock_name}' not found")
        else:
            await update.message.reply_text(
                "Usage: /clear [clock name] or /clear --all"
            )
            return

        await self._send_clock_image(update, user_state)

    async def _send_clock_image(self, update: Update, user_state: UserState) -> None:
        """Generate and send clock visualization."""
        if not user_state.clocks:
            await update.message.reply_text("No clocks to display")
            return

        svg_content = self.renderer.generate_svg(user_state.clocks)
        if svg_content:
            png_data = self.renderer.svg_to_png(svg_content)
            await update.message.reply_photo(photo=io.BytesIO(png_data))

    def run(self) -> None:
        """Start the bot."""
        self.application.run_polling()


if __name__ == "__main__":
    token_file = "token"
    with open(token_file) as f:
        token = f.readline().strip()

    bot = ClockBot(token)
    print("Starting Blades in the Dark Clock Bot...")
    bot.run()
