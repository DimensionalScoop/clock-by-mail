import io

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from models import Clock, UserState
from renderer import ClockRenderer


class ClockBot:
    """Main bot controller."""

    def __init__(self, token: str, send_svg: bool = False, transparent_bg: bool = True):
        self.application = Application.builder().token(token).build()
        # Store group states per chat_id (shared among all users in the group)
        self.group_states: dict[int, UserState] = {}
        # Store private chat states per user_id (for private messages)
        self.private_states: dict[int, UserState] = {}
        self.renderer = ClockRenderer()
        self.send_svg = send_svg  # Config flag for SVG vs PNG
        self.transparent_bg = transparent_bg  # Config flag for transparent background
        self.commands = {}  # Store command info for help
        self._setup_handlers()

    def _setup_handlers(self) -> None:
        """Register command handlers."""
        handlers = [
            (
                "create",
                self.create_clock,
                "Create a new clock: /c [size] [name] [--persist]",
            ),
            ("new", self.create_clock, "Create a new clock (alias for /create)"),
            ("clock", self.create_clock, "Create a new clock (short form)"),
            ("c", self.create_clock, "Create a new clock (short form)"),
            ("tick", self.tick_clock, "Advance a clock: /tick [amount] [name]"),
            ("t", self.tick_clock, "Advance a clock: /tick [amount] [name]"),
            ("undo", self.undo_action, "Undo the last action"),
            (
                "clear",
                self.clear_clocks,
                "Remove clock(s): /clear [name] or /clear --all",
            ),
            ("remove", self.clear_clocks, "Remove a clock (alias for /clear)"),
            ("rm", self.clear_clocks, "Remove a clock (short form)"),
            ("delete", self.clear_clocks, "Delete a clock (alias for /clear)"),
            ("help", self.show_help, "Show this help message"),
        ]

        for command, handler, description in handlers:
            self.application.add_handler(CommandHandler(command, handler))
            self.commands[command] = description

        # Handle unknown commands
        self.application.add_handler(
            MessageHandler(filters.COMMAND, self.unknown_command)
        )

    def _parse_flags(self, args: list) -> tuple:
        """Parse flags from arguments, supporting both -- and — symbols."""
        persist = False
        cleaned_args = []

        for arg in args:
            if arg in ["--persist", "—persist"]:
                persist = True
            else:
                cleaned_args.append(arg)

        return cleaned_args, persist

    def _get_chat_state(self, update: Update) -> UserState:
        """
        Get or create state for the chat.
        - Group chats: shared state among all users
        - Private chats: individual state per user
        """
        chat_id = update.effective_chat.id
        user_id = update.effective_user.id

        if update.effective_chat.type in ["group", "supergroup"]:
            # Group chat - shared state for all users
            if chat_id not in self.group_states:
                self.group_states[chat_id] = UserState()
            return self.group_states[chat_id]
        else:
            # Private chat - individual state per user
            if user_id not in self.private_states:
                self.private_states[user_id] = UserState()
            return self.private_states[user_id]

    async def show_help(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """Show help message with all available commands."""
        help_text = "**Blades in the Dark Clock Bot**\n\n"
        help_text += "**Available Commands:**\n"

        # Group similar commands
        main_commands = ["c", "tick", "undo", "clear", "help"]

        for cmd in main_commands:
            if cmd in self.commands:
                help_text += f"/{cmd} - {self.commands[cmd]}\n"

        help_text += "\n**Examples:**\n"
        help_text += "`/clock 6 Room catches on fire --persist`\n"
        help_text += "`/tick 2 fire`\n"
        help_text += "`/undo`\n"
        help_text += "`/clear --all`\n"

        help_text += "\n**Notes:**\n"
        help_text += "• Use fuzzy matching for clock names (e.g., 'fire' matches 'Room catches on fire')\n"
        help_text += "• Persistent clocks (--persist) survive /clear --all\n"
        help_text += "• Default clock size is 4 segments\n"

        await update.message.reply_text(help_text, parse_mode="Markdown")

    async def unknown_command(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """Handle unknown commands."""
        command = update.message.text.split()[0][1:]  # Remove leading /
        await update.message.reply_text(
            f"Unknown command: /{command}\nUse /help to see available commands."
        )

    async def create_clock(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """Handle /create, /new, /c commands."""
        if not context.args:
            await update.message.reply_text("Usage: /c [size] [name] [--persist]")
            return

        args, persist = self._parse_flags(context.args)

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
        chat_state = self._get_chat_state(update)

        # Check for exact duplicate names (case insensitive, stripped)
        if chat_state.has_clock_exact(name):
            await update.message.reply_text(f"Clock '{name}' already exists")
            return

        try:
            n_clocks = len(chat_state.clocks)
            clock = Clock(name=name, size=size, persist=persist, color_seed=n_clocks)
            chat_state.add_clock(clock)

            # Add user info to response for group chats
            user_info = ""
            if update.effective_chat.type in ["group", "supergroup"]:
                user_info = f" (by {update.effective_user.first_name})"

            await update.message.reply_text(f"Created clock '{name}'{user_info}")
            await self._send_clock_image(update, chat_state)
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

        chat_state = self._get_chat_state(update)
        clock = chat_state.tick_clock(clock_query, amount)

        if not clock:
            await update.message.reply_text(f"Clock matching '{clock_query}' not found")
            return

        # Add user info to response for group chats
        user_info = ""
        if update.effective_chat.type in ["group", "supergroup"]:
            user_info = f" (by {update.effective_user.first_name})"

        await update.message.reply_text(
            f"Advanced clock '{clock.name}' by {amount}{user_info}"
        )
        await self._send_clock_image(update, chat_state)

    async def undo_action(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """Handle /undo command."""
        chat_state = self._get_chat_state(update)

        if chat_state.undo_last_action():
            # Add user info to response for group chats
            user_info = ""
            if update.effective_chat.type in ["group", "supergroup"]:
                user_info = f" (by {update.effective_user.first_name})"

            await update.message.reply_text(f"Undid last action{user_info}")
            await self._send_clock_image(update, chat_state)
        else:
            await update.message.reply_text("Nothing to undo")

    async def clear_clocks(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """Handle /clear, /remove, /rm, /delete commands."""
        chat_state = self._get_chat_state(update)

        if context.args and context.args[0] in ["--all", "—all"]:
            count, removed = chat_state.clear_non_persistent()
            user_info = ""
            if update.effective_chat.type in ["group", "supergroup"]:
                user_info = f" (by {update.effective_user.first_name})"
            await update.message.reply_text(
                f"Removed {count} non-persistent clocks{user_info}"
            )
        elif context.args:
            clock_name = " ".join(context.args)
            if chat_state.remove_clock(clock_name):
                user_info = ""
                if update.effective_chat.type in ["group", "supergroup"]:
                    user_info = f" (by {update.effective_user.first_name})"
                await update.message.reply_text(
                    f"Removed clock '{clock_name}'{user_info}"
                )
            else:
                await update.message.reply_text(f"Clock '{clock_name}' not found")
        else:
            await update.message.reply_text(
                "Usage: /clear [clock name] or /clear --all"
            )
            return

        await self._send_clock_image(update, chat_state)

    async def _send_clock_image(self, update: Update, chat_state: UserState) -> None:
        """Generate and send clock visualization."""
        if not chat_state.clocks:
            await update.message.reply_text("No clocks to display")
            return

        svg_content = self.renderer.generate_svg(chat_state.clocks)
        if svg_content:
            if self.send_svg:
                # Send as SVG document
                svg_bytes = svg_content.encode("utf-8")
                await update.message.reply_document(
                    document=io.BytesIO(svg_bytes), filename="clocks.svg"
                )
            else:
                # Send as PNG image
                png_data = self.renderer.svg_to_png(svg_content, self.transparent_bg)
                await update.message.reply_photo(photo=io.BytesIO(png_data))

    def run(self) -> None:
        """Start the bot."""
        self.application.run_polling()


if __name__ == "__main__":
    token_file = "token"
    with open(token_file) as f:
        token = f.readline().strip()

    # Configuration options
    SEND_SVG = False  # Set to True to send SVG files instead of PNG images
    TRANSPARENT_BG = True  # Set to False for white background in PNGs

    bot = ClockBot(token, send_svg=SEND_SVG, transparent_bg=TRANSPARENT_BG)
    print("Starting Blades in the Dark Clock Bot...")
    bot.run()
